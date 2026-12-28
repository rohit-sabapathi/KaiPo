"""
Multi-quarter Trend Engine & Analyst View Anti-Hallucination Validator.

Neither Trends nor Analyst View affects Health Score or Honesty Score.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from .rulebook import TREND_MIN_QUARTERS, TREND_TARGET_MAX_QUARTERS
from .schemas import (
    AnalystObservation,
    AnalystViewDraft,
    BasisType,
    ForensicCheckResult,
    MetricTrend,
    TrendPoint,
    TrendsResult,
    VerifiedMetric,
)
from .verifier import extract_numbers_from_text


def _days_between(start: str, end: str) -> Optional[int]:
    try:
        ds = datetime.strptime(start, "%Y-%m-%d")
        de = datetime.strptime(end, "%Y-%m-%d")
        return (de - ds).days
    except Exception:
        return None


def _quarter_label(end_date: str) -> str:
    try:
        dt = datetime.strptime(end_date, "%Y-%m-%d")
        q = ((dt.month - 1) // 3) + 1
        return f"Q{q} CY{dt.year}"
    except Exception:
        return end_date


def _derive_single_quarters_from_entries(
    entries: list[dict],
    *,
    is_instant: bool = False,
    divisor: float = 1e6,
    basis: BasisType = "consolidated",
    max_quarters: int = TREND_TARGET_MAX_QUARTERS,
) -> list[TrendPoint]:
    """
    Convert SEC/uploaded entries into strictly comparable single-quarter (3M) TrendPoints.
    - For instant/balance-sheet items (receivables, deferred revenue): use end_date snapshot directly.
    - For flow items (revenue, operating income, OCF, net income):
      * Accept direct ~90-day frames (70..115 days).
      * Derive a standalone quarter from cumulative YTD frames (e.g., 9M - 6M, 6M - 3M, 12M - 9M)
        ONLY when both consecutive cumulative frames share the EXACT SAME `start` date!
    """
    if is_instant:
        by_end: dict[str, dict] = {}
        for e in entries:
            end = str(e.get("end", ""))
            if not end or e.get("val") is None:
                continue
            if e.get("basis") and e.get("basis") != basis:
                continue
            if end not in by_end or str(e.get("filed", "")) >= str(by_end[end].get("filed", "")):
                by_end[end] = e
        sorted_ends = sorted(by_end.keys())[-max_quarters:]
        return [
            TrendPoint(
                period_label=_quarter_label(end),
                end_date=end,
                value=round(float(by_end[end]["val"]) / divisor, 2),
                derived_from_cumulative=False,
                basis=basis,
            )
            for end in sorted_ends
        ]

    # Flow items: separate single-quarter vs cumulative by (start, end) duration
    singles: dict[str, TrendPoint] = {}
    by_start: dict[str, dict[str, tuple[int, float, str]]] = {}  # start -> end -> (days, val, filed)

    for e in entries:
        start = str(e.get("start", ""))
        end = str(e.get("end", ""))
        if not start or not end or e.get("val") is None:
            continue
        if e.get("basis") and e.get("basis") != basis:
            continue
        days = _days_between(start, end)
        if days is None:
            continue
        filed = str(e.get("filed", ""))
        val = float(e["val"]) / divisor

        if 70 <= days <= 115:
            if end not in singles or filed >= str(by_start.get(start, {}).get(end, (0, 0, ""))[2]):
                singles[end] = TrendPoint(
                    period_label=_quarter_label(end),
                    end_date=end,
                    value=round(val, 2),
                    derived_from_cumulative=False,
                    basis=basis,
                )
        elif 150 <= days <= 380:
            prev = by_start.get(start, {}).get(end)
            if prev is None or filed >= prev[2]:
                by_start.setdefault(start, {})[end] = (days, val, filed)

    # Derive standalone quarters from cumulative frames sharing the exact same fiscal start date
    for start, ends_map in by_start.items():
        ordered = sorted(ends_map.items(), key=lambda kv: kv[1][0])  # sorted by duration ascending
        for i in range(1, len(ordered)):
            prev_end, (prev_days, prev_val, _) = ordered[i - 1]
            curr_end, (curr_days, curr_val, _) = ordered[i]
            delta_days = curr_days - prev_days
            # Only derive if difference is cleanly ~1 quarter (70..115 days) and direct quarter missing
            if 70 <= delta_days <= 115 and curr_end not in singles:
                singles[curr_end] = TrendPoint(
                    period_label=_quarter_label(curr_end),
                    end_date=curr_end,
                    value=round(curr_val - prev_val, 2),
                    derived_from_cumulative=True,
                    basis=basis,
                )
        # Also handle 6M minus a direct 3M quarter sharing the same start date
        for curr_end, (curr_days, curr_val, _) in ordered:
            if 155 <= curr_days <= 205 and curr_end not in singles:
                # Find any direct single quarter ending ~90 days earlier
                for s_end, s_pt in list(singles.items()):
                    dd = _days_between(s_end, curr_end)
                    if dd is not None and 70 <= dd <= 115:
                        # Check if s_end could be the first quarter of this start year
                        q1_days = _days_between(start, s_end)
                        if q1_days is not None and 70 <= q1_days <= 115 and s_pt.value is not None:
                            singles[curr_end] = TrendPoint(
                                period_label=_quarter_label(curr_end),
                                end_date=curr_end,
                                value=round(curr_val - s_pt.value, 2),
                                derived_from_cumulative=True,
                                basis=basis,
                            )
                            break

    sorted_keys = sorted(singles.keys())[-max_quarters:]
    return [singles[k] for k in sorted_keys]


def _compute_yoy_and_streak(points: list[TrendPoint], *, lower_is_better: bool = False) -> tuple[Optional[float], str, int]:
    """Attach YoY deltas (matching ~365 days earlier) and compute direction + consecutive streak."""
    deltas: list[float] = []
    for p in points:
        match: Optional[TrendPoint] = None
        for other in points:
            gap = _days_between(other.end_date, p.end_date)
            if gap is not None and 330 <= gap <= 400:
                match = other
                break
        if match and match.value is not None and p.value is not None and match.value != 0:
            yoy = round(((p.value - match.value) / abs(match.value)) * 100.0, 2)
            p.yoy_delta = yoy
            deltas.append(yoy)
        elif match and match.value is not None and p.value is not None:
            # For margin/ratio metrics when prior could be small
            yoy = round(p.value - match.value, 2)
            p.yoy_delta = yoy
            deltas.append(yoy)

    if not deltas:
        return None, "not_enough_history", 0

    latest = deltas[-1]
    if abs(latest) < 0.25:
        direction = "flat"
        streak = 1
    else:
        positive_move = latest > 0
        streak = 0
        for d in reversed(deltas):
            if abs(d) < 0.25:
                break
            if (d > 0) == positive_move:
                streak += 1
            else:
                break
        is_improving = (not positive_move) if lower_is_better else positive_move
        direction = "improving" if is_improving else "deteriorating"

    return latest, direction, streak


def build_trends_from_series(
    raw_series: dict[str, list[dict]],
    *,
    basis: BasisType = "consolidated",
    unit: str = "USD M",
    source: str = "sec_xbrl",
) -> TrendsResult:
    """
    Build comparable single-quarter TrendsResult for:
      revenue, operating_margin_ex_exceptional, cash_conversion, accounts_receivable, deferred_revenue.
    Requires >= 3 quarters; rejects mixed basis entries.
    """
    # Check basis consistency across raw entries
    for metric_name, items in raw_series.items():
        for e in items:
            if e.get("basis") and e["basis"] != basis:
                return TrendsResult(
                    status="not_enough_history",
                    basis=basis,
                    quarter_count=0,
                    source=source,
                    note=f"Mixed statement basis detected in '{metric_name}' ({e['basis']} vs {basis}) — trends skipped.",
                    metrics=[],
                )

    divisor = 1.0 if source != "sec_xbrl" else 1e6
    rev_pts = _derive_single_quarters_from_entries(raw_series.get("revenue", []), is_instant=False, divisor=divisor, basis=basis)
    op_pts = _derive_single_quarters_from_entries(raw_series.get("operating_income", []), is_instant=False, divisor=divisor, basis=basis)
    exc_pts = _derive_single_quarters_from_entries(raw_series.get("exceptional_items", []), is_instant=False, divisor=divisor, basis=basis)
    ocf_pts = _derive_single_quarters_from_entries(raw_series.get("operating_cash_flow", []), is_instant=False, divisor=divisor, basis=basis)
    ni_pts = _derive_single_quarters_from_entries(raw_series.get("net_income", []), is_instant=False, divisor=divisor, basis=basis)
    ar_pts = _derive_single_quarters_from_entries(raw_series.get("accounts_receivable", []), is_instant=True, divisor=divisor, basis=basis)
    def_pts = _derive_single_quarters_from_entries(raw_series.get("deferred_revenue", []), is_instant=True, divisor=divisor, basis=basis)

    # Derived series: operating_margin_ex_exceptional (%)
    rev_by_end = {p.end_date: p for p in rev_pts}
    exc_by_end = {p.end_date: p for p in exc_pts}
    om_pts: list[TrendPoint] = []
    for p in op_pts:
        rp = rev_by_end.get(p.end_date)
        if rp and rp.value and p.value is not None:
            adj_op = p.value
            ep = exc_by_end.get(p.end_date)
            if ep and ep.value is not None:
                adj_op = p.value - ep.value
            om_pts.append(
                TrendPoint(
                    period_label=p.period_label,
                    end_date=p.end_date,
                    value=round((adj_op / rp.value) * 100.0, 2),
                    derived_from_cumulative=p.derived_from_cumulative or rp.derived_from_cumulative,
                    basis=basis,
                )
            )

    # Derived series: cash_conversion (x)
    ni_by_end = {p.end_date: p for p in ni_pts}
    cc_pts: list[TrendPoint] = []
    for p in ocf_pts:
        np_ = ni_by_end.get(p.end_date)
        if np_ and np_.value and np_.value > 0 and p.value is not None:
            cc_pts.append(
                TrendPoint(
                    period_label=p.period_label,
                    end_date=p.end_date,
                    value=round(p.value / np_.value, 2),
                    derived_from_cumulative=p.derived_from_cumulative or np_.derived_from_cumulative,
                    basis=basis,
                )
            )

    series_defs = [
        ("revenue", "Revenue", unit, rev_pts, False),
        ("operating_margin_ex_exceptional", "Operating Margin (Ex-Exc.)", "%", om_pts, False),
        ("cash_conversion", "Cash Conversion (OCF/NI)", "x", cc_pts, False),
        ("accounts_receivable", "Accounts Receivable", unit, ar_pts, True),
        ("deferred_revenue", "Deferred Revenue", unit, def_pts, False),
    ]

    max_q = max((len(pts) for _, _, _, pts, _ in series_defs), default=0)
    if max_q < TREND_MIN_QUARTERS:
        return TrendsResult(
            status="not_enough_history",
            basis=basis,
            quarter_count=max_q,
            source=source,
            note=f"Not enough history ({max_q} comparable quarter(s); need >= {TREND_MIN_QUARTERS}).",
            metrics=[],
        )

    out_metrics: list[MetricTrend] = []
    for key, label, m_unit, pts, lower_better in series_defs:
        if len(pts) < TREND_MIN_QUARTERS:
            out_metrics.append(
                MetricTrend(
                    metric_key=key,
                    label=label,
                    unit=m_unit,
                    points=pts,
                    direction="not_enough_history",
                    streak_quarters=0,
                    summary="Not enough history",
                )
            )
            continue
        latest_yoy, direction, streak = _compute_yoy_and_streak(pts, lower_is_better=lower_better)
        if latest_yoy is None:
            summary = f"{len(pts)} quarters tracked; need YoY match (~4 quarters apart) for direction."
        else:
            unit_sfx = " pp" if m_unit == "%" else ("%" if m_unit != "x" else "%")
            summary = f"Latest YoY {latest_yoy:+.1f}{unit_sfx} · {direction} ({streak}Q streak)."
        out_metrics.append(
            MetricTrend(
                metric_key=key,
                label=label,
                unit=m_unit,
                points=pts,
                latest_yoy_delta=latest_yoy,
                direction=direction,
                streak_quarters=streak,
                summary=summary,
            )
        )

    return TrendsResult(
        status="ok",
        basis=basis,
        quarter_count=max_q,
        source=source,
        note=f"{max_q} comparable single quarters ({basis}) loaded via {source}. Does not affect any score.",
        metrics=out_metrics,
    )


def _collect_allowed_numbers(
    trends: Optional[TrendsResult],
    metrics: list[VerifiedMetric],
    checks: list[ForensicCheckResult],
) -> list[float]:
    nums: list[float] = []
    for m in metrics:
        for v in (m.current_value, m.prior_value, m.delta_abs, m.delta_pct):
            if v is not None:
                nums.append(float(v))
    for c in checks:
        nums.extend(extract_numbers_from_text(c.metric_summary))
        nums.extend(extract_numbers_from_text(c.formula))
    if trends:
        for mt in trends.metrics:
            nums.append(float(mt.streak_quarters))
            if mt.latest_yoy_delta is not None:
                nums.append(float(mt.latest_yoy_delta))
            for pt in mt.points:
                if pt.value is not None:
                    nums.append(float(pt.value))
                if pt.yoy_delta is not None:
                    nums.append(float(pt.yoy_delta))
    return nums


def _is_number_allowed(num: float, allowed: list[float]) -> bool:
    # Allow tiny ordinal/small integers like 1, 2, 3, 4 quarters when referring to counts
    if abs(num) in {0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0}:
        return True
    # Allow common calendar years 2018-2030
    if 2018 <= num <= 2030 and float(num).is_integer():
        return True
    for a in allowed:
        tol = max(0.15, abs(a) * 0.02)
        if abs(num - a) <= tol or abs(abs(num) - abs(a)) <= tol:
            return True
    return False


def validate_analyst_view(
    draft: AnalystViewDraft,
    *,
    trends: Optional[TrendsResult],
    metrics: list[VerifiedMetric],
    checks: list[ForensicCheckResult],
    current_period: str = "",
) -> tuple[list[AnalystObservation], int, list[str]]:
    """
    Strictly validate every Gemini Analyst View observation:
    - Reject if any cited metric_key does not exist in trends or verified metrics.
    - Reject if any cited period does not match available trend periods (or current_period).
    - Reject if headline or explanation contains ANY number not present in the verified inputs.
    """
    allowed_keys = {m.key for m in metrics}
    allowed_periods: set[str] = set()
    if current_period:
        allowed_periods.add(current_period.strip().lower())
    if trends:
        for mt in trends.metrics:
            if mt.points:
                allowed_keys.add(mt.metric_key)
            for pt in mt.points:
                allowed_periods.add(pt.period_label.strip().lower())
                allowed_periods.add(pt.end_date.strip().lower())

    allowed_nums = _collect_allowed_numbers(trends, metrics, checks)
    accepted: list[AnalystObservation] = []
    rejected_reasons: list[str] = []

    for obs in draft.observations[:5]:
        bad_keys = [k for k in obs.metric_keys if k not in allowed_keys]
        if bad_keys:
            rejected_reasons.append(f"Rejected '{obs.headline}': unknown metric_key(s) {bad_keys}.")
            continue

        if not obs.metric_keys:
            rejected_reasons.append(f"Rejected '{obs.headline}': no metric_keys cited.")
            continue

        bad_periods = [
            p for p in obs.periods
            if p.strip().lower() not in allowed_periods
            and not any(p.strip().lower() in ap or ap in p.strip().lower() for ap in allowed_periods)
        ]
        if bad_periods:
            rejected_reasons.append(f"Rejected '{obs.headline}': unknown period(s) {bad_periods}.")
            continue

        text_to_check = f"{obs.headline} {obs.explanation}"
        # Strip out exact period tokens like "Q3 CY2025" / "2026-09-30" before checking numbers
        cleaned_text = re.sub(r"\bQ[1-4]\s*(?:CY|FY)?\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b", " ", text_to_check, flags=re.IGNORECASE)
        found_nums = extract_numbers_from_text(cleaned_text)
        fabricated = [n for n in found_nums if not _is_number_allowed(n, allowed_nums)]
        if fabricated:
            rejected_reasons.append(
                f"Rejected '{obs.headline}': contains unverified number(s) {fabricated}."
            )
            continue

        accepted.append(obs)

    return accepted, len(rejected_reasons), rejected_reasons
