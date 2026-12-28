from __future__ import annotations

import re
from collections import defaultdict
from typing import Optional

from .schemas import (
    EvasiveExchange,
    ExecutiveClaim,
    HedgingScorecard,
    SpeakerHedgingScore,
)

# Curated financial-filing hedging, buzzword, and Q&A deflection lexicon
HEDGING_LEXICON: list[str] = [
    "dynamic environment",
    "timing shift",
    "timing shifts",
    "transient",
    "headwind",
    "headwinds",
    "optionality",
    "directionally",
    "shifting macro",
    "macro backdrop",
    "not providing",
    "great question",
    "subject to",
    "normalization",
    "evolving",
    "overhang",
    "temporary",
    "modestly",
    "scaling playbook",
    "visibility",
    "uncertainty",
    "cautious",
    "excited about",
    "optimistic",
    "hopeful",
    "conservative",
    "long-term",
    "outside our control",
]

DEFLECTION_PATTERNS: list[tuple[str, str]] = [
    (r"great question", "Opens with stalling compliment before pivoting."),
    (r"not providing a specific|cannot commit|not guiding", "Declines to give concrete target or threshold."),
    (r"outside our control", "Shifts responsibility to external factors."),
    (r"exciting|excited about|fantastic", "Pivots to upbeat product/marketing buzz instead of answering metric risk."),
    (r"timing shift|transient|temporary", "Frames deterioration as purely temporary without proof."),
]


def _find_matches(text: str, extra_terms: list[str]) -> list[str]:
    low = text.lower()
    hits: list[str] = []
    seen: set[str] = set()
    for term in HEDGING_LEXICON + extra_terms:
        clean = term.strip().lower()
        if len(clean) < 3 or clean in seen:
            continue
        if clean in low:
            seen.add(clean)
            hits.append(clean)
    return hits


def analyze_hedging_scorecard(
    claims: list[ExecutiveClaim],
    extra_detected_terms: Optional[list[str]] = None,
    raw_text: str = "",
) -> HedgingScorecard:
    """Compute per-speaker hedging density, Q&A evasion flags, and CEO-vs-CFO tone gap."""
    extra = extra_detected_terms or []
    by_speaker: dict[str, list[ExecutiveClaim]] = defaultdict(list)
    for c in claims:
        speaker_name = (c.speaker or "Management").strip()
        by_speaker[speaker_name].append(c)

    speaker_scores: list[SpeakerHedgingScore] = []
    evasive_exchanges: list[EvasiveExchange] = []
    total_hits = 0

    for speaker, s_claims in by_speaker.items():
        s_hits: list[str] = []
        evasive = 0
        defensive = 0
        bullish = 0
        cautious = 0

        for c in s_claims:
            hits = _find_matches(c.quote, extra)
            s_hits.extend(hits)
            total_hits += len(hits)

            tone = c.tone.lower()
            if tone == "evasive":
                evasive += 1
            elif tone == "defensive":
                defensive += 1
            elif tone == "bullish":
                bullish += 1
            elif tone == "cautious":
                cautious += 1

            # Check for explicit deflection patterns
            deflection_reasons = [
                reason
                for pattern, reason in DEFLECTION_PATTERNS
                if re.search(pattern, c.quote.lower())
            ]
            if tone in {"evasive", "defensive"} or len(hits) >= 2 or deflection_reasons:
                reason = (
                    deflection_reasons[0]
                    if deflection_reasons
                    else (
                        "Marked evasive/defensive relative to the underlying metric."
                        if tone in {"evasive", "defensive"}
                        else f"High concentration of hedging terms ({len(hits)} detected)."
                    )
                )
                evasive_exchanges.append(
                    EvasiveExchange(
                        speaker=speaker,
                        location=c.location,
                        quote=c.quote,
                        tone=c.tone,
                        matched_terms=hits[:6],
                        reason=reason,
                    )
                )

        n = max(1, len(s_claims))
        raw_score = (
            (len(s_hits) * 14)
            + (evasive * 28)
            + (defensive * 18)
            + (cautious * 8)
        ) / n
        hedging_score = max(0, min(100, int(round(raw_score))))
        dedup_terms = list(dict.fromkeys(s_hits))[:8]

        speaker_scores.append(
            SpeakerHedgingScore(
                speaker=speaker,
                total_claims=len(s_claims),
                hedging_hits=len(s_hits),
                evasive_count=evasive,
                defensive_count=defensive,
                bullish_count=bullish,
                cautious_count=cautious,
                hedging_score=hedging_score,
                matched_terms=dedup_terms,
            )
        )

    speaker_scores.sort(key=lambda s: s.hedging_score, reverse=True)

    # Bonus: scan full filing text if available to capture buzzword density beyond quoted claims
    full_text_hits = _find_matches(raw_text, extra) if raw_text else []
    combined_buzz = max(total_hits, len(full_text_hits))

    # Detect CEO vs CFO tone gap
    ceo_cfo_gap: Optional[str] = None
    ceo_score = next((s for s in speaker_scores if "ceo" in s.speaker.lower() or "md" in s.speaker.lower()), None)
    cfo_score = next((s for s in speaker_scores if "cfo" in s.speaker.lower()), None)
    if ceo_score and cfo_score:
        ceo_bull_ratio = ceo_score.bullish_count / max(1, ceo_score.total_claims)
        cfo_caution_ratio = (cfo_score.cautious_count + cfo_score.defensive_count + cfo_score.evasive_count) / max(1, cfo_score.total_claims)
        if ceo_bull_ratio >= 0.5 and cfo_caution_ratio >= 0.5:
            ceo_cfo_gap = (
                f"Noticeable tone split: {ceo_score.speaker} leans strongly bullish "
                f"({ceo_score.bullish_count}/{ceo_score.total_claims} claims) while {cfo_score.speaker} "
                f"sounds guarded ({cfo_score.cautious_count + cfo_score.defensive_count + cfo_score.evasive_count}/{cfo_score.total_claims} cautious/defensive)."
            )
        elif abs(ceo_score.hedging_score - cfo_score.hedging_score) >= 25:
            higher = ceo_score if ceo_score.hedging_score > cfo_score.hedging_score else cfo_score
            ceo_cfo_gap = (
                f"{higher.speaker} shows notably heavier hedging ({higher.hedging_score}/100) "
                f"than the other executive ({min(ceo_score.hedging_score, cfo_score.hedging_score)}/100)."
            )

    if speaker_scores:
        avg_score = int(round(sum(s.hedging_score for s in speaker_scores) / len(speaker_scores)))
        # Give slight bump if multiple evasive Q&A moments exist
        overall = min(100, avg_score + min(20, len(evasive_exchanges) * 5))
    else:
        overall = min(100, len(full_text_hits) * 10)

    if overall >= 60:
        risk_label = "High Hedging"
        simple = (
            f"Executives used lots of vague, dodging phrases ({combined_buzz} buzzword signals "
            f"and {len(evasive_exchanges)} evasive answer(s)). Read their promises carefully."
        )
        analyst = (
            f"Elevated hedging score ({overall}/100) across {len(speaker_scores)} speaker(s) with "
            f"{len(evasive_exchanges)} flagged defensive/evasive exchange(s). Cross-check Q&A omissions against footnotes."
        )
    elif overall >= 30:
        risk_label = "Moderate Spin"
        simple = (
            f"Some careful corporate spin detected ({combined_buzz} hedging signals). "
            "Not a total dodge, but a few answers stayed vague."
        )
        analyst = (
            f"Moderate hedging ({overall}/100) with {len(evasive_exchanges)} flagged exchange(s). "
            "Certain qualifiers merit follow-up next quarter."
        )
    else:
        risk_label = "Direct & Specific"
        simple = (
            "Management spoke fairly plainly and directly without dodging tough questions."
        )
        analyst = (
            f"Low hedging density ({overall}/100); commentary appears relatively direct and metric-anchored."
        )

    return HedgingScorecard(
        overall_hedging_score=overall,
        risk_label=risk_label,
        speaker_scores=speaker_scores,
        evasive_exchanges=evasive_exchanges[:6],
        ceo_cfo_tone_gap=ceo_cfo_gap,
        total_buzzword_hits=combined_buzz,
        analyst_summary=analyst,
        simple_summary=simple,
    )
