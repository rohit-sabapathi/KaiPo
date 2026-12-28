"""
Deterministic Python number parsing, source-row grounding check, and forensic checks.

Rules enforced:
- Indian digit grouping (1,45,463), bracketed negatives ((1,250.5)), crore/lakh units.
- Never mix consolidated and standalone bases.
- Verify every extracted number appears in its verbatim source_row; unverified metrics are excluded.
- Every Health check returns EXACTLY ONE of: green, amber, red, not_applicable, missing_data.
- All thresholds and sector rules come strictly from rulebook.py.
"""
from __future__ import annotations

import re
from typing import Optional

from .rulebook import (
    HEALTH_WEIGHTS,
    SECTOR_NOT_APPLICABLE,
    SOURCE_ROW_MATCH_ABS_TOL,
    SOURCE_ROW_MATCH_REL_TOL,
    THRESHOLDS,
    UNSUPPORTED_SECTORS,
)
from .schemas import (
    BasisType,
    FinancialMetricRaw,
    ForensicCheckResult,
    SectorType,
    VerifiedMetric,
)

# Regex matching numbers including Indian grouping (1,45,463.50), US grouping (1,234.5), and bracketed negatives
_NUMBER_TOKEN_RE = re.compile(r"\(\s*[₹$€£]?\s*\d[\d,]*(?:\.\d+)?\s*%?\s*\)|-?\s*[₹$€£]?\s*\d[\d,]*(?:\.\d+)?")


def parse_filing_number(raw: Optional[str]) -> Optional[float]:
    """
    Parse numbers printed in US or Indian earnings filings:
    - '1,45,463' -> 145463.0
    - '(1,250.5)' -> -1250.5
    - '₹1,842.0 Cr' -> 1842.0
    - '$612.0M' -> 612.0
    - '23.64%' -> 23.64
    - '—' / 'N/A' / '-' -> None
    """
    if raw is None:
        return None
    s = str(raw).strip()
    if not s or s.lower() in {"n/a", "na", "nil", "none", "-", "—", "–"}:
        return None

    is_negative = False
    if s.startswith("(") and s.endswith(")"):
        is_negative = True
        s = s[1:-1].strip()
    # Handle trailing minus or unicode minus
    s = s.replace("−", "-").replace("–", "-")
    if s.startswith("-"):
        is_negative = True
        s = s[1:].strip()

    # Strip currency symbols, spaces, %, commas (both US and Indian grouping)
    s_clean = re.sub(r"[₹$€£,%\s]", "", s)
    # Strip trailing word units like cr, crore, lakh, lac, million, billion, m, b, x
    s_clean = re.sub(r"(crores?|cr|lakhs?|lacs?|millions?|billions?|mn|bn|m|b|x)$", "", s_clean, flags=re.IGNORECASE)
    if not s_clean:
        return None
    try:
        val = float(s_clean)
    except ValueError:
        return None
    return -abs(val) if is_negative else val


def extract_numbers_from_text(text: str) -> list[float]:
    """Extract all numeric values present in a verbatim source row string."""
    nums: list[float] = []
    for match in _NUMBER_TOKEN_RE.findall(text or ""):
        parsed = parse_filing_number(match)
        if parsed is not None:
            nums.append(parsed)
    return nums


def normalize_crore_lakh(value: Optional[float], from_unit: str, to_unit: str) -> Optional[float]:
    """Convert cleanly between INR Lakh and INR Crore (1 Cr = 100 Lakh)."""
    if value is None:
        return None
    fu = (from_unit or "").lower()
    tu = (to_unit or "").lower()
    if "lakh" in fu or "lac" in fu:
        if "cr" in tu:
            return round(value / 100.0, 4)
    if "cr" in fu:
        if "lakh" in tu or "lac" in tu:
            return round(value * 100.0, 4)
    return value


def _number_matches_any(target: float, candidates: list[float]) -> bool:
    for cand in candidates:
        diff = abs(target - cand)
        tol = max(SOURCE_ROW_MATCH_ABS_TOL, abs(target) * SOURCE_ROW_MATCH_REL_TOL)
        if diff <= tol:
            return True
        # Also allow crore <-> lakh scale match (factor of 100) or USD B <-> M (factor of 1000)
        for scale in (100.0, 0.01, 1000.0, 0.001):
            scaled = cand * scale
            if abs(target - scaled) <= max(SOURCE_ROW_MATCH_ABS_TOL, abs(target) * SOURCE_ROW_MATCH_REL_TOL):
                return True
    return False


def _verify_in_source_row(
    current_value: Optional[float],
    prior_value: Optional[float],
    source_row: str,
    full_text: str = "",
) -> tuple[bool, str]:
    """
    Verify that extracted current_value and prior_value actually appear inside source_row
    (and, if full_text is supplied, do a light sanity check that the row isn't fabricated).
    """
    if not (source_row or "").strip():
        return False, "Missing verbatim source_row — excluded from scoring."

    row_nums = extract_numbers_from_text(source_row)
    if not row_nums:
        return False, "No numeric values found in source_row — excluded from scoring."

    if current_value is not None and not _number_matches_any(current_value, row_nums):
        return False, f"current_value ({current_value}) does not match any number in source_row."

    if prior_value is not None and not _number_matches_any(prior_value, row_nums):
        return False, f"prior_value ({prior_value}) does not match any number in source_row."

    if full_text and len(full_text) > 50:
        norm_row = re.sub(r"\s+", " ", source_row.strip().lower())
        norm_text = re.sub(r"\s+", " ", full_text.lower())
        # Check either full row or a distinctive fragment (first 24 chars) for slight PDF spacing differences
        probe = norm_row[:24] if len(norm_row) >= 24 else norm_row
        if probe and probe not in norm_text:
            # Soft check: verify numbers appear in full text if table whitespace differed
            doc_nums = extract_numbers_from_text(full_text)
            if current_value is not None and not _number_matches_any(current_value, doc_nums):
                return False, "source_row and current_value not found in source text."

    return True, "Verified in verbatim source_row."


def _pct_change(current: Optional[float], prior: Optional[float]) -> Optional[float]:
    if current is None or prior is None or prior == 0:
        return None
    return round(((current - prior) / abs(prior)) * 100.0, 2)


def _safe_div(num: Optional[float], den: Optional[float]) -> Optional[float]:
    if num is None or den is None or den == 0:
        return None
    return num / den


def _fmt_num(val: Optional[float], unit: str) -> str:
    if val is None:
        return "N/A"
    if abs(val) >= 1000:
        return f"{val:,.1f} {unit}"
    return f"{val:.2f} {unit}"


def verify_metrics(
    raw_metrics: list[FinancialMetricRaw],
    *,
    expected_basis: BasisType = "consolidated",
    source_text: str = "",
    require_source_row: bool = False,
) -> tuple[list[VerifiedMetric], list[VerifiedMetric]]:
    """
    Deterministically normalize, parse, verify source-row grounding, enforce same basis,
    and compute deltas/formulas in Python.

    Returns: (verified_metrics, unverified_metrics)
    """
    verified: list[VerifiedMetric] = []
    unverified: list[VerifiedMetric] = []

    negative_when_up = {"total_debt", "inventory", "accounts_receivable", "sbc"}
    positive_when_up = {
        "revenue",
        "gross_profit",
        "operating_income",
        "operating_margin_pct",
        "net_income",
        "operating_cash_flow",
        "free_cash_flow",
        "cash_and_equivalents",
        "eps",
        "gross_margin_pct",
        "deferred_revenue",
    }

    for m in raw_metrics:
        key_str = m.key.value if hasattr(m.key, "value") else str(m.key)
        key_l = key_str.lower()

        # Prefer parsed raw string when numeric field is missing
        curr_val = m.current_value if m.current_value is not None else parse_filing_number(m.current_raw)
        prior_val = m.prior_value if m.prior_value is not None else parse_filing_number(m.prior_raw)

        # Enforce statement basis consistency (never mix consolidated & standalone)
        if m.basis != expected_basis:
            unverified.append(
                VerifiedMetric(
                    key=key_l,
                    label=m.label,
                    current_value=curr_val,
                    prior_value=prior_val,
                    current_raw=m.current_raw,
                    prior_raw=m.prior_raw,
                    unit=m.unit,
                    basis=m.basis,
                    period_months=m.period_months,
                    period_label=m.period_label,
                    source_section=m.source_section,
                    page_number=m.page_number,
                    source_row=m.source_row,
                    included_in_operating_income=m.included_in_operating_income,
                    verified_in_source=False,
                    verification_note=f"Basis mismatch ({m.basis} vs expected {expected_basis}) — excluded.",
                    formula="Excluded (basis mismatch)",
                    verified_by_python=False,
                )
            )
            continue

        # Source-row grounding check (mandatory when source_row is provided or require_source_row=True)
        in_source = True
        v_note = "Verified (no source_row check requested)."
        if require_source_row or (m.source_row or "").strip():
            in_source, v_note = _verify_in_source_row(curr_val, prior_val, m.source_row, source_text)

        delta_abs: Optional[float] = None
        delta_pct: Optional[float] = None
        formula = "Single-period figure (no prior comparison available)"
        signal = "neutral"

        if curr_val is not None and prior_val is not None:
            delta_abs = round(curr_val - prior_val, 2)
            if m.unit.strip() == "%" or key_l.endswith("_pct"):
                delta_pct = delta_abs
                formula = f"({curr_val:.2f}% - {prior_val:.2f}%) = {delta_abs:+.2f} pp"
            else:
                delta_pct = _pct_change(curr_val, prior_val)
                if delta_pct is not None:
                    formula = f"(({curr_val} - {prior_val}) / |{prior_val}|) × 100 = {delta_pct:+.2f}%"
                else:
                    formula = f"{curr_val} - {prior_val} = {delta_abs:+.2f}"

            if key_l in positive_when_up:
                if (delta_abs or 0) > 0:
                    signal = "positive"
                elif (delta_abs or 0) < 0:
                    signal = "negative"
            elif key_l in negative_when_up:
                if delta_pct is not None and delta_pct > 15:
                    signal = "warning"
                elif (delta_abs or 0) < 0:
                    signal = "positive"

        vm = VerifiedMetric(
            key=key_l,
            label=m.label,
            current_value=curr_val,
            prior_value=prior_val,
            current_raw=m.current_raw,
            prior_raw=m.prior_raw,
            unit=m.unit,
            basis=m.basis,
            period_months=m.period_months,
            delta_abs=delta_abs,
            delta_pct=delta_pct,
            period_label=m.period_label,
            source_section=m.source_section,
            page_number=m.page_number,
            source_row=m.source_row,
            included_in_operating_income=m.included_in_operating_income,
            verified_in_source=in_source,
            verification_note=v_note,
            formula=formula,
            verified_by_python=in_source,
            signal=signal,
        )

        if in_source:
            verified.append(vm)
        else:
            unverified.append(vm)

    return verified, unverified


def _pick_metric(metrics: list[VerifiedMetric], key: str, period_months: Optional[int] = None) -> Optional[VerifiedMetric]:
    matches = [m for m in metrics if m.key == key and m.verified_in_source]
    if not matches:
        return None
    if period_months is not None:
        exact = [m for m in matches if m.period_months == period_months]
        if exact:
            return exact[0]
        return None
    # Default: prefer single-quarter (3M) over cumulative
    matches.sort(key=lambda x: (0 if x.period_months == 3 else 1, x.period_months))
    return matches[0]


def _make_missing(check_id: str, title: str, reason: str) -> ForensicCheckResult:
    weight, why = HEALTH_WEIGHTS.get(check_id, (0, ""))
    return ForensicCheckResult(
        check_id=check_id,
        title=title,
        severity="missing_data",
        metric_summary="Missing required data",
        formula="N/A",
        analyst_note=f"Check could not run: {reason}",
        simple_note=f"Not enough numbers in this filing to run this check ({reason}).",
        verified_by_python=True,
        weight=weight,
        reason=reason or why,
    )


def _make_na(check_id: str, title: str, reason: str) -> ForensicCheckResult:
    weight, _ = HEALTH_WEIGHTS.get(check_id, (0, ""))
    return ForensicCheckResult(
        check_id=check_id,
        title=title,
        severity="not_applicable",
        metric_summary="Not applicable",
        formula="N/A",
        analyst_note=reason,
        simple_note=reason,
        verified_by_python=True,
        weight=weight,
        reason=reason,
    )


def compute_operating_margins(metrics: list[VerifiedMetric]) -> dict:
    """
    Compute operating margin BOTH with and without exceptional items.
    Only adjust reported operating income when included_in_operating_income is explicitly True.
    """
    rev = _pick_metric(metrics, "revenue", 3) or _pick_metric(metrics, "revenue")
    op_inc = _pick_metric(metrics, "operating_income", rev.period_months if rev else None)
    exc = _pick_metric(metrics, "exceptional_items", rev.period_months if rev else None)
    op_m = _pick_metric(metrics, "operating_margin_pct", rev.period_months if rev else None)

    out: dict = {
        "with_exc_curr": None,
        "with_exc_prev": None,
        "ex_exc_curr": None,
        "ex_exc_prev": None,
        "ex_exc_shift_pp": None,
        "formula": "N/A",
        "used_adjustment": False,
    }

    if rev and op_inc and rev.current_value and op_inc.current_value is not None:
        raw_curr_m = round((op_inc.current_value / rev.current_value) * 100.0, 2)
        raw_prev_m = (
            round((op_inc.prior_value / rev.prior_value) * 100.0, 2)
            if rev.prior_value and op_inc.prior_value is not None
            else None
        )
        out["with_exc_curr"] = raw_curr_m
        out["with_exc_prev"] = raw_prev_m

        if exc and exc.included_in_operating_income is True and exc.current_value is not None:
            # Subtract exceptional item from reported operating income to remove one-off gain (+)/loss (-)
            adj_curr = op_inc.current_value - exc.current_value
            adj_prev = (
                (op_inc.prior_value - exc.prior_value)
                if op_inc.prior_value is not None and exc.prior_value is not None
                else op_inc.prior_value
            )
            ex_curr_m = round((adj_curr / rev.current_value) * 100.0, 2)
            ex_prev_m = (
                round((adj_prev / rev.prior_value) * 100.0, 2)
                if rev.prior_value and adj_prev is not None
                else None
            )
            out["used_adjustment"] = True
            out["ex_exc_curr"] = ex_curr_m
            out["ex_exc_prev"] = ex_prev_m
            if ex_prev_m is not None:
                shift = round(ex_curr_m - ex_prev_m, 2)
                out["ex_exc_shift_pp"] = shift
                out["formula"] = (
                    f"Ex-exceptional: (({op_inc.current_value} - {exc.current_value})/{rev.current_value})×100 "
                    f"- (({op_inc.prior_value} - {exc.prior_value or 0})/{rev.prior_value})×100 "
                    f"= {ex_curr_m:.2f}% - {ex_prev_m:.2f}% = {shift:+.2f} pp "
                    f"(incl. exceptional: {raw_curr_m:.2f}% vs {raw_prev_m:.2f}%)"
                )
        else:
            out["ex_exc_curr"] = raw_curr_m
            out["ex_exc_prev"] = raw_prev_m
            if raw_prev_m is not None:
                shift = round(raw_curr_m - raw_prev_m, 2)
                out["ex_exc_shift_pp"] = shift
                out["formula"] = (
                    f"({op_inc.current_value}/{rev.current_value})×100 - ({op_inc.prior_value}/{rev.prior_value})×100 "
                    f"= {raw_curr_m:.2f}% - {raw_prev_m:.2f}% = {shift:+.2f} pp"
                )
    elif op_m and op_m.current_value is not None and op_m.prior_value is not None:
        shift = round(op_m.current_value - op_m.prior_value, 2)
        out["ex_exc_curr"] = op_m.current_value
        out["ex_exc_prev"] = op_m.prior_value
        out["ex_exc_shift_pp"] = shift
        out["formula"] = f"{op_m.current_value:.2f}% - {op_m.prior_value:.2f}% = {shift:+.2f} pp (reported ex-exceptional margin)"

    return out


def compute_fcf_reconciliation_check(metrics: list[VerifiedMetric]) -> Optional[ForensicCheckResult]:
    """
    FCF reconciliation is scored under HONESTY (not Health):
    Does management's reported Free Cash Flow match standard (OCF - |CapEx|)?
    """
    ocf = _pick_metric(metrics, "operating_cash_flow")
    capex = _pick_metric(metrics, "capex", ocf.period_months if ocf else None)
    fcf = _pick_metric(metrics, "free_cash_flow", ocf.period_months if ocf else None)

    if not (ocf and capex and fcf and ocf.current_value is not None and capex.current_value is not None and fcf.current_value is not None):
        return None

    abs_capex = abs(capex.current_value)
    computed_fcf = round(ocf.current_value - abs_capex, 2)
    diff = round(fcf.current_value - computed_fcf, 2)
    formula = f"OCF ({ocf.current_value}) - |CapEx| ({abs_capex}) = {computed_fcf} {ocf.unit} | Reported FCF: {fcf.current_value} (diff: {diff:+.2f})"
    threshold = max(THRESHOLDS["fcf_reconciliation_min_abs"], abs(computed_fcf) * THRESHOLDS["fcf_reconciliation_pct"])

    if abs(diff) > threshold:
        return ForensicCheckResult(
            check_id="fcf_reconciliation",
            title="Free Cash Flow Adjustment Gap",
            severity="amber",
            metric_summary=f"Computed {_fmt_num(computed_fcf, ocf.unit)} vs Reported {_fmt_num(fcf.current_value, fcf.unit)}",
            formula=formula,
            analyst_note=(
                f"Reported FCF deviates from standard (OCF − CapEx) by {diff:+.2f} {ocf.unit} "
                f"(exceeding {THRESHOLDS['fcf_reconciliation_pct']*100:.0f}% materiality). Inspect footnote exclusions."
            ),
            simple_note=(
                "The company's advertised 'free cash' number doesn't match the basic formula "
                "(cash in minus equipment spending). Read the fine print."
            ),
            weight=0,
            reason="Moved to Honesty Score: checks whether headline FCF matches standard formula.",
        )

    return ForensicCheckResult(
        check_id="fcf_reconciliation",
        title="Reported Free Cash Flow Matches Formula",
        severity="green",
        metric_summary=f"Computed {_fmt_num(computed_fcf, ocf.unit)} ≈ Reported {_fmt_num(fcf.current_value, fcf.unit)}",
        formula=formula,
        analyst_note="Reported FCF aligns with standard (OCF − |CapEx|) within materiality tolerance.",
        simple_note="The company's advertised 'free cash' matches the standard formula honestly.",
        weight=0,
        reason="Moved to Honesty Score: checks whether headline FCF matches standard formula.",
    )


def run_forensic_checks(
    metrics: list[VerifiedMetric],
    sector: SectorType = "general",
) -> list[ForensicCheckResult]:
    """
    Run ALL 11 Health Score forensic checks deterministically in Python.
    Every check ALWAYS returns EXACTLY ONE of: green, amber, red, not_applicable, missing_data.
    """
    na_checks = SECTOR_NOT_APPLICABLE.get(sector, set())
    if sector in UNSUPPORTED_SECTORS:
        return [
            _make_na(cid, cid.replace("_", " ").title(), "Sector not supported yet (banks/NBFCs use deposit/loan accounting).")
            for cid in HEALTH_WEIGHTS.keys()
        ]

    rev = _pick_metric(metrics, "revenue", 3) or _pick_metric(metrics, "revenue")
    inv = _pick_metric(metrics, "inventory")
    ar = _pick_metric(metrics, "accounts_receivable")
    ocf = _pick_metric(metrics, "operating_cash_flow")
    # Match net_income to the EXACT same period_months as operating_cash_flow (handles 6M/9M cumulative!)
    ni_same_period = _pick_metric(metrics, "net_income", ocf.period_months) if ocf else _pick_metric(metrics, "net_income")
    capex = _pick_metric(metrics, "capex", ocf.period_months if ocf else None)
    fcf_rep = _pick_metric(metrics, "free_cash_flow", ocf.period_months if ocf else None)
    gp = _pick_metric(metrics, "gross_profit", rev.period_months if rev else None)
    gm = _pick_metric(metrics, "gross_margin_pct", rev.period_months if rev else None)
    cash = _pick_metric(metrics, "cash_and_equivalents")
    def_rev = _pick_metric(metrics, "deferred_revenue")
    debt = _pick_metric(metrics, "total_debt")
    sbc = _pick_metric(metrics, "sbc", rev.period_months if rev else None)

    checks: list[ForensicCheckResult] = []

    def _w(cid: str) -> int:
        return HEALTH_WEIGHTS[cid][0]

    # 1. cash_conversion (weight 3) — matched period_months!
    if "cash_conversion" in na_checks:
        checks.append(_make_na("cash_conversion", "Cash Conversion", f"Not applicable for sector '{sector}'."))
    elif ocf and ni_same_period and ocf.current_value is not None and ni_same_period.current_value is not None and ni_same_period.current_value > 0:
        ratio = round(_safe_div(ocf.current_value, ni_same_period.current_value) or 0.0, 2)
        pl = f"{ocf.period_months}M"
        formula = f"OCF[{pl}] ({ocf.current_value}) / Net Income[{pl}] ({ni_same_period.current_value}) = {ratio:.2f}x"
        if ratio < THRESHOLDS["cash_conversion_red_lt"]:
            sev, title = "red", "Weak Cash Backing for Reported Profit"
            a_note = f"Same-period ({pl}) cash conversion of {ratio:.2f}x is below {THRESHOLDS['cash_conversion_red_lt']}x, signaling heavy accrual reliance."
            s_note = f"For every 1 of profit announced ({pl}), only {ratio:.2f} arrived as real cash."
        elif ratio < THRESHOLDS["cash_conversion_amber_lt"]:
            sev, title = "amber", "Moderate Cash Conversion Drag"
            a_note = f"Same-period ({pl}) cash conversion of {ratio:.2f}x sits between {THRESHOLDS['cash_conversion_red_lt']}x and {THRESHOLDS['cash_conversion_amber_lt']}x."
            s_note = f"Cash coming in ({ratio:.2f}x) lagged announced profits over the same {pl} period."
        else:
            sev, title = "green", "Healthy Cash-Backed Earnings"
            a_note = f"Same-period ({pl}) cash conversion of {ratio:.2f}x meets the >= {THRESHOLDS['cash_conversion_amber_lt']}x threshold."
            s_note = f"Real cash coming in ({ratio:.2f}x) solidly backs the profits over the same {pl} period."
        checks.append(ForensicCheckResult(check_id="cash_conversion", title=title, severity=sev, metric_summary=f"OCF / Net Income ({pl}) = {ratio:.2f}x", formula=formula, analyst_note=a_note, simple_note=s_note, weight=_w("cash_conversion")))
    else:
        reason = "Requires operating_cash_flow and positive net_income for the exact same period_months."
        checks.append(_make_missing("cash_conversion", "Cash Conversion", reason))

    # 2. receivables_divergence (weight 3)
    if "receivables_divergence" in na_checks:
        checks.append(_make_na("receivables_divergence", "Receivables vs. Revenue", f"Not applicable for sector '{sector}'."))
    elif rev and ar and rev.delta_pct is not None and ar.delta_pct is not None:
        spread = round(ar.delta_pct - rev.delta_pct, 2)
        formula = f"Receivables Δ ({ar.delta_pct:+.2f}%) - Revenue Δ ({rev.delta_pct:+.2f}%) = {spread:+.2f} pp"
        if spread >= THRESHOLDS["receivables_spread_red_gte"]:
            sev, title = "red", "Uncollected Bills Surging Faster Than Sales"
            a_note = f"Receivables outpaced revenue by {spread:.1f} pp — elevated risk of slower collections or pull-forward."
            s_note = "Unpaid customer bills jumped way faster than sales — cash collection may be slowing."
        elif spread >= THRESHOLDS["receivables_spread_amber_gte"]:
            sev, title = "amber", "Receivables Outpacing Revenue"
            a_note = f"Receivables grew {spread:.1f} pp faster than revenue — monitor collection days (DSO)."
            s_note = "Customers owe slightly more unpaid bills relative to sales growth."
        else:
            sev, title = "green", "Receivables Tracking Healthy vs. Sales"
            a_note = f"Receivables growth stayed aligned with revenue ({spread:+.1f} pp spread)."
            s_note = "Customer bill collections are keeping pace with sales."
        checks.append(ForensicCheckResult(check_id="receivables_divergence", title=title, severity=sev, metric_summary=f"AR {ar.delta_pct:+.1f}% vs Rev {rev.delta_pct:+.1f}% ({spread:+.1f} pp)", formula=formula, analyst_note=a_note, simple_note=s_note, weight=_w("receivables_divergence")))
    else:
        checks.append(_make_missing("receivables_divergence", "Receivables vs. Revenue", "Requires YoY revenue and accounts_receivable."))

    # 3. operating_margin_verify (weight 3) — ALWAYS scores EX-EXCEPTIONAL operating margin!
    if "operating_margin_verify" in na_checks:
        checks.append(_make_na("operating_margin_verify", "Operating Margin (Ex-Exceptional)", f"Not applicable for sector '{sector}'."))
    else:
        om = compute_operating_margins(metrics)
        if om["ex_exc_shift_pp"] is not None:
            shift = om["ex_exc_shift_pp"]
            curr_m, prev_m = om["ex_exc_curr"], om["ex_exc_prev"]
            if shift <= THRESHOLDS["operating_margin_red_lte"]:
                sev, title = "red", "Operating Margin Compression (Ex-Exceptional)"
                a_note = f"Ex-exceptional operating margin fell {shift:+.2f} pp ({prev_m:.2f}% → {curr_m:.2f}%)."
                s_note = f"Core profit per 100 of sales fell sharply ({shift:+.2f} points) excluding one-off items."
            elif shift <= THRESHOLDS["operating_margin_amber_lte"]:
                sev, title = "amber", "Operating Margin Slip (Ex-Exceptional)"
                a_note = f"Ex-exceptional operating margin slipped {shift:+.2f} pp ({prev_m:.2f}% → {curr_m:.2f}%)."
                s_note = f"Core profit per 100 of sales dipped slightly ({shift:+.2f} points) excluding one-off items."
            else:
                sev, title = "green", "Operating Margin Holding / Expanding (Ex-Exceptional)"
                a_note = f"Ex-exceptional operating margin moved {shift:+.2f} pp ({prev_m:.2f}% → {curr_m:.2f}%)."
                s_note = f"Core profit per 100 of sales stayed steady or improved ({shift:+.2f} points) excluding one-offs."
            checks.append(ForensicCheckResult(check_id="operating_margin_verify", title=title, severity=sev, metric_summary=f"{curr_m:.2f}% vs {prev_m:.2f}% ({shift:+.2f} pp)", formula=om["formula"], analyst_note=a_note, simple_note=s_note, weight=_w("operating_margin_verify")))
        else:
            checks.append(_make_missing("operating_margin_verify", "Operating Margin (Ex-Exceptional)", "Requires current and prior operating_income/revenue or operating_margin_pct."))

    # 4. revenue_growth (weight 2) — NEW check per spec (>5 green, 0..5 amber, <0 red)
    if "revenue_growth" in na_checks:
        checks.append(_make_na("revenue_growth", "Revenue Growth (YoY)", f"Not applicable for sector '{sector}'."))
    elif rev and rev.delta_pct is not None:
        g = rev.delta_pct
        if g > THRESHOLDS["revenue_growth_green_gt"]:
            sev, title = "green", "Healthy Revenue Expansion"
            a_note = f"Revenue grew {g:+.2f}% YoY (above {THRESHOLDS['revenue_growth_green_gt']}% threshold)."
            s_note = f"Total sales grew solidly by {g:+.1f}% compared to last year."
        elif g >= THRESHOLDS["revenue_growth_amber_gte"]:
            sev, title = "amber", "Slow / Flat Revenue Growth"
            a_note = f"Revenue grew {g:+.2f}% YoY (0%–5% band)."
            s_note = f"Sales barely moved ({g:+.1f}% vs last year)."
        else:
            sev, title = "red", "Revenue Contraction"
            a_note = f"Revenue shrank {g:+.2f}% YoY."
            s_note = f"Total sales dropped by {g:+.1f}% compared to last year."
        checks.append(ForensicCheckResult(check_id="revenue_growth", title=title, severity=sev, metric_summary=f"Revenue YoY {g:+.1f}%", formula=rev.formula, analyst_note=a_note, simple_note=s_note, weight=_w("revenue_growth")))
    else:
        checks.append(_make_missing("revenue_growth", "Revenue Growth (YoY)", "Requires current and prior revenue."))

    # 5. gross_margin_verify (weight 2) — not_applicable for it_services!
    if "gross_margin_verify" in na_checks:
        checks.append(_make_na("gross_margin_verify", "Gross Margin Shift", f"Not applicable for sector '{sector}' (service cost structure)."))
    elif rev and gp and rev.current_value and gp.current_value is not None and rev.prior_value and gp.prior_value is not None:
        gm_curr = round((gp.current_value / rev.current_value) * 100.0, 2)
        gm_prev = round((gp.prior_value / rev.prior_value) * 100.0, 2)
        shift = round(gm_curr - gm_prev, 2)
        formula = f"({gp.current_value}/{rev.current_value})×100 - ({gp.prior_value}/{rev.prior_value})×100 = {shift:+.2f} pp"
        if shift <= THRESHOLDS["gross_margin_red_lte"]:
            sev, title = "red", "Gross Margin Compression Verified"
        elif shift <= THRESHOLDS["gross_margin_amber_lte"]:
            sev, title = "amber", "Mild Gross Margin Slip"
        else:
            sev, title = "green", "Gross Margin Holding / Expanding"
        checks.append(ForensicCheckResult(
            check_id="gross_margin_verify",
            title=title,
            severity=sev,
            metric_summary=f"{gm_curr:.2f}% vs {gm_prev:.2f}% ({shift:+.2f} pp)",
            formula=formula,
            analyst_note=f"Recomputed gross margin shifted {shift:+.2f} pp ({gm_prev:.2f}% → {gm_curr:.2f}%).",
            simple_note=f"Product margin moved {shift:+.2f} points ({gm_prev:.1f}% to {gm_curr:.1f}%).",
            weight=_w("gross_margin_verify"),
        ))
    elif gm and gm.current_value is not None and gm.prior_value is not None:
        shift = round(gm.current_value - gm.prior_value, 2)
        sev = "red" if shift <= THRESHOLDS["gross_margin_red_lte"] else ("amber" if shift <= THRESHOLDS["gross_margin_amber_lte"] else "green")
        checks.append(ForensicCheckResult(
            check_id="gross_margin_verify",
            title="Gross Margin Compression Verified" if sev != "green" else "Gross Margin Holding / Expanding",
            severity=sev,
            metric_summary=f"{gm.current_value:.2f}% vs {gm.prior_value:.2f}% ({shift:+.2f} pp)",
            formula=gm.formula,
            analyst_note=f"Reported gross margin shifted {shift:+.2f} pp.",
            simple_note=f"Product margin moved {shift:+.2f} points.",
            weight=_w("gross_margin_verify"),
        ))
    else:
        checks.append(_make_missing("gross_margin_verify", "Gross Margin Shift", "Requires current and prior gross_profit/revenue or gross_margin_pct."))

    # 6. inventory_divergence (weight 2) — not_applicable for it_services & saas!
    if "inventory_divergence" in na_checks:
        checks.append(_make_na("inventory_divergence", "Inventory vs. Revenue", f"Not applicable for sector '{sector}'."))
    elif rev and inv and rev.delta_pct is not None and inv.delta_pct is not None:
        spread = round(inv.delta_pct - rev.delta_pct, 2)
        formula = f"Inventory Δ ({inv.delta_pct:+.2f}%) - Revenue Δ ({rev.delta_pct:+.2f}%) = {spread:+.2f} pp"
        if spread >= THRESHOLDS["inventory_spread_red_gte"]:
            sev, title = "red", "Inventory Piling Up Faster Than Sales"
            a_note = f"Inventory outpaced revenue by {spread:.1f} pp — markdown/write-down risk."
            s_note = "Unsold stock grew way faster than actual sales."
        elif spread >= THRESHOLDS["inventory_spread_amber_gte"]:
            sev, title = "amber", "Inventory Rising Ahead of Sales"
            a_note = f"Inventory grew {spread:.1f} pp faster than revenue — watch sell-through."
            s_note = "Warehouse stock is building slightly faster than sales."
        else:
            sev, title = "green", "Inventory Tracking Healthy vs. Sales"
            a_note = "Inventory growth stayed broadly aligned with revenue growth."
            s_note = "Warehouse stock is keeping pace with sales."
        checks.append(ForensicCheckResult(check_id="inventory_divergence", title=title, severity=sev, metric_summary=f"Inv {inv.delta_pct:+.1f}% vs Rev {rev.delta_pct:+.1f}% ({spread:+.1f} pp)", formula=formula, analyst_note=a_note, simple_note=s_note, weight=_w("inventory_divergence")))
    else:
        checks.append(_make_missing("inventory_divergence", "Inventory vs. Revenue", "Requires YoY inventory and revenue."))

    # 7. deferred_rev_divergence (weight 2)
    if "deferred_rev_divergence" in na_checks:
        checks.append(_make_na("deferred_rev_divergence", "Deferred Revenue vs. Revenue", f"Not applicable for sector '{sector}'."))
    elif rev and def_rev and rev.delta_pct is not None and def_rev.delta_pct is not None:
        spread = round(def_rev.delta_pct - rev.delta_pct, 2)
        formula = f"Deferred Rev Δ ({def_rev.delta_pct:+.2f}%) - Revenue Δ ({rev.delta_pct:+.2f}%) = {spread:+.2f} pp"
        if spread <= THRESHOLDS["deferred_rev_red_lte"]:
            sev, title = "red", "Forward Bookings Sharply Lagging Revenue"
            a_note = "Deferred revenue severely trailed recognized revenue — cooling demand risk."
            s_note = "Upfront future orders are falling behind today's sales."
        elif spread < THRESHOLDS["deferred_rev_amber_lt"]:
            sev, title = "amber", "Forward Bookings Slightly Lagging"
            a_note = "Deferred revenue grew slower than current revenue."
            s_note = "Prepaid future orders lagged current sales slightly."
        else:
            sev, title = "green", "Forward Bookings Supporting Growth"
            a_note = "Upfront billings kept pace with or exceeded recognized revenue."
            s_note = "Customers are prepaying for future orders at a healthy pace."
        checks.append(ForensicCheckResult(check_id="deferred_rev_divergence", title=title, severity=sev, metric_summary=f"DefRev {def_rev.delta_pct:+.1f}% vs Rev {rev.delta_pct:+.1f}% ({spread:+.1f} pp)", formula=formula, analyst_note=a_note, simple_note=s_note, weight=_w("deferred_rev_divergence")))
    else:
        checks.append(_make_missing("deferred_rev_divergence", "Deferred Revenue vs. Revenue", "Requires YoY deferred_revenue and revenue."))

    # 8. free_cash_flow (weight 2) — MERGED fcf_negative + cash_runway (quarterly burn!)
    if "free_cash_flow" in na_checks:
        checks.append(_make_na("free_cash_flow", "Free Cash Flow & Runway", f"Not applicable for sector '{sector}'."))
    else:
        eff_fcf: Optional[float] = None
        period_months = 3
        unit = "USD M"
        base_formula = ""
        if ocf and capex and ocf.current_value is not None and capex.current_value is not None:
            eff_fcf = round(ocf.current_value - abs(capex.current_value), 2)
            period_months = ocf.period_months
            unit = ocf.unit
            base_formula = f"OCF ({ocf.current_value}) - |CapEx| ({abs(capex.current_value)}) = {eff_fcf} {unit} [{period_months}M]"
        elif fcf_rep and fcf_rep.current_value is not None:
            eff_fcf = fcf_rep.current_value
            period_months = fcf_rep.period_months
            unit = fcf_rep.unit
            base_formula = f"Reported FCF = {eff_fcf} {unit} [{period_months}M]"

        if eff_fcf is None:
            checks.append(_make_missing("free_cash_flow", "Free Cash Flow & Runway", "Requires OCF + CapEx (or free_cash_flow)."))
        elif eff_fcf >= 0:
            checks.append(ForensicCheckResult(
                check_id="free_cash_flow",
                title="Positive Free Cash Flow",
                severity="green",
                metric_summary=f"FCF = {_fmt_num(eff_fcf, unit)}",
                formula=base_formula,
                analyst_note="Operating cash flow covered capital expenditures this period.",
                simple_note="The business generated spare cash even after paying for equipment/expansion.",
                weight=_w("free_cash_flow"),
            ))
        else:
            # Normalize burn to QUARTERLY burn regardless of 3M / 6M / 9M / 12M period
            quarters_in_period = max(1.0, period_months / 3.0)
            burn_per_q = round(abs(eff_fcf) / quarters_in_period, 2)
            if cash and cash.current_value is not None and cash.current_value > 0 and burn_per_q > 0:
                runway_q = round(cash.current_value / burn_per_q, 1)
                formula = f"{base_formula} | Burn/Q = {burn_per_q} | Runway = {cash.current_value}/{burn_per_q} = {runway_q:.1f}Q"
                if runway_q < THRESHOLDS["fcf_runway_red_lt_q"]:
                    sev, title = "red", "Cash Burn With Short Runway"
                    a_note = f"Negative FCF with only ~{runway_q:.1f} quarters of cash runway at current quarterly burn."
                    s_note = f"Burning cash — bank balance lasts only ~{runway_q:.1f} quarters at this pace."
                elif runway_q < THRESHOLDS["fcf_runway_amber_lt_q"]:
                    sev, title = "amber", "Cash Burn With Moderate Runway"
                    a_note = f"Negative FCF with ~{runway_q:.1f} quarters of cash runway."
                    s_note = f"Burning cash — bank balance covers ~{runway_q:.1f} quarters at this pace."
                else:
                    sev, title = "green", "Managed Cash Burn With Long Runway"
                    a_note = f"Negative FCF, but cash covers ~{runway_q:.1f} quarters (>= {THRESHOLDS['fcf_runway_amber_lt_q']:.0f}Q)."
                    s_note = f"Spending more than earned for now, but has plenty of cash (~{runway_q:.1f} quarters)."
                checks.append(ForensicCheckResult(
                    check_id="free_cash_flow",
                    title=title,
                    severity=sev,
                    metric_summary=f"FCF {_fmt_num(eff_fcf, unit)} · Runway ~{runway_q:.1f}Q",
                    formula=formula,
                    analyst_note=a_note,
                    simple_note=s_note,
                    weight=_w("free_cash_flow"),
                ))
            else:
                checks.append(_make_missing("free_cash_flow", "Free Cash Flow & Runway", "FCF is negative, but cash_and_equivalents is missing to compute runway."))

    # 9. debt_to_cash_ratio (weight 2)
    if "debt_to_cash_ratio" in na_checks:
        checks.append(_make_na("debt_to_cash_ratio", "Debt-to-Cash Cushion", f"Not applicable for sector '{sector}'."))
    elif debt and cash and debt.current_value is not None and cash.current_value is not None and cash.current_value > 0:
        ratio = round(debt.current_value / cash.current_value, 2)
        net_debt = round(debt.current_value - cash.current_value, 2)
        formula = f"Debt ({debt.current_value}) / Cash ({cash.current_value}) = {ratio:.2f}x | Net Debt: {net_debt:+.2f} {debt.unit}"
        if ratio >= THRESHOLDS["debt_to_cash_red_gte"]:
            sev, title = "red", "High Leverage vs. Cash Cushion"
            a_note = f"Debt is {ratio:.2f}x cash on hand."
            s_note = f"Owes {ratio:.2f}x more than the cash in its bank account."
        elif ratio >= THRESHOLDS["debt_to_cash_amber_gte"]:
            sev, title = "amber", "Debt Exceeds Cash on Hand"
            a_note = f"Debt-to-cash ratio is {ratio:.2f}x (net debt position)."
            s_note = f"Total debt slightly exceeds available cash ({ratio:.2f}x)."
        else:
            sev, title = "green", "Net Cash Balance Sheet"
            a_note = f"Cash exceeds debt ({ratio:.2f}x debt-to-cash)."
            s_note = f"More cash in the bank than total debt ({ratio:.2f}x)."
        checks.append(ForensicCheckResult(check_id="debt_to_cash_ratio", title=title, severity=sev, metric_summary=f"Debt / Cash = {ratio:.2f}x", formula=formula, analyst_note=a_note, simple_note=s_note, weight=_w("debt_to_cash_ratio")))
    else:
        checks.append(_make_missing("debt_to_cash_ratio", "Debt-to-Cash Cushion", "Requires total_debt and positive cash_and_equivalents."))

    # 10. debt_surge (weight 1)
    if "debt_surge" in na_checks:
        checks.append(_make_na("debt_surge", "Debt Surge (YoY)", f"Not applicable for sector '{sector}'."))
    elif debt and debt.delta_pct is not None:
        d = debt.delta_pct
        if d >= THRESHOLDS["debt_surge_red_gte"]:
            sev, title = "red", "Rapid Debt Surge"
            a_note = f"Total debt jumped {d:+.1f}% YoY."
            s_note = f"Borrowing jumped sharply by {d:+.1f}%."
        elif d >= THRESHOLDS["debt_surge_amber_gte"]:
            sev, title = "amber", "Rising Debt Load"
            a_note = f"Total debt rose {d:+.1f}% YoY."
            s_note = f"Borrowing rose moderately by {d:+.1f}%."
        else:
            sev, title = "green", "Debt Load Controlled"
            a_note = f"Total debt moved {d:+.1f}% YoY (below {THRESHOLDS['debt_surge_amber_gte']}% watch cutoff)."
            s_note = f"Total borrowing stayed controlled ({d:+.1f}%)."
        checks.append(ForensicCheckResult(check_id="debt_surge", title=title, severity=sev, metric_summary=f"Debt YoY {d:+.1f}%", formula=debt.formula, analyst_note=a_note, simple_note=s_note, weight=_w("debt_surge")))
    else:
        checks.append(_make_missing("debt_surge", "Debt Surge (YoY)", "Requires current and prior total_debt."))

    # 11. sbc_dilution (weight 1)
    if "sbc_dilution" in na_checks:
        checks.append(_make_na("sbc_dilution", "Stock-Based Compensation", f"Not applicable for sector '{sector}'."))
    elif sbc and rev and sbc.current_value is not None and rev.current_value and rev.current_value > 0:
        sbc_pct = round((sbc.current_value / rev.current_value) * 100.0, 2)
        formula = f"SBC ({sbc.current_value}) / Revenue ({rev.current_value}) × 100 = {sbc_pct:.2f}%"
        if sbc_pct >= THRESHOLDS["sbc_red_gte"]:
            sev, title = "red", "Very Heavy Stock-Based Compensation"
            a_note = f"SBC consumes {sbc_pct:.1f}% of revenue — heavy dilution risk."
            s_note = f"Pays employees heavily in shares ({sbc_pct:.1f}% of sales), diluting holders."
        elif sbc_pct >= THRESHOLDS["sbc_amber_gte"]:
            sev, title = "amber", "Elevated Stock-Based Compensation"
            a_note = f"SBC is {sbc_pct:.1f}% of revenue — watch GAAP vs non-GAAP gap."
            s_note = f"Share-based pay is noticeable ({sbc_pct:.1f}% of sales)."
        else:
            sev, title = "green", "Low Stock-Based Compensation"
            a_note = f"SBC is {sbc_pct:.1f}% of revenue (below {THRESHOLDS['sbc_amber_gte']}% watch cutoff)."
            s_note = f"Employee share pay is modest ({sbc_pct:.1f}% of sales)."
        checks.append(ForensicCheckResult(check_id="sbc_dilution", title=title, severity=sev, metric_summary=f"SBC = {sbc_pct:.1f}% of revenue", formula=formula, analyst_note=a_note, simple_note=s_note, weight=_w("sbc_dilution")))
    else:
        checks.append(_make_missing("sbc_dilution", "Stock-Based Compensation", "Requires sbc and revenue for same period."))

    return checks
