"""
Track A Verification Script for KaiPo Backend.

Usage:
    # Fast offline verification (math checks, SSRF guard, snapshots, routes)
    python test_track_a.py

    # Live Gemini API end-to-end verification (requires GEMINI_API_KEY in ../.env)
    python test_track_a.py --live
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from app.config import SNAPSHOTS_DIR, has_valid_api_key
from app.gemini_pipeline import benchmark_context_cache, run_full_analysis
from app.live_data import fetch_sec_filing_text
from app.hedging import analyze_hedging_scorecard
from app.main import app
from app.samples import load_sample_content
from app.schemas import ExecutiveClaim, FinancialMetricRaw
from app.snapshots import list_snapshots, load_snapshot, save_snapshot
from app.verifier import compute_fcf_reconciliation_check, run_forensic_checks, verify_metrics


def test_routes() -> None:
    paths = {r.path for r in app.routes if "/api/" in r.path}
    expected = {
        "/api/health",
        "/api/samples",
        "/api/ticker/{ticker}",
        "/api/analyses/{analysis_id}",
        "/api/analyze/sample/{sample_id}",
        "/api/analyze/upload",
        "/api/analyze/sec-url",
        "/api/ask",
        "/api/benchmark/cache",
        "/api/snapshots",
        "/api/snapshots/save/{analysis_id}",
        "/api/debate/audio",
    }
    missing = expected - paths
    assert not missing, f"Missing API routes: {missing}"
    print(f"[PASS] All {len(expected)} API routes registered.")


def test_verifier_all_checks() -> None:
    raw = [
        FinancialMetricRaw(key="revenue", label="Revenue", current_value=1842.0, prior_value=1334.5, unit="INR Cr"),
        FinancialMetricRaw(key="gross_profit", label="Gross Profit", current_value=408.9, prior_value=289.6, unit="INR Cr"),
        FinancialMetricRaw(key="operating_income", label="EBIT", current_value=-94.0, prior_value=-128.5, unit="INR Cr"),
        FinancialMetricRaw(key="net_income", label="PAT", current_value=100.0, prior_value=110.0, unit="INR Cr"),
        FinancialMetricRaw(key="operating_cash_flow", label="OCF", current_value=40.0, prior_value=95.0, unit="INR Cr"),
        FinancialMetricRaw(key="capex", label="CapEx", current_value=345.0, prior_value=198.0, unit="INR Cr"),
        FinancialMetricRaw(key="free_cash_flow", label="Reported FCF", current_value=-285.0, prior_value=-103.0, unit="INR Cr"),
        FinancialMetricRaw(key="inventory", label="Inventory", current_value=624.0, prior_value=412.0, unit="INR Cr"),
        FinancialMetricRaw(key="accounts_receivable", label="Receivables", current_value=486.0, prior_value=318.0, unit="INR Cr"),
        FinancialMetricRaw(key="cash_and_equivalents", label="Cash", current_value=1120.0, prior_value=1680.0, unit="INR Cr"),
        FinancialMetricRaw(key="total_debt", label="Debt", current_value=915.0, prior_value=640.0, unit="INR Cr"),
        FinancialMetricRaw(key="sbc", label="SBC", current_value=220.0, prior_value=140.0, unit="INR Cr"),
        FinancialMetricRaw(key="deferred_revenue", label="Deferred Rev", current_value=1400.0, prior_value=1300.0, unit="INR Cr"),
    ]
    verified, _ = verify_metrics(raw)
    checks = {c.check_id: c for c in run_forensic_checks(verified)}
    fcf_recon = compute_fcf_reconciliation_check(verified)
    assert fcf_recon is not None, "Expected FCF reconciliation check for Honesty Score!"
    checks["fcf_reconciliation"] = fcf_recon
    required = {
        "inventory_divergence",
        "receivables_divergence",
        "cash_conversion",
        "gross_margin_verify",
        "operating_margin_verify",
        "revenue_growth",
        "free_cash_flow",
        "debt_to_cash_ratio",
        "debt_surge",
        "sbc_dilution",
        "deferred_rev_divergence",
        "fcf_reconciliation",
    }
    missing = required - set(checks.keys())
    assert not missing, f"Missing forensic checks: {missing}"
    print(f"[PASS] Verifier triggered all {len(required)} forensic checks:")
    for cid in sorted(required):
        print(f"       - {cid}: [{checks[cid].severity.upper()}] {checks[cid].metric_summary}")


def test_sec_ssrf_guard() -> None:
    try:
        asyncio.run(fetch_sec_filing_text("http://localhost:8000/api/health"))
        raise AssertionError("SSRF guard failed to block localhost URL!")
    except ValueError:
        pass
    try:
        asyncio.run(fetch_sec_filing_text("https://evil.example.com/Archives/edgar/data/1/a.htm"))
        raise AssertionError("SSRF guard failed to block non-SEC host!")
    except ValueError:
        pass
    print("[PASS] SEC EDGAR URL guard blocks non-SEC / non-HTTPS hosts.")


def test_snapshot_roundtrip() -> None:
    # Sanity check list_snapshots works cleanly even when directory is empty
    existing = list_snapshots()
    assert isinstance(existing, list)
    test_file = SNAPSHOTS_DIR / "_selftest_missing.json"
    assert load_snapshot("_selftest_missing") is None
    assert not test_file.exists()
    print(f"[PASS] Snapshot store ready ({len(existing)} snapshot(s) saved).")


def run_live_smoke() -> None:
    if not has_valid_api_key():
        print("[SKIP] --live requested, but GEMINI_API_KEY is not configured in ../.env.")
        return

    for sid in ("us_apex_retail_q2", "in_vayu_motors_q3", "us_nova_cloud_q4"):
        meta, text_content, pdf_bytes = load_sample_content(sid)
        print(f"\n[LIVE] Running full pipeline for {sid}...")
        res = run_full_analysis(
            text_content=text_content or "",
            pdf_bytes=pdf_bytes,
            market_hint=meta.market,
            ticker_hint=meta.ticker,
            enable_search=True,
            is_sample=True,
            sample_id=sid,
        )
        snap_path = save_snapshot(res, sample_id=sid)
        print(
            f"[PASS] {res.company_name} ({res.ticker}): "
            f"Score={res.kaipo_score}/100 ({res.verdict_label}), "
            f"Checks={len(res.python_checks)}, Flags={len(res.flags)}, "
            f"Saved snapshot={snap_path.name}"
        )
        bench = benchmark_context_cache(
            analysis_id=res.analysis_id,
            question="List the top 2 divergences strictly using verified metrics.",
        )
        print(f"       Cache bench: {bench.note}")


def test_hedging_and_dual_quarter() -> None:
    claims = [
        ExecutiveClaim(
            speaker="CEO Mark Ellison",
            quote="Demand is extraordinarily healthy; great question, we are excited about upcoming launches in a dynamic environment.",
            topic="demand",
            tone="evasive",
            location="Q&A",
        ),
        ExecutiveClaim(
            speaker="CFO Diane Brooks",
            quote="We are not providing a specific threshold due to a transient timing shift.",
            topic="margins",
            tone="defensive",
            location="Q&A",
        ),
    ]
    sc = analyze_hedging_scorecard(claims)
    assert sc.overall_hedging_score >= 50, f"Expected elevated hedging score, got {sc.overall_hedging_score}"
    assert len(sc.speaker_scores) == 2
    assert len(sc.evasive_exchanges) == 2
    meta, content, _ = load_sample_content("us_apex_retail_q2")
    assert content and "Q1 FY2026 MANAGEMENT COMMITMENTS" in content, "Dual-quarter prior filing not attached!"
    print(f"[PASS] Hedging scorecard ({sc.overall_hedging_score}/100, {sc.risk_label}) & dual-quarter load OK.")


if __name__ == "__main__":
    test_routes()
    test_verifier_all_checks()
    test_hedging_and_dual_quarter()
    test_sec_ssrf_guard()
    test_snapshot_roundtrip()
    if "--live" in sys.argv:
        run_live_smoke()
    print("\nTrack A + B checks complete.")
