"""
Unit tests for KaiPo's deterministic Portfolio Allocator (offline, zero LLM calls).

Usage:
    python backend/test_allocator.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.allocator import compute_deterministic_allocations
from app.main import app
from app.schemas import AllocationItem


def _item(name: str, health: int | None, honesty: int | None, verdict: str, status: str = "allocated") -> AllocationItem:
    return AllocationItem(
        input_name=name,
        resolved_name=name,
        ticker=name,
        health_score=health,
        honesty_score=honesty,
        verdict_label=verdict,
        status=status,  # type: ignore[arg-type]
    )


def test_total_equals_budget_and_guardrails_exclude() -> None:
    items = [
        _item("GOOD", 88, 90, "Clean & Backed"),           # Quality = 88.8 -> eligible
        _item("DECENT", 62, 60, "Mixed Signals"),          # Quality = 61.2 -> eligible
        _item("OKAY", 55, 50, "Mixed Signals"),            # Quality = 53.0 -> eligible
        _item("REDFLAG", 22, 40, "Red Flag Alert"),        # Excluded (Health < 30 & verdict)
        _item("LOWHON", 70, 20, "Mixed Signals"),          # Excluded (Honesty < 25)
    ]
    total, unalloc = compute_deterministic_allocations(items, 10000.0)
    assert total == 10000.0, f"Expected total=10000.0, got {total}"
    assert unalloc == 0.0, f"Expected unalloc=0.0, got {unalloc}"
    assert round(sum(i.allocation_amount for i in items), 2) == 10000.0
    assert round(sum(i.allocation_pct for i in items), 2) == 100.0

    by_name = {i.ticker: i for i in items}
    assert by_name["REDFLAG"].status == "excluded" and by_name["REDFLAG"].allocation_amount == 0.0
    assert by_name["LOWHON"].status == "excluded" and by_name["LOWHON"].allocation_amount == 0.0
    assert by_name["GOOD"].status == "allocated"
    assert by_name["DECENT"].status == "allocated"
    assert by_name["OKAY"].status == "allocated"
    # Higher quality receives >= lower quality
    assert by_name["GOOD"].allocation_pct >= by_name["DECENT"].allocation_pct >= by_name["OKAY"].allocation_pct
    print(f"[PASS] Guardrails & exact budget sum OK: {[(i.ticker, i.status, i.allocation_pct, i.allocation_amount) for i in items]}")


def test_higher_quality_gets_more_allocation() -> None:
    items = [
        _item("HIGH", 90, 90, "Clean & Backed"),   # Q=90 -> w=65
        _item("LOW", 50, 50, "Mixed Signals"),     # Q=50 -> w=25
    ]
    total, unalloc = compute_deterministic_allocations(items, 1000.0)
    assert total == 1000.0 and unalloc == 0.0
    assert items[0].allocation_amount > items[1].allocation_amount
    # 65 / (65 + 25) = 72.22% -> capped at 70% for 2 eligible names!
    assert items[0].allocation_pct == 70.0
    assert items[1].allocation_pct == 30.0
    assert items[0].allocation_amount == 700.0
    assert items[1].allocation_amount == 300.0
    print("[PASS] Higher-quality dominance & 2-name 70% cap OK.")


def test_diversification_cap_and_redistribution_3_plus() -> None:
    items = [
        _item("SUPER", 98, 98, "Clean & Backed"),  # Q=98 -> raw w=73 (would exceed 40% without cap!)
        _item("MID", 60, 60, "Mixed Signals"),     # Q=60 -> raw w=35
        _item("SMALL", 40, 40, "High Spin Risk"),  # Q=40 -> raw w=15
    ]
    total, unalloc = compute_deterministic_allocations(items, 3333.33)
    assert total == 3333.33 and unalloc == 0.0
    assert round(sum(i.allocation_amount for i in items), 2) == 3333.33
    assert round(sum(i.allocation_pct for i in items), 2) == 100.0
    # SUPER capped at 40%, excess redistributed proportionally to MID & SMALL
    assert items[0].allocation_pct == 40.0
    assert items[1].allocation_pct > items[2].allocation_pct
    assert items[1].allocation_pct <= 40.0
    assert abs(items[1].allocation_pct + items[2].allocation_pct - 60.0) < 0.01
    print(f"[PASS] 3+ name 40% cap + redistribution OK: {[(i.ticker, i.allocation_pct, i.allocation_amount) for i in items]}")


def test_single_eligible_gets_100_pct() -> None:
    items = [
        _item("ONLY", 75, 80, "Clean & Backed"),
        _item("MISSING", None, 80, "Not enough data"),
        _item("BANK", 70, 70, "Sector Not Supported Yet"),
    ]
    total, unalloc = compute_deterministic_allocations(items, 5000.0)
    assert total == 5000.0 and unalloc == 0.0
    assert items[0].allocation_pct == 100.0 and items[0].allocation_amount == 5000.0
    assert items[1].status == "excluded" and items[2].status == "excluded"
    print("[PASS] Single eligible name receives 100% and missing/unsupported excluded OK.")


def test_no_eligible_leaves_full_budget_unallocated() -> None:
    items = [
        _item("BAD1", 20, 20, "Red Flag Alert"),
        _item("BAD2", None, None, "Not enough data"),
        _item("ERR", None, None, "", status="error"),
    ]
    total, unalloc = compute_deterministic_allocations(items, 25000.0)
    assert total == 0.0
    assert unalloc == 25000.0
    assert all(i.allocation_pct == 0.0 and i.allocation_amount == 0.0 for i in items)
    print("[PASS] Zero eligible names leaves 100% unallocated cash OK.")


def test_route_registered() -> None:
    paths = {r.path for r in app.routes if "/api/" in r.path}
    assert "/api/allocate" in paths, f"/api/allocate missing from {paths}"
    print("[PASS] POST /api/allocate registered.")


if __name__ == "__main__":
    test_total_equals_budget_and_guardrails_exclude()
    test_higher_quality_gets_more_allocation()
    test_diversification_cap_and_redistribution_3_plus()
    test_single_eligible_gets_100_pct()
    test_no_eligible_leaves_full_budget_unallocated()
    test_route_registered()
    print("\nAll allocator tests passed.")
