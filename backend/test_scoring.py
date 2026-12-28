"""
Comprehensive Step 7 verification suite for KaiPo's deterministic scoring,
grounding verification, trends, Analyst View validator, sensitivity analysis,
and live 5x extraction stability check (cache OFF).

Usage:
    # Fast offline unit + TCS + Trend + Analyst View + Sensitivity tests
    python test_scoring.py

    # Check exact Gemini model IDs available on your live API key
    python test_scoring.py --list-models

    # Run 5x extraction stability test (cache OFF) on each sample filing
    python test_scoring.py --stability
"""
from __future__ import annotations

import json
import sys
from collections import Counter

from app.config import GEMINI_API_KEY, GEMINI_EXTRACTION_MODEL, has_valid_api_key
from app.rulebook import HEALTH_WEIGHTS, RULEBOOK_VERSION
from app.schemas import (
    AnalystObservation,
    AnalystViewDraft,
    ExecutiveClaim,
    FinancialMetricRaw,
    MetricKey,
)
from app.scoring import compute_bull_bear_bar, compute_health_score, compute_honesty_score
from app.trends import build_trends_from_series, validate_analyst_view
from app.verifier import (
    compute_fcf_reconciliation_check,
    compute_operating_margins,
    normalize_crore_lakh,
    parse_filing_number,
    run_forensic_checks,
    verify_metrics,
)


def _metric(
    key: MetricKey,
    label: str,
    curr: float | None,
    prior: float | None,
    unit: str = "INR Cr",
    *,
    basis: str = "consolidated",
    period_months: int = 3,
    source_row: str = "",
    included_in_op: bool | None = None,
) -> FinancialMetricRaw:
    row = source_row or f"{label} | {curr if curr is not None else 'N/A'} | {prior if prior is not None else 'N/A'}"
    return FinancialMetricRaw(
        key=key,
        label=label,
        current_value=curr,
        prior_value=prior,
        unit=unit,
        basis=basis,  # type: ignore[arg-type]
        period_months=period_months,
        source_row=row,
        included_in_operating_income=included_in_op,
    )


def test_number_parsing_and_grounding() -> None:
    assert parse_filing_number("1,45,463") == 145463.0
    assert parse_filing_number("(1,250.5)") == -1250.5
    assert parse_filing_number("₹1,842.0 Cr") == 1842.0
    assert parse_filing_number("$612.0M") == 612.0
    assert parse_filing_number("23.64%") == 23.64
    assert parse_filing_number("—") is None
    assert normalize_crore_lakh(500.0, "INR Lakh", "INR Cr") == 5.0
    assert normalize_crore_lakh(5.0, "INR Cr", "INR Lakh") == 500.0

    # Source-row grounding rejects fabricated numbers
    good = _metric(MetricKey.revenue, "Revenue", 145463, 130000, source_row="Revenue from operations | 1,45,463 | 1,30,000")
    bad = _metric(MetricKey.net_income, "PAT", 99999, 10000, source_row="Net profit | 12,500 | 10,000")
    standalone = _metric(MetricKey.inventory, "Inventory", 500, 400, basis="standalone", source_row="Inventory | 500 | 400")
    verified, unverified = verify_metrics([good, bad, standalone], expected_basis="consolidated", require_source_row=True)
    assert [m.key for m in verified] == ["revenue"]
    assert {m.key for m in unverified} == {"net_income", "inventory"}
    print("[PASS] Indian number parsing, crore/lakh conversion, source_row check & basis guard OK.")


def test_tcs_sep_2026_exact() -> None:
    """
    Spec test: TCS (quarter to 30 Sep 2026, consolidated, INR crore):
    Operating margin without exceptional items = 24.83% a year ago, 23.64% now -> -1.19 pp = amber.
    """
    # Construct exact INR Cr figures producing 24.83% prior and 23.64% current ex-exceptional
    # Suppose reported operating income includes a 500 Cr one-off gain in current quarter.
    rev_curr, rev_prev = 64000.0, 61000.0
    op_ex_curr = round(rev_curr * 0.2364, 2)  # 15129.60
    op_ex_prev = round(rev_prev * 0.2483, 2)  # 15146.30
    exc_curr, exc_prev = 500.0, 0.0
    op_reported_curr = round(op_ex_curr + exc_curr, 2)  # 15629.60 (includes 500 Cr exceptional gain)
    op_reported_prev = op_ex_prev

    raw = [
        _metric(MetricKey.revenue, "Revenue from Operations", rev_curr, rev_prev),
        _metric(MetricKey.operating_income, "Operating Income (incl. exc)", op_reported_curr, op_reported_prev),
        _metric(MetricKey.exceptional_items, "Exceptional Items", exc_curr, exc_prev, included_in_op=True),
    ]
    verified, unverified = verify_metrics(raw, expected_basis="consolidated", require_source_row=True)
    assert not unverified
    margins = compute_operating_margins(verified)
    assert margins["used_adjustment"] is True
    assert margins["ex_exc_prev"] == 24.83, f"Expected 24.83, got {margins['ex_exc_prev']}"
    assert margins["ex_exc_curr"] == 23.64, f"Expected 23.64, got {margins['ex_exc_curr']}"
    assert margins["ex_exc_shift_pp"] == -1.19, f"Expected -1.19, got {margins['ex_exc_shift_pp']}"

    checks = {c.check_id: c for c in run_forensic_checks(verified, sector="it_services")}
    assert checks["operating_margin_verify"].severity == "amber"
    assert checks["inventory_divergence"].severity == "not_applicable"
    assert checks["gross_margin_verify"].severity == "not_applicable"
    print(
        f"[PASS] TCS Sep 2026 check: 24.83% -> 23.64% (-1.19 pp) = AMBER "
        f"(with exceptional was {margins['with_exc_curr']}%)."
    )


def test_cumulative_cash_conversion_and_all_checks() -> None:
    raw = [
        _metric(MetricKey.revenue, "Revenue", 1080, 1000, period_months=3),           # +8% -> green
        _metric(MetricKey.gross_profit, "Gross Profit", 400, 380, period_months=3),   # 37.04% vs 38.0% (-0.96 pp) -> green
        _metric(MetricKey.operating_income, "EBIT", 150, 160, period_months=3),       # 13.89% vs 16.0% (-2.11 pp) -> amber
        _metric(MetricKey.net_income, "Net Income (3M)", 100, 90, period_months=3),
        _metric(MetricKey.net_income, "Net Income (6M)", 200, 180, period_months=6),
        _metric(MetricKey.operating_cash_flow, "OCF (6M)", 120, 160, period_months=6),# 120/200 = 0.60x (MUST match 6M!) -> amber
        _metric(MetricKey.capex, "CapEx (6M)", 200, 100, period_months=6),            # FCF 6M = -80 -> burn/Q = 40
        _metric(MetricKey.free_cash_flow, "Reported FCF (6M)", -50, 60, period_months=6), # gap +30 -> honesty amber
        _metric(MetricKey.inventory, "Inventory", 300, 220),                          # +36.4% vs +8% (+28.4 pp) -> red
        _metric(MetricKey.accounts_receivable, "AR", 200, 180),                       # +11.1% vs +8% (+3.1 pp) -> green
        _metric(MetricKey.deferred_revenue, "Deferred Rev", 250, 240),                # +4.2% vs +8% (-3.8 pp) -> amber
        _metric(MetricKey.cash_and_equivalents, "Cash", 240, 250),                    # runway = 240/40 = 6.0Q -> amber
        _metric(MetricKey.total_debt, "Total Debt", 500, 400),                        # +25% -> amber; debt/cash = 2.08x -> red
        _metric(MetricKey.sbc, "SBC", 120, 100, period_months=3),                     # 11.1% -> amber
    ]
    verified, unverified = verify_metrics(raw, expected_basis="consolidated", require_source_row=True)
    assert not unverified
    checks = run_forensic_checks(verified, sector="retail")
    by_id = {c.check_id: c for c in checks}
    assert set(by_id.keys()) == set(HEALTH_WEIGHTS.keys()), "Must always return all 11 Health checks!"
    assert all(c.severity in {"green", "amber", "red", "not_applicable", "missing_data"} for c in checks)
    assert by_id["cash_conversion"].severity == "amber" and "6M" in by_id["cash_conversion"].formula
    assert by_id["free_cash_flow"].severity == "amber" and "6.0Q" in by_id["free_cash_flow"].metric_summary
    assert by_id["revenue_growth"].severity == "green"
    assert by_id["debt_to_cash_ratio"].severity == "red"
    assert by_id["debt_surge"].severity == "amber"
    assert by_id["sbc_dilution"].severity == "amber"

    health = compute_health_score(checks, sector="retail")
    assert health.score is not None and health.coverage_text == "11 of 11 applicable checks"
    bull, bear = compute_bull_bear_bar(health.score)
    assert bull == health.score and bear == 100 - health.score

    fcf_recon = compute_fcf_reconciliation_check(verified)
    assert fcf_recon is not None and fcf_recon.severity == "amber"

    claims = [
        ExecutiveClaim(speaker="CEO", quote="Demand is booming!", topic="demand", tone="bullish"),
        ExecutiveClaim(speaker="CFO", quote="Cash is healthy.", topic="cash_flow", tone="bullish"),
        ExecutiveClaim(speaker="CEO", quote="We expect strong FY27.", topic="guidance", tone="bullish"),
    ]
    honesty = compute_honesty_score(claims, checks, fcf_recon)
    # Testable: demand (worst=red->1.0), cash_flow (worst=amber->0.5), fcf_recon (amber->0.5) => sum=2.0/3 => 33
    assert honesty.testable_count == 3 and honesty.untestable_count == 1
    assert honesty.score == 33, f"Expected honesty 33, got {honesty.score}"
    print(f"[PASS] All 11 checks, 6M cash conversion, FCF runway, Health={health.score}/100, Honesty={honesty.score}/100 OK.")


def test_missing_data_and_unsupported_sector() -> None:
    # Under 50% coverage -> "Not enough data"
    tiny = [_metric(MetricKey.revenue, "Revenue", 110, 100)]
    verified, _ = verify_metrics(tiny, require_source_row=True)
    checks = run_forensic_checks(verified, sector="retail")
    health = compute_health_score(checks, sector="retail")
    assert health.score is None and health.status_label == "Not enough data"
    assert compute_bull_bear_bar(health.score) == (None, None)

    # Honesty with 0 testable claims -> "Not enough data"
    honesty = compute_honesty_score([], checks, None)
    assert honesty.score is None and honesty.status_label == "Not enough data"

    # Banks / NBFCs -> unsupported
    bank_checks = run_forensic_checks(verified, sector="banks_nbfc")
    assert all(c.severity == "not_applicable" for c in bank_checks)
    bank_health = compute_health_score(bank_checks, sector="banks_nbfc")
    assert bank_health.score is None and "not supported" in bank_health.status_label.lower()
    print("[PASS] Low-coverage 'Not enough data', empty honesty, and banks_nbfc unsupported OK.")


def test_trends_and_analyst_view_validation() -> None:
    # 1. Too little history (<3 quarters)
    short = build_trends_from_series(
        {"revenue": [{"start": "2026-01-01", "end": "2026-03-31", "val": 100, "basis": "consolidated"}]},
        basis="consolidated",
        source="uploaded",
    )
    assert short.status == "not_enough_history"

    # 2. Mixed basis rejected
    mixed = build_trends_from_series(
        {
            "revenue": [
                {"start": "2026-01-01", "end": "2026-03-31", "val": 100, "basis": "consolidated"},
                {"start": "2026-04-01", "end": "2026-06-30", "val": 110, "basis": "standalone"},
            ]
        },
        basis="consolidated",
        source="uploaded",
    )
    assert mixed.status == "not_enough_history" and "Mixed" in mixed.note

    # 3. Single quarter derived cleanly from cumulative frames (6M - 3M)
    rev_entries = [
        {"start": "2025-01-01", "end": "2025-03-31", "val": 100, "basis": "consolidated"},
        {"start": "2025-01-01", "end": "2025-06-30", "val": 215, "basis": "consolidated"},  # Q2 derived = 115
        {"start": "2025-01-01", "end": "2025-09-30", "val": 335, "basis": "consolidated"},  # Q3 derived = 120
        {"start": "2026-01-01", "end": "2026-03-31", "val": 120, "basis": "consolidated"},  # YoY +20%
        {"start": "2026-01-01", "end": "2026-06-30", "val": 255, "basis": "consolidated"},  # Q2 derived = 135 (+17.4%)
    ]
    tr = build_trends_from_series({"revenue": rev_entries}, basis="consolidated", unit="USD M", source="uploaded")
    assert tr.status == "ok" and tr.quarter_count == 5
    rev_t = next(m for m in tr.metrics if m.metric_key == "revenue")
    assert any(p.derived_from_cumulative and p.value == 115.0 for p in rev_t.points)
    assert rev_t.direction == "improving" and rev_t.streak_quarters >= 2

    # 4. Analyst View rejects fabricated numbers & missing keys/periods
    draft = AnalystViewDraft(
        observations=[
            AnalystObservation(
                headline="Valid revenue rise",
                metric_keys=["revenue"],
                periods=["Q2 CY2026"],
                reading="possible problem",
                explanation="Revenue reached 135 USD M in Q2 CY2026.",
                what_would_confirm="Watch Q3 CY2026 bookings.",
            ),
            AnalystObservation(
                headline="Fabricated number",
                metric_keys=["revenue"],
                periods=["Q2 CY2026"],
                reading="unclear",
                explanation="Revenue jumped to 987.6 USD M suddenly.",
                what_would_confirm="Check footnotes.",
            ),
            AnalystObservation(
                headline="Unknown metric",
                metric_keys=["fake_metric"],
                periods=["Q2 CY2026"],
                reading="one-off",
                explanation="Fake metric moved.",
                what_would_confirm="None.",
            ),
        ]
    )
    accepted, rej_count, reasons = validate_analyst_view(draft, trends=tr, metrics=[], checks=[])
    assert len(accepted) == 1 and rej_count == 2
    assert any("987.6" in r for r in reasons)
    assert any("fake_metric" in r for r in reasons)
    print(f"[PASS] Trends (5Q, cumulative derivation OK) & Analyst View validator rejected {rej_count} bad observations.")


def test_weight_sensitivity() -> None:
    """Perturb every Health weight by -1 and +1 (min 1) and report max score movement."""
    samples = {
        "APEX_like": [
            _metric(MetricKey.revenue, "Revenue", 612, 587.3, "USD M"),
            _metric(MetricKey.gross_profit, "GP", 228.9, 239.6, "USD M"),
            _metric(MetricKey.operating_income, "EBIT", 31.2, 49.5, "USD M"),
            _metric(MetricKey.net_income, "NI", 21.8, 36.4, "USD M"),
            _metric(MetricKey.operating_cash_flow, "OCF", 9.1, 41.2, "USD M"),
            _metric(MetricKey.capex, "CapEx", 22.5, 19.8, "USD M"),
            _metric(MetricKey.inventory, "Inventory", 398.2, 303.0, "USD M"),
            _metric(MetricKey.accounts_receivable, "AR", 114.6, 91.8, "USD M"),
            _metric(MetricKey.cash_and_equivalents, "Cash", 142.0, 198.5, "USD M"),
            _metric(MetricKey.total_debt, "Debt", 418.0, 342.6, "USD M"),
            _metric(MetricKey.sbc, "SBC", 14.5, 12.1, "USD M"),
        ],
        "VAYU_like": [
            _metric(MetricKey.revenue, "Revenue", 1842, 1334.5, "INR Cr"),
            _metric(MetricKey.gross_profit, "GP", 408.9, 289.6, "INR Cr"),
            _metric(MetricKey.operating_income, "EBIT", -94.0, -128.5, "INR Cr"),
            _metric(MetricKey.net_income, "NI", -132.4, -149.2, "INR Cr"),
            _metric(MetricKey.operating_cash_flow, "OCF", -68.0, -112.0, "INR Cr"),
            _metric(MetricKey.capex, "CapEx", 345.0, 198.0, "INR Cr"),
            _metric(MetricKey.inventory, "Inventory", 624.0, 412.0, "INR Cr"),
            _metric(MetricKey.accounts_receivable, "AR", 486.0, 318.0, "INR Cr"),
            _metric(MetricKey.cash_and_equivalents, "Cash", 1120.0, 1680.0, "INR Cr"),
            _metric(MetricKey.total_debt, "Debt", 915.0, 640.0, "INR Cr"),
            _metric(MetricKey.sbc, "SBC", 54.0, 41.0, "INR Cr"),
        ],
        "NVCL_like": [
            _metric(MetricKey.revenue, "Revenue", 486, 398, "USD M"),
            _metric(MetricKey.gross_profit, "GP", 373.2, 298.1, "USD M"),
            _metric(MetricKey.operating_income, "EBIT", 68.4, 41.2, "USD M"),
            _metric(MetricKey.net_income, "NI", 74.2, 48.0, "USD M"),
            _metric(MetricKey.operating_cash_flow, "OCF", 148.5, 104.2, "USD M"),
            _metric(MetricKey.capex, "CapEx", 24.5, 21.0, "USD M"),
            _metric(MetricKey.accounts_receivable, "AR", 194.0, 162.5, "USD M"),
            _metric(MetricKey.deferred_revenue, "DefRev", 542.0, 438.0, "USD M"),
            _metric(MetricKey.cash_and_equivalents, "Cash", 1240.0, 1065.0, "USD M"),
            _metric(MetricKey.total_debt, "Debt", 350.0, 400.0, "USD M"),
            _metric(MetricKey.sbc, "SBC", 88.5, 76.4, "USD M"),
        ],
    }
    base_weights = {cid: w for cid, (w, _) in HEALTH_WEIGHTS.items()}
    print(f"\n[SENSITIVITY] Rulebook {RULEBOOK_VERSION} (±1 weight perturbation):")
    for name, raw in samples.items():
        sector = "saas" if "NVCL" in name else ("manufacturing_ev" if "VAYU" in name else "retail")
        vm, _ = verify_metrics(raw, expected_basis="consolidated", require_source_row=True)
        checks = run_forensic_checks(vm, sector=sector)  # type: ignore[arg-type]
        base = compute_health_score(checks, sector=sector).score  # type: ignore[arg-type]
        min_s = base
        max_s = base
        for cid, w in base_weights.items():
            for delta in (-1, 1):
                new_w = max(1, w + delta)
                if new_w == w:
                    continue
                mod = dict(base_weights)
                mod[cid] = new_w
                s = compute_health_score(checks, sector=sector, weights_override=mod).score  # type: ignore[arg-type]
                if s is not None:
                    min_s = min(min_s, s)
                    max_s = max(max_s, s)
        print(f"       - {name}: base={base} | range=[{min_s}, {max_s}] | max_shift=±{max(abs(base-min_s), abs(max_s-base))}")


def list_live_models() -> None:
    if not has_valid_api_key():
        print("[SKIP] --list-models requires GEMINI_API_KEY in ../.env.")
        return
    from google import genai
    client = genai.Client(api_key=GEMINI_API_KEY)
    print("\n[LIVE MODELS] Models available on your API key:")
    for m in client.models.list():
        name = getattr(m, "name", "")
        if "gemini" in name.lower():
            print("  -", name)


def run_stability_test() -> None:
    if not has_valid_api_key():
        print("[SKIP] --stability requires GEMINI_API_KEY in ../.env.")
        return
    from google import genai
    from app.gemini_pipeline import _run_structured_extraction
    from app.samples import load_sample_content

    client = genai.Client(api_key=GEMINI_API_KEY)
    print(f"\n[STABILITY] Running 5x extraction (cache OFF) with pinned model '{GEMINI_EXTRACTION_MODEL}':")
    for sid in ("us_apex_retail_q2", "in_vayu_motors_q3", "us_nova_cloud_q4"):
        meta, text_content, pdf_bytes = load_sample_content(sid)
        scores: list[int | None] = []
        honesty_scores: list[int | None] = []
        models_used: list[str] = []
        key_sets: list[tuple[str, ...]] = []
        import time

        for run_i in range(1, 6):
            try:
                ext, _, used_model, _, used_fb = _run_structured_extraction(
                    client=client,
                    text_blob=text_content or "",
                    pdf_bytes=pdf_bytes,
                    prior_pdf_bytes=None,
                    audio_bytes=None,
                    audio_mime=None,
                    market_hint=meta.market,
                    ticker_hint=meta.ticker,
                    use_extraction_cache=False,
                )
            except Exception as exc:
                print(f"    [run {run_i} error] {type(exc).__name__}: {exc}")
                time.sleep(2.5)
                continue
            vm, _ = verify_metrics(ext.metrics, expected_basis=ext.statement_basis, source_text=text_content or "", require_source_row=True)
            ch = run_forensic_checks(vm, sector=ext.sector)
            hd = compute_health_score(ch, sector=ext.sector)
            hon = compute_honesty_score(ext.claims, ch, compute_fcf_reconciliation_check(vm))
            scores.append(hd.score)
            honesty_scores.append(hon.score)
            models_used.append(f"{used_model}{'*fb' if used_fb else ''}")
            key_sets.append(tuple(sorted(m.key for m in vm)))
            time.sleep(1.0)
        print(f"  {sid}:")
        print(f"    health_scores  = {scores} (counts={dict(Counter(scores))})")
        print(f"    honesty_scores = {honesty_scores} (counts={dict(Counter(honesty_scores))})")
        print(f"    models_used    = {models_used}")
        print(f"    unique_keysets = {len(set(key_sets))}")


if __name__ == "__main__":
    test_number_parsing_and_grounding()
    test_tcs_sep_2026_exact()
    test_cumulative_cash_conversion_and_all_checks()
    test_missing_data_and_unsupported_sector()
    test_trends_and_analyst_view_validation()
    test_weight_sensitivity()
    if "--list-models" in sys.argv:
        list_live_models()
    if "--stability" in sys.argv:
        run_stability_test()
    print("\nAll offline scoring tests passed.")
