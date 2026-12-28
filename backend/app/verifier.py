from __future__ import annotations

from typing import Optional
from .schemas import FinancialMetricRaw, ForensicCheckResult, VerifiedMetric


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


def verify_metrics(raw_metrics: list[FinancialMetricRaw]) -> list[VerifiedMetric]:
    """Deterministically compute deltas, % changes, and exact formulas in Python."""
    verified: list[VerifiedMetric] = []

    negative_when_up = {"total_debt", "inventory", "accounts_receivable", "sbc"}
    positive_when_up = {
        "revenue",
        "gross_profit",
        "operating_income",
        "net_income",
        "operating_cash_flow",
        "free_cash_flow",
        "cash_and_equivalents",
        "eps",
        "gross_margin_pct",
        "deferred_revenue",
    }

    for m in raw_metrics:
        delta_abs: Optional[float] = None
        delta_pct: Optional[float] = None
        formula = "Single-period figure (no prior comparison available)"
        signal = "neutral"

        if m.current_value is not None and m.prior_value is not None:
            delta_abs = round(m.current_value - m.prior_value, 2)
            if m.unit.strip() == "%" or m.key.endswith("_pct"):
                delta_pct = delta_abs  # Show percentage-point shift cleanly
                formula = f"({m.current_value:.2f}% - {m.prior_value:.2f}%) = {delta_abs:+.2f} pp"
            else:
                delta_pct = _pct_change(m.current_value, m.prior_value)
                if delta_pct is not None:
                    formula = (
                        f"(({m.current_value} - {m.prior_value}) / |{m.prior_value}|) × 100 "
                        f"= {delta_pct:+.2f}%"
                    )
                else:
                    formula = f"{m.current_value} - {m.prior_value} = {delta_abs:+.2f}"

            key_l = m.key.lower()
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

        verified.append(
            VerifiedMetric(
                key=m.key.lower(),
                label=m.label,
                current_value=m.current_value,
                prior_value=m.prior_value,
                unit=m.unit,
                delta_abs=delta_abs,
                delta_pct=delta_pct,
                period_label=m.period_label,
                source_section=m.source_section,
                formula=formula,
                verified_by_python=True,
                signal=signal,
            )
        )

    return verified


def run_forensic_checks(metrics: list[VerifiedMetric]) -> list[ForensicCheckResult]:
    """Run classic accounting & earnings-quality forensic checks using pure Python math."""
    by_key: dict[str, VerifiedMetric] = {m.key: m for m in metrics}
    checks: list[ForensicCheckResult] = []

    rev = by_key.get("revenue")
    inv = by_key.get("inventory")
    ar = by_key.get("accounts_receivable")
    ni = by_key.get("net_income")
    ocf = by_key.get("operating_cash_flow")
    capex = by_key.get("capex")
    fcf = by_key.get("free_cash_flow")
    gp = by_key.get("gross_profit")
    gm = by_key.get("gross_margin_pct")
    debt = by_key.get("total_debt")
    sbc = by_key.get("sbc")

    # 1. Inventory vs Revenue Divergence
    if rev and inv and rev.delta_pct is not None and inv.delta_pct is not None:
        spread = round(inv.delta_pct - rev.delta_pct, 2)
        formula = f"Inventory Δ ({inv.delta_pct:+.2f}%) - Revenue Δ ({rev.delta_pct:+.2f}%) = {spread:+.2f} pp"
        if spread >= 10:
            checks.append(
                ForensicCheckResult(
                    check_id="inventory_divergence",
                    title="Inventory Piling Up Faster Than Sales",
                    severity="red" if spread >= 18 else "amber",
                    metric_summary=f"Inventory {inv.delta_pct:+.1f}% vs Revenue {rev.delta_pct:+.1f}% ({spread:+.1f} pp spread)",
                    formula=formula,
                    analyst_note=(
                        f"Inventory expansion outpaced top-line revenue growth by {spread:.1f} pp, "
                        "creating risk of markdowns, write-downs, or channel stuffing."
                    ),
                    simple_note=(
                        f"Unsold stock grew {spread:.1f} percentage points faster than actual sales. "
                        "That often means products aren't moving as fast as management hopes."
                    ),
                )
            )
        else:
            checks.append(
                ForensicCheckResult(
                    check_id="inventory_divergence",
                    title="Inventory Tracking Healthy vs. Sales",
                    severity="green",
                    metric_summary=f"Inventory {inv.delta_pct:+.1f}% vs Revenue {rev.delta_pct:+.1f}% ({spread:+.1f} pp spread)",
                    formula=formula,
                    analyst_note="Inventory growth stayed broadly aligned with revenue growth.",
                    simple_note="Warehouse stock is growing at a normal pace compared to sales.",
                )
            )

    # 2. Accounts Receivable vs Revenue Divergence
    if rev and ar and rev.delta_pct is not None and ar.delta_pct is not None:
        spread = round(ar.delta_pct - rev.delta_pct, 2)
        formula = f"Receivables Δ ({ar.delta_pct:+.2f}%) - Revenue Δ ({rev.delta_pct:+.2f}%) = {spread:+.2f} pp"
        if spread >= 10:
            checks.append(
                ForensicCheckResult(
                    check_id="receivables_divergence",
                    title="Uncollected Bills Growing Faster Than Revenue",
                    severity="red" if spread >= 20 else "amber",
                    metric_summary=f"Receivables {ar.delta_pct:+.1f}% vs Revenue {rev.delta_pct:+.1f}% ({spread:+.1f} pp spread)",
                    formula=formula,
                    analyst_note=(
                        "Accounts receivable growth materially exceeded revenue growth, signaling "
                        "slower collections, looser credit terms, or aggressive revenue pull-forward."
                    ),
                    simple_note=(
                        "Customers owe the company way more unpaid bills than sales grew. "
                        "They booked the sale on paper, but haven't collected the cash yet."
                    ),
                )
            )

    # 3. Earnings Quality: Operating Cash Flow vs Net Income
    if ni and ocf and ni.current_value is not None and ocf.current_value is not None and ni.current_value > 0:
        ratio = round(_safe_div(ocf.current_value, ni.current_value) or 0.0, 2)
        formula = f"OCF ({ocf.current_value}) / Net Income ({ni.current_value}) = {ratio:.2f}x"
        if ratio < 0.75:
            checks.append(
                ForensicCheckResult(
                    check_id="cash_conversion",
                    title="Weak Cash Backing for Reported Profit",
                    severity="red" if ratio < 0.55 else "amber",
                    metric_summary=f"OCF / Net Income = {ratio:.2f}x",
                    formula=formula,
                    analyst_note=(
                        f"Cash conversion of {ratio:.2f}x sits below the healthy 0.85x–1.0x institutional benchmark. "
                        "Profit growth is relying heavily on accruals or working capital drag."
                    ),
                    simple_note=(
                        f"For every ₹/$1 of profit announced, only {ratio:.2f} actually arrived as real cash. "
                        "Paper profit without real cash is a classic warning sign."
                    ),
                )
            )
        elif ratio >= 0.95:
            checks.append(
                ForensicCheckResult(
                    check_id="cash_conversion",
                    title="Strong Cash-Backed Earnings",
                    severity="green",
                    metric_summary=f"OCF / Net Income = {ratio:.2f}x",
                    formula=formula,
                    analyst_note=f"Operating cash flow covers {ratio:.2f}x of reported net income, confirming high earnings quality.",
                    simple_note=f"Real cash coming in ({ratio:.2f}x) easily backs up the profits they announced.",
                )
            )

    # 4. Computed Gross Margin Check (independent of headline prose)
    if rev and gp and rev.current_value and gp.current_value:
        calc_gm_curr = round((gp.current_value / rev.current_value) * 100.0, 2)
        calc_gm_prev = (
            round((gp.prior_value / rev.prior_value) * 100.0, 2)
            if rev.prior_value and gp.prior_value
            else None
        )
        if calc_gm_prev is not None:
            shift = round(calc_gm_curr - calc_gm_prev, 2)
            formula = (
                f"({gp.current_value}/{rev.current_value})×100 - ({gp.prior_value}/{rev.prior_value})×100 "
                f"= {calc_gm_curr:.2f}% - {calc_gm_prev:.2f}% = {shift:+.2f} pp"
            )
            severity = "red" if shift <= -2.5 else ("amber" if shift <= -1.0 else "green")
            title = (
                "Gross Margin Compression Verified"
                if shift < -1.0
                else ("Gross Margin Expanding" if shift > 0.5 else "Gross Margin Holding Steady")
            )
            checks.append(
                ForensicCheckResult(
                    check_id="gross_margin_verify",
                    title=title,
                    severity=severity,
                    metric_summary=f"{calc_gm_curr:.2f}% vs {calc_gm_prev:.2f}% ({shift:+.2f} pp)",
                    formula=formula,
                    analyst_note=(
                        f"Recomputed gross margin shifted {shift:+.2f} pp ({calc_gm_prev:.2f}% → {calc_gm_curr:.2f}%). "
                        + (
                            f"Reported headline margin was {gm.current_value:.2f}%."
                            if gm and gm.current_value is not None
                            else ""
                        )
                    ),
                    simple_note=(
                        f"Out of every 100 earned in sales, the company kept {calc_gm_curr:.1f} after product costs "
                        f"(down/up {shift:+.1f} points from {calc_gm_prev:.1f})."
                    ),
                )
            )

    # 5. Free Cash Flow Cross-Check (OCF - CapEx vs reported FCF)
    if ocf and capex and ocf.current_value is not None and capex.current_value is not None:
        abs_capex = abs(capex.current_value)
        computed_fcf = round(ocf.current_value - abs_capex, 2)
        formula = f"OCF ({ocf.current_value}) - |CapEx| ({abs_capex}) = {computed_fcf} {ocf.unit}"
        if fcf and fcf.current_value is not None:
            diff = round(fcf.current_value - computed_fcf, 2)
            formula += f" | Reported FCF: {fcf.current_value} (diff: {diff:+.2f})"
            if abs(diff) > max(1.0, abs(computed_fcf) * 0.08):
                checks.append(
                    ForensicCheckResult(
                        check_id="fcf_reconciliation",
                        title="Free Cash Flow Adjustment Gap",
                        severity="amber",
                        metric_summary=f"Computed {_fmt_num(computed_fcf, ocf.unit)} vs Reported {_fmt_num(fcf.current_value, fcf.unit)}",
                        formula=formula,
                        analyst_note=(
                            "Reported FCF deviates from standard (OCF − CapEx). Check footnotes for "
                            "non-GAAP exclusions, lease adjustments, or one-off capital items."
                        ),
                        simple_note=(
                            "The company's advertised 'free cash' number doesn't match the basic formula "
                            "(cash in minus spending on equipment). Worth reading the fine print."
                        ),
                    )
                )
        elif computed_fcf < 0:
            checks.append(
                ForensicCheckResult(
                    check_id="fcf_negative",
                    title="Negative Free Cash Flow Burn",
                    severity="amber",
                    metric_summary=f"Computed FCF = {_fmt_num(computed_fcf, ocf.unit)}",
                    formula=formula,
                    analyst_note="Heavy capital expenditure exceeded operating cash inflows this period.",
                    simple_note="The company spent more cash on factories/servers/equipment than its business brought in.",
                )
            )

    # 6. Debt Surge Check
    if debt and debt.delta_pct is not None and debt.delta_pct >= 15:
        checks.append(
            ForensicCheckResult(
                check_id="debt_surge",
                title="Rising Debt Load",
                severity="red" if debt.delta_pct >= 30 else "amber",
                metric_summary=f"Total Debt {debt.delta_pct:+.1f}% ({debt.prior_value} → {debt.current_value} {debt.unit})",
                formula=debt.formula,
                analyst_note="Leverage increased materially, elevating interest-expense sensitivity and balance-sheet risk.",
                simple_note=f"Total borrowing jumped by {debt.delta_pct:.1f}%—meaning more future profit must pay interest.",
            )
        )

    # 7. Stock-Based Compensation Dilution Check
    if sbc and rev and sbc.current_value is not None and rev.current_value and rev.current_value > 0:
        sbc_pct = round((sbc.current_value / rev.current_value) * 100.0, 2)
        if sbc_pct >= 10:
            checks.append(
                ForensicCheckResult(
                    check_id="sbc_dilution",
                    title="Heavy Stock-Based Compensation",
                    severity="amber",
                    metric_summary=f"SBC = {sbc_pct:.1f}% of revenue",
                    formula=f"SBC ({sbc.current_value}) / Revenue ({rev.current_value}) × 100 = {sbc_pct:.2f}%",
                    analyst_note=(
                        f"Stock-based compensation consumes {sbc_pct:.1f}% of revenue. Non-GAAP profit may "
                        "look far stronger than GAAP earnings once shareholder dilution is counted."
                    ),
                    simple_note=(
                        f"The company pays employees heavily in company shares ({sbc_pct:.1f}% of sales). "
                        "That hides real salary cost from 'adjusted' profit numbers."
                    ),
                )
            )

    return checks
