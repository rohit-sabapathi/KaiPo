"""
Deterministic Portfolio Allocator for KaiPo.

Rules enforced (ZERO LLM involvement in allocation math):
- Quality Score = 0.60 * Health Score + 0.40 * Honesty Score.
- Exclude if Health is None, Honesty is None, Health < 30, Honesty < 25, or verdict is
  "Red Flag Alert" / "Sector Not Supported Yet" / "Not enough data".
- Eligible names receive proportional weights from max(0, Quality - 25).
- Diversification caps:
    * 3+ eligible companies -> 40% max per name
    * 2 eligible companies  -> 70% max per name
    * 1 eligible company    -> 100% max
  Excess weight above the cap is redistributed iteratively among remaining uncapped names.
- Percentages and currency amounts are rounded to 2 decimals, with rounding residue reconciled
  onto the largest allocated position so totals sum exactly to the budget.
- Research / simulation only — NOT investment advice.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from .gemini_pipeline import (
    ANALYSES_STORE,
    fetch_grounded_earnings_brief,
    run_full_analysis,
)
from .live_data import fetch_sec_filing_text, fetch_sec_xbrl_summary, lookup_ticker
from .samples import BUILTIN_SAMPLES, SampleMeta, load_sample_content
from .schemas import (
    AllocationItem,
    AllocationRequest,
    AllocationResponse,
    AnalysisResponse,
)
from .snapshots import load_snapshot

EXCLUDED_VERDICTS = {
    "Red Flag Alert",
    "Sector Not Supported Yet",
    "Not enough data",
}

METHODOLOGY_TEXT = (
    "Quality = 0.60 × Health Score + 0.40 × Honesty Score. "
    "Companies are excluded if Health or Honesty is missing, Health < 30, Honesty < 25, "
    "or verdict is 'Red Flag Alert', 'Sector Not Supported Yet', or 'Not enough data'. "
    "Eligible companies are weighted proportionally by max(0, Quality − 25), subject to "
    "diversification caps (40% max for 3+ names, 70% max for 2 names, 100% for 1 name) "
    "with iterative proportional redistribution of excess weight. "
    "Rounding residue (2 decimals) is applied to the largest allocated position so allocations "
    "sum exactly to the budget. Zero LLM calls are used for allocation math."
)

DISCLAIMER_TEXT = (
    "Research / simulation only — NOT investment, financial, legal, or trading advice. "
    "Illustrative weights are computed deterministically from KaiPo's Health and Honesty scores "
    "with diversification caps; past filings do not predict future returns."
)

_TICKER_LIKE_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,14}$")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _match_builtin_sample(query: str) -> Optional[SampleMeta]:
    q = (query or "").strip().lower()
    if not q:
        return None
    q_base = q.replace(".ns", "").replace(".bo", "")
    for s in BUILTIN_SAMPLES:
        sid = s.sample_id.lower()
        t = s.ticker.lower()
        t_base = t.replace(".ns", "").replace(".bo", "")
        title = s.title.lower()
        if q in {sid, t, t_base, title} or q_base in {t, t_base}:
            return s
    return None


def _looks_like_ticker(query: str) -> bool:
    q = (query or "").strip()
    if " " in q:
        return False
    return bool(_TICKER_LIKE_RE.match(q.upper()))


def _cap_for_count(eligible_count: int) -> float:
    if eligible_count >= 3:
        return 0.40
    if eligible_count == 2:
        return 0.70
    if eligible_count == 1:
        return 1.00
    return 0.0


def _apply_diversification_caps(raw_weights: dict[str, float], cap: float) -> dict[str, float]:
    """
    Iteratively cap any weight exceeding `cap` and redistribute excess proportionally
    across remaining uncapped eligible names. Assumes cap * len(raw_weights) >= 1.0 - 1e-9.
    """
    if not raw_weights:
        return {}
    total_raw = sum(raw_weights.values())
    if total_raw <= 0:
        return {k: 0.0 for k in raw_weights}

    weights = {k: v / total_raw for k, v in raw_weights.items()}
    locked: dict[str, float] = {}
    free = list(raw_weights.keys())

    while free:
        remaining_budget = max(0.0, 1.0 - sum(locked.values()))
        free_raw_sum = sum(raw_weights[k] for k in free)
        if free_raw_sum <= 0:
            for k in free:
                locked[k] = remaining_budget / len(free)
            break

        trial = {k: (raw_weights[k] / free_raw_sum) * remaining_budget for k in free}
        over_cap = [k for k, w in trial.items() if w > cap + 1e-12]
        if not over_cap:
            locked.update(trial)
            break

        for k in over_cap:
            locked[k] = cap
            free.remove(k)

    # Normalize tiny floating-point drift
    s = sum(locked.values())
    if s > 0:
        weights = {k: v / s for k, v in locked.items()}
    return weights


def compute_deterministic_allocations(
    items: list[AllocationItem],
    amount: float,
) -> tuple[float, float]:
    """
    Deterministically compute quality_score, eligibility status, allocation_pct,
    allocation_amount, and rationale strings in-place for all items.

    Returns: (total_allocated, unallocated_cash).
    """
    budget = round(float(amount), 2)
    eligible_indices: list[int] = []
    raw_weights: dict[str, float] = {}

    for idx, item in enumerate(items):
        if item.status == "error":
            item.allocation_pct = 0.0
            item.allocation_amount = 0.0
            continue

        h = item.health_score
        hon = item.honesty_score
        verdict = (item.verdict_label or "").strip()

        if h is not None and hon is not None:
            item.quality_score = round(0.60 * h + 0.40 * hon, 2)
        else:
            item.quality_score = None

        # Guardrail exclusions
        exclude_reason: Optional[str] = None
        if h is None:
            exclude_reason = "Health Score is missing (insufficient verified data)."
        elif hon is None:
            exclude_reason = "Honesty Score is missing (no testable bullish claims)."
        elif verdict in EXCLUDED_VERDICTS:
            exclude_reason = f"Verdict '{verdict}' is excluded by KaiPo safety guardrails."
        elif h < 30:
            exclude_reason = f"Health Score ({h}/100) is below the minimum cutoff of 30."
        elif hon < 25:
            exclude_reason = f"Honesty Score ({hon}/100) is below the minimum cutoff of 25."

        if exclude_reason:
            item.status = "excluded"
            item.allocation_pct = 0.0
            item.allocation_amount = 0.0
            q_str = f"{item.quality_score:.2f}" if item.quality_score is not None else "N/A"
            item.rationale = (
                f"Excluded (0.00%): {exclude_reason} "
                f"[Health={h if h is not None else 'N/A'}, "
                f"Honesty={hon if hon is not None else 'N/A'}, "
                f"Quality=0.60×Health+0.40×Honesty={q_str}, Verdict='{verdict or 'N/A'}']."
            )
            continue

        base_w = max(0.0, (item.quality_score or 0.0) - 25.0)
        if base_w <= 0:
            item.status = "excluded"
            item.allocation_pct = 0.0
            item.allocation_amount = 0.0
            item.rationale = (
                f"Excluded (0.00%): Quality ({item.quality_score:.2f}) did not exceed floor of 25."
            )
            continue

        item.status = "allocated"
        eligible_indices.append(idx)
        raw_weights[str(idx)] = base_w

    if not eligible_indices:
        return 0.0, budget

    cap = _cap_for_count(len(eligible_indices))
    cap_pct = int(round(cap * 100))
    capped_weights = _apply_diversification_caps(raw_weights, cap)

    # Round percentages and amounts to 2 decimals
    for idx in eligible_indices:
        w = capped_weights[str(idx)]
        pct = round(w * 100.0, 2)
        amt = round(budget * (pct / 100.0), 2)
        items[idx].allocation_pct = pct
        items[idx].allocation_amount = amt

    # Reconcile rounding residue onto the largest allocated position
    largest_idx = max(eligible_indices, key=lambda i: (items[i].allocation_amount, items[i].quality_score or 0.0))
    pct_diff = round(100.0 - sum(items[i].allocation_pct for i in eligible_indices), 2)
    items[largest_idx].allocation_pct = round(items[largest_idx].allocation_pct + pct_diff, 2)

    # Compute amounts cleanly from final percentages, then reconcile exact cent/paise diff
    for idx in eligible_indices:
        items[idx].allocation_amount = round(budget * (items[idx].allocation_pct / 100.0), 2)
    amt_diff = round(budget - sum(items[i].allocation_amount for i in eligible_indices), 2)
    items[largest_idx].allocation_amount = round(items[largest_idx].allocation_amount + amt_diff, 2)

    # Build deterministic rationale text
    for idx in eligible_indices:
        item = items[idx]
        hit_cap = abs(item.allocation_pct - cap_pct) <= 0.05 and len(eligible_indices) > 1
        cap_note = (
            f"capped at {cap_pct}% max diversification limit"
            if hit_cap
            else f"within {cap_pct}% max diversification cap"
        )
        item.rationale = (
            f"Quality = 0.60×{item.health_score} + 0.40×{item.honesty_score} = {item.quality_score:.2f} "
            f"(Verdict: '{item.verdict_label}'). "
            f"Weighted proportionally by max(0, Quality−25) = {max(0.0, item.quality_score - 25.0):.2f} "
            f"→ {item.allocation_pct:.2f}% ({cap_note})."
        )

    total_allocated = round(sum(items[i].allocation_amount for i in eligible_indices), 2)
    unallocated_cash = round(max(0.0, budget - total_allocated), 2)
    return total_allocated, unallocated_cash


def _item_from_analysis(
    input_name: str,
    analysis: AnalysisResponse,
    source_mode: str,
) -> AllocationItem:
    key_risks: list[str] = []
    # Prefer red checks first, then amber
    ordered_checks = sorted(
        [c for c in analysis.python_checks if c.severity in {"red", "amber"}],
        key=lambda c: (0 if c.severity == "red" else 1, -(c.weight or 0)),
    )
    for c in ordered_checks[:4]:
        key_risks.append(f"[{c.severity.upper()}] {c.title}: {c.metric_summary}")

    if analysis.grounding.enabled:
        g_status = (
            f"enabled ({len(analysis.grounding.sources)} source(s))"
            if analysis.grounding.sources
            else "enabled (no external matches)"
        )
    else:
        g_status = "unavailable / skipped"

    return AllocationItem(
        input_name=input_name,
        resolved_name=analysis.company_name,
        ticker=analysis.ticker,
        market=analysis.market,
        period=analysis.period,
        status="allocated",  # finalized deterministically by compute_deterministic_allocations
        health_score=analysis.health_score,
        honesty_score=analysis.honesty_score,
        verdict_label=analysis.verdict_label,
        key_risks=key_risks,
        grounding_sources=list(analysis.grounding.sources[:4]),
        grounding_status=g_status,
        analysis_id=analysis.analysis_id,
        source_mode=source_mode,
        limitations=list(analysis.data_limitations[:3]),
    )


async def _resolve_and_analyze_company(
    raw_name: str,
    *,
    enable_search: bool,
    use_extraction_cache: bool,
) -> AllocationItem:
    query = raw_name.strip()
    if not query:
        return AllocationItem(
            input_name=raw_name,
            status="error",
            error="Empty company name or ticker.",
            rationale="Error (0.00%): Empty input provided.",
        )

    # (a) Built-in demo samples matched by sample_id, ticker, or title (case-insensitive)
    sample_meta = _match_builtin_sample(query)
    if sample_meta is not None:
        try:
            meta, text_content, pdf_bytes = load_sample_content(sample_meta.sample_id)
            analysis = run_full_analysis(
                text_content=text_content or "",
                pdf_bytes=pdf_bytes,
                market_hint=meta.market,
                ticker_hint=meta.ticker,
                enable_search=enable_search,
                include_analyst_view=False,
                use_extraction_cache=use_extraction_cache,
                is_sample=True,
                sample_id=meta.sample_id,
            )
            return _item_from_analysis(query, analysis, f"demo_sample ({meta.sample_id})")
        except Exception as exc:
            snap = load_snapshot(sample_meta.sample_id, reason=f"{type(exc).__name__}: {exc}")
            if snap is not None:
                ANALYSES_STORE[snap.analysis_id] = snap
                return _item_from_analysis(
                    query,
                    snap,
                    f"offline_snapshot ({sample_meta.sample_id})",
                )
            return AllocationItem(
                input_name=query,
                resolved_name=sample_meta.title,
                ticker=sample_meta.ticker,
                market=sample_meta.market,  # type: ignore[arg-type]
                status="error",
                error=f"{type(exc).__name__}: {exc}",
                rationale=f"Error (0.00%): Demo sample analysis failed and no snapshot exists ({type(exc).__name__}).",
                source_mode=f"demo_sample_failed ({sample_meta.sample_id})",
            )

    # (b) Tickers (.NS / .BO or US tickers)
    if _looks_like_ticker(query):
        ticker_upper = query.upper()
        info = await lookup_ticker(ticker_upper)
        if info.market == "US" and info.latest_filings:
            fin_filing = next(
                (f for f in info.latest_filings if f.get("form") in {"10-Q", "10-K"}),
                None,
            )
            if fin_filing is not None:
                try:
                    filing_text = await fetch_sec_filing_text(
                        fin_filing["url"],
                        ticker_fallback=ticker_upper,
                    )
                    if "[truncated to " in filing_text.lower():
                        try:
                            xbrl_supp = await fetch_sec_xbrl_summary(ticker_upper)
                            filing_text += (
                                "\n\n=== SUPPLEMENTAL AUDITED SEC EDGAR XBRL FACTS ===\n"
                                + xbrl_supp
                            )
                        except Exception:
                            pass
                    analysis = run_full_analysis(
                        text_content=filing_text,
                        market_hint="US",
                        ticker_hint=ticker_upper,
                        enable_search=enable_search,
                        include_analyst_view=False,
                        use_extraction_cache=use_extraction_cache,
                        is_sample=False,
                    )
                    return _item_from_analysis(
                        query,
                        analysis,
                        f"sec_edgar ({fin_filing['form']} {fin_filing.get('filing_date', '')})".strip(),
                    )
                except Exception:
                    # Try official SEC XBRL companyfacts summary before grounded brief
                    try:
                        xbrl_text = await fetch_sec_xbrl_summary(ticker_upper)
                        analysis = run_full_analysis(
                            text_content=xbrl_text,
                            market_hint="US",
                            ticker_hint=ticker_upper,
                            enable_search=enable_search,
                            include_analyst_view=False,
                            use_extraction_cache=use_extraction_cache,
                            is_sample=False,
                        )
                        return _item_from_analysis(query, analysis, "sec_xbrl_companyfacts")
                    except Exception:
                        pass

        # Indian tickers or unresolved US tickers -> web-grounded earnings brief
        market_hint = info.market if info.market in {"US", "IN"} else None
        brief = fetch_grounded_earnings_brief(query)
        analysis = run_full_analysis(
            text_content=brief,
            market_hint=market_hint,
            ticker_hint=ticker_upper,
            enable_search=enable_search,
            include_analyst_view=False,
            use_extraction_cache=use_extraction_cache,
            is_sample=False,
        )
        return _item_from_analysis(query, analysis, "web_grounded_brief")

    # (c) Free-text company names -> web-grounded earnings brief
    brief = fetch_grounded_earnings_brief(query)
    analysis = run_full_analysis(
        text_content=brief,
        enable_search=enable_search,
        include_analyst_view=False,
        use_extraction_cache=use_extraction_cache,
        is_sample=False,
    )
    return _item_from_analysis(query, analysis, "web_grounded_brief")


async def allocate_portfolio(req: AllocationRequest) -> AllocationResponse:
    """
    Sequentially analyze up to 5 companies via KaiPo's existing pipeline and return
    a deterministic, capped, rounded illustrative allocation (zero LLM math).
    """
    cleaned_companies = [c.strip() for c in req.companies if c and c.strip()]
    if not cleaned_companies:
        raise ValueError("Provide at least 1 company name or ticker.")
    if len(cleaned_companies) > 5:
        raise ValueError("Portfolio Allocator supports at most 5 companies per run.")

    items: list[AllocationItem] = []
    # Run sequentially to respect Gemini & SEC EDGAR rate limits
    for company in cleaned_companies:
        try:
            item = await _resolve_and_analyze_company(
                company,
                enable_search=req.enable_search,
                use_extraction_cache=req.use_extraction_cache,
            )
            items.append(item)
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            items.append(
                AllocationItem(
                    input_name=company,
                    status="error",
                    allocation_pct=0.0,
                    allocation_amount=0.0,
                    error=err_msg,
                    rationale=f"Error (0.00%): Could not analyze '{company}' ({err_msg}).",
                    source_mode="error",
                )
            )

    total_allocated, unallocated_cash = compute_deterministic_allocations(items, req.amount)

    return AllocationResponse(
        allocation_id=str(uuid.uuid4()),
        amount=round(float(req.amount), 2),
        currency=req.currency,
        items=items,
        total_allocated=total_allocated,
        unallocated_cash=unallocated_cash,
        methodology=METHODOLOGY_TEXT,
        disclaimer=DISCLAIMER_TEXT,
        generated_at=_now_iso(),
    )
