"""
Deterministic mathematical scoring engine for KaiPo.

Computes BOTH scores strictly from rulebook.py + Python check outputs:
  A. Health Score  (also stored as `kaipo_score` for backwards API compatibility)
  B. Honesty Score (tests positive management claims + FCF reconciliation)
  C. Bull / Bear bar = health_score / (100 - health_score)

Gemini NEVER chooses or modifies any score.
"""
from __future__ import annotations

from typing import Optional

from .rulebook import (
    CLAIM_TOPIC_TO_CHECKS,
    CONTRADICTION_VALUES,
    HEALTH_WEIGHTS,
    MIN_HEALTH_COVERAGE_RATIO,
    STATUS_VALUES,
    UNSUPPORTED_SECTORS,
    VERDICT_BANDS,
)
from .schemas import (
    ExecutiveClaim,
    ForensicCheckResult,
    HealthScoreDetail,
    HonestyClaimResult,
    HonestyScoreDetail,
    SectorType,
)


def _verdict_from_score(score: Optional[int], unsupported: bool = False) -> str:
    if unsupported:
        return "Sector Not Supported Yet"
    if score is None:
        return "Not enough data"
    for cutoff, label in VERDICT_BANDS:
        if score >= cutoff:
            return label
    return "Red Flag Alert"


def compute_health_score(
    checks: list[ForensicCheckResult],
    *,
    sector: SectorType = "general",
    weights_override: Optional[dict[str, int]] = None,
) -> HealthScoreDetail:
    """
    Compute Health Score:
        score = 100 * sum(weight * value) / sum(weight of checks that ran)
    where green=1, amber=0.5, red=0.

    Returns score=None + 'Not enough data' if checks that ran cover < 50% of applicable weight.
    """
    if sector in UNSUPPORTED_SECTORS:
        return HealthScoreDetail(
            score=None,
            status_label="Sector not supported yet",
            verdict_label="Sector Not Supported Yet",
            coverage_text="0 of 0 applicable checks (banks/NBFCs unsupported)",
        )

    weight_map = weights_override or {cid: w for cid, (w, _) in HEALTH_WEIGHTS.items()}
    applicable_checks = [c for c in checks if c.check_id in weight_map and c.severity != "not_applicable"]
    ran_checks = [c for c in applicable_checks if c.severity in STATUS_VALUES]

    applicable_weight = sum(weight_map[c.check_id] for c in applicable_checks)
    ran_weight = sum(weight_map[c.check_id] for c in ran_checks)
    applicable_count = len(applicable_checks)
    ran_count = len(ran_checks)
    coverage_ratio = round(ran_weight / applicable_weight, 4) if applicable_weight > 0 else 0.0
    coverage_text = f"{ran_count} of {applicable_count} applicable checks"

    if applicable_weight == 0 or coverage_ratio < MIN_HEALTH_COVERAGE_RATIO:
        return HealthScoreDetail(
            score=None,
            status_label="Not enough data",
            verdict_label="Not enough data",
            ran_weight=ran_weight,
            applicable_weight=applicable_weight,
            coverage_ratio=coverage_ratio,
            ran_count=ran_count,
            applicable_count=applicable_count,
            coverage_text=coverage_text,
        )

    weighted_sum = sum(weight_map[c.check_id] * STATUS_VALUES[c.severity] for c in ran_checks)
    score = int(round((100.0 * weighted_sum) / ran_weight))
    score = max(0, min(100, score))
    verdict = _verdict_from_score(score)

    return HealthScoreDetail(
        score=score,
        status_label=verdict,
        verdict_label=verdict,
        ran_weight=ran_weight,
        applicable_weight=applicable_weight,
        coverage_ratio=coverage_ratio,
        ran_count=ran_count,
        applicable_count=applicable_count,
        coverage_text=coverage_text,
    )


def compute_honesty_score(
    claims: list[ExecutiveClaim],
    checks: list[ForensicCheckResult],
    fcf_reconciliation_check: Optional[ForensicCheckResult] = None,
) -> HonestyScoreDetail:
    """
    Compute Honesty Score:
        score = 100 * (1 - sum(contradiction) / number of testable claims)

    - Only positive ('bullish') claims whose topic maps to at least one check that ran are testable.
    - Red mapped check = contradicted (1.0), amber = partly (0.5), green = supported (0.0).
      When multiple checks map to a topic, take the WORST (highest penalty) check that ran so
      one red warning cannot be hidden behind an unrelated green check.
    - fcf_reconciliation (if runnable) is included as one testable management-presentation item.
    - Untestable claims are listed clearly, NOT scored.
    """
    checks_by_id = {c.check_id: c for c in checks}
    claim_results: list[HonestyClaimResult] = []
    untestable_claims: list[ExecutiveClaim] = []
    penalties: list[float] = []

    for c in claims:
        mapped_ids = CLAIM_TOPIC_TO_CHECKS.get(c.topic, [])
        ran_mapped = [checks_by_id[cid] for cid in mapped_ids if cid in checks_by_id and checks_by_id[cid].severity in CONTRADICTION_VALUES]

        # Only bullish/positive claims are contradiction-tested; cautious/neutral/guidance are untestable
        if c.tone != "bullish" or not mapped_ids or not ran_mapped:
            untestable_claims.append(c)
            reason = (
                "Non-bullish tone (not tested as optimistic claim)."
                if c.tone != "bullish"
                else (
                    f"Topic '{c.topic}' has no direct numeric check in rulebook."
                    if not mapped_ids
                    else "Mapped numeric check(s) lacked data or were not applicable."
                )
            )
            claim_results.append(
                HonestyClaimResult(
                    speaker=c.speaker,
                    quote=c.quote,
                    topic=c.topic,
                    mapped_checks=mapped_ids,
                    test_status="untestable",
                    penalty=None,
                    reason=reason,
                )
            )
            continue

        # Take worst runnable mapped check
        worst = max(ran_mapped, key=lambda chk: CONTRADICTION_VALUES[chk.severity])
        penalty = CONTRADICTION_VALUES[worst.severity]
        penalties.append(penalty)
        if penalty >= 1.0:
            t_status = "contradicted"
        elif penalty >= 0.5:
            t_status = "partly_contradicted"
        else:
            t_status = "supported"

        claim_results.append(
            HonestyClaimResult(
                speaker=c.speaker,
                quote=c.quote,
                topic=c.topic,
                mapped_checks=[chk.check_id for chk in ran_mapped],
                test_status=t_status,
                penalty=penalty,
                reason=f"Tested against {worst.check_id} ({worst.severity.upper()}: {worst.metric_summary}).",
            )
        )

    # Fold fcf_reconciliation into Honesty Score (moved out of Health per spec)
    if fcf_reconciliation_check and fcf_reconciliation_check.severity in CONTRADICTION_VALUES:
        fcf_penalty = CONTRADICTION_VALUES[fcf_reconciliation_check.severity]
        penalties.append(fcf_penalty)
        t_status = "supported" if fcf_penalty == 0 else ("partly_contradicted" if fcf_penalty == 0.5 else "contradicted")
        claim_results.append(
            HonestyClaimResult(
                speaker="Financial Reporting",
                quote="Headline / Reported Free Cash Flow presentation",
                topic="cash_flow",
                mapped_checks=["fcf_reconciliation"],
                test_status=t_status,
                penalty=fcf_penalty,
                reason=fcf_reconciliation_check.metric_summary,
            )
        )

    testable_count = len(penalties)
    contradiction_sum = round(sum(penalties), 2)

    if testable_count == 0:
        return HonestyScoreDetail(
            score=None,
            status_label="Not enough data",
            testable_count=0,
            untestable_count=len(untestable_claims),
            contradiction_sum=0.0,
            claim_results=claim_results,
            untestable_claims=untestable_claims,
            fcf_reconciliation_check=fcf_reconciliation_check,
        )

    score = int(round(100.0 * (1.0 - contradiction_sum / testable_count)))
    score = max(0, min(100, score))
    if score >= 75:
        status_label = "Mostly Backed"
    elif score >= 50:
        status_label = "Mixed Backing"
    else:
        status_label = "High Spin / Contradicted"

    return HonestyScoreDetail(
        score=score,
        status_label=status_label,
        testable_count=testable_count,
        untestable_count=len(untestable_claims),
        contradiction_sum=contradiction_sum,
        claim_results=claim_results,
        untestable_claims=untestable_claims,
        fcf_reconciliation_check=fcf_reconciliation_check,
    )


def compute_bull_bear_bar(health_score: Optional[int]) -> tuple[Optional[int], Optional[int]]:
    """Bull = health_score, Bear = 100 - health_score (None when insufficient data)."""
    if health_score is None:
        return None, None
    return health_score, 100 - health_score
