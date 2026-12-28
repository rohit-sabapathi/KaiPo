"""
KaiPo Versioned Rulebook — SINGLE SOURCE OF TRUTH for all checks, thresholds, weights,
claim-topic mappings, sector applicability, and trend rules.

IMPORTANT:
These weights, cutoffs, and mappings are OUR DESIGN CHOICES for transparent, repeatable
hackathon evaluation. They are NOT academic findings, audited standards, or empirically
backtested research results.
"""
from __future__ import annotations

RULEBOOK_VERSION = "2026.12.v1"

RULEBOOK_DISCLAIMER = (
    "Scoring weights, thresholds, and claim mappings in rulebook.py are transparent design choices, "
    "not research results or investment advice."
)

# Value mapping for deterministic score calculation
STATUS_VALUES: dict[str, float] = {
    "green": 1.0,
    "amber": 0.5,
    "red": 0.0,
}

# Minimum fraction of applicable weight that must have runnable checks to emit a Health Score
MIN_HEALTH_COVERAGE_RATIO = 0.50  # Require >=50% of applicable weight so partial filings don't skew scores

# Verdict cutoffs (design choices mapped cleanly from 0-100 Health Score)
VERDICT_BANDS: list[tuple[int, str]] = [
    (75, "Clean & Backed"),     # Strong majority of weighted checks green
    (50, "Mixed Signals"),      # Balanced mix of strengths and watchpoints
    (30, "High Spin Risk"),     # Multiple amber/red operational or cash flags
    (0, "Red Flag Alert"),      # Broad weakness across high-weight checks
]

# Health Score weights (exact spec: 3 = core cash/earnings, 2 = supporting, 1 = narrower warnings)
HEALTH_WEIGHTS: dict[str, tuple[int, str]] = {
    "cash_conversion": (3, "Is reported profit backed by real operating cash?"),
    "receivables_divergence": (3, "Are booked sales turning into collected cash or unpaid bills?"),
    "operating_margin_verify": (3, "Is the core business earning more or less per rupee/dollar?"),
    "revenue_growth": (2, "Is the top line growing, flat, or shrinking YoY?"),
    "gross_margin_verify": (2, "Is product-level pricing power holding up?"),
    "inventory_divergence": (2, "Is unsold stock piling up faster than sales?"),
    "deferred_rev_divergence": (2, "Are upfront future bookings keeping pace with revenue?"),
    "free_cash_flow": (2, "Is the business self-funding after CapEx, or burning cash with limited runway?"),
    "debt_to_cash_ratio": (2, "How well does cash on hand cushion total debt?"),
    "debt_surge": (1, "Narrower warning: is total borrowing jumping rapidly?"),
    "sbc_dilution": (1, "Narrower warning: is heavy share-based pay masking true costs?"),
}

# Check thresholds (each with a one-line design rationale)
THRESHOLDS = {
    # Revenue YoY growth (new check per spec)
    "revenue_growth_green_gt": 5.0,       # >5% YoY growth indicates solid expansion above flat/inflation
    "revenue_growth_amber_gte": 0.0,      # 0% to 5% indicates slow/flat growth; <0% is contraction (red)

    # Inventory vs Revenue spread (pp) — kept from existing verifier.py
    "inventory_spread_amber_gte": 10.0,   # +10 pp faster inventory growth flags potential buildup
    "inventory_spread_red_gte": 18.0,     # +18 pp spread flags elevated markdown/write-down risk

    # Receivables vs Revenue spread (pp) — kept from existing verifier.py
    "receivables_spread_amber_gte": 10.0, # +10 pp faster receivables suggests slower collections
    "receivables_spread_red_gte": 20.0,   # +20 pp spread flags aggressive pull-forward/credit risk

    # Cash conversion: OCF / Net Income (same period!) — dead zone 0.75-0.95 closed cleanly
    "cash_conversion_red_lt": 0.55,       # <0.55x means less than ~half of profit turned into cash
    "cash_conversion_amber_lt": 0.75,     # 0.55x to 0.75x warns of working-capital/accrual drag; >=0.75x green

    # Gross margin shift (pp) — kept from existing verifier.py
    "gross_margin_red_lte": -2.5,         # >=2.5 pp drop signals serious cost or pricing pressure
    "gross_margin_amber_lte": -1.0,       # 1.0 to 2.5 pp drop warrants close margin tracking

    # Operating margin shift ex-exceptional (pp) — kept from existing verifier.py
    "operating_margin_red_lte": -3.0,     # >=3.0 pp drop flags material core-profit erosion
    "operating_margin_amber_lte": -1.0,   # 1.0 to 3.0 pp drop is amber (matches TCS -1.19 pp = amber)

    # Free Cash Flow + runway merged check (quarterly burn)
    "fcf_runway_red_lt_q": 4.0,           # <4 quarters of cash runway raises near-term financing risk
    "fcf_runway_amber_lt_q": 8.0,         # 4-8 quarters warrants capital-discipline monitoring; >=8Q green

    # FCF reconciliation materiality — moved to Honesty Score (design choice from our 5% audit fix)
    "fcf_reconciliation_pct": 0.05,       # >5% gap between computed (OCF-CapEx) and reported FCF flags spin
    "fcf_reconciliation_min_abs": 1.0,    # Ignore tiny rounding noise below 1 unit (USD M / INR Cr)

    # Debt-to-cash ratio — kept from existing verifier.py
    "debt_to_cash_red_gte": 2.0,          # Debt >=2x cash limits flexibility in downturns
    "debt_to_cash_amber_gte": 1.0,        # Debt >=1x cash moves balance sheet from net cash to net debt

    # Debt surge YoY (%) — kept trigger cutoff; explicit green below 15%
    "debt_surge_amber_gte": 15.0,         # >=15% debt jump signals rising leverage
    "debt_surge_red_gte": 30.0,           # >=30% debt jump flags aggressive borrowing

    # SBC as % of revenue — kept trigger cutoff; explicit green below 10%
    "sbc_amber_gte": 10.0,                # >=10% of revenue paid in stock creates material GAAP/non-GAAP gap
    "sbc_red_gte": 20.0,                  # >=20% of revenue flags heavy shareholder dilution risk

    # Deferred revenue vs revenue growth spread (pp) — kept from existing verifier.py
    "deferred_rev_red_lte": -12.0,        # Bookings lagging revenue by >=12 pp warns of cooling demand
    "deferred_rev_amber_lt": -3.0,        # -3 to -12 pp lag is an early slowdown watchpoint
}

# Honesty Score: contradiction penalty values per claim/check result
CONTRADICTION_VALUES: dict[str, float] = {
    "red": 1.0,    # Positive claim contradicted by red check
    "amber": 0.5,  # Positive claim partly undermined by amber check
    "green": 0.0,  # Positive claim supported by green check
}

# Mapping from ExecutiveClaim.topic -> list of check IDs that can test a positive claim on that topic
CLAIM_TOPIC_TO_CHECKS: dict[str, list[str]] = {
    "demand": ["revenue_growth", "inventory_divergence", "deferred_rev_divergence"],
    "margins": ["operating_margin_verify", "gross_margin_verify"],
    "cash_flow": ["cash_conversion", "free_cash_flow"],
    "inventory": ["inventory_divergence"],
    "debt": ["debt_to_cash_ratio", "debt_surge"],
    "ai_growth": ["revenue_growth", "deferred_rev_divergence"],
    # Topics without direct backward-looking numeric checks in this filing are untestable (not scored)
    "guidance": [],
    "risk": [],
    "other": [],
}

# Sector applicability matrix: which checks are NOT applicable by sector
# Banks & NBFCs are explicitly unsupported (deposit/loan accounting differs fundamentally)
UNSUPPORTED_SECTORS = {"banks_nbfc"}

SECTOR_NOT_APPLICABLE: dict[str, set[str]] = {
    "it_services": {"inventory_divergence", "gross_margin_verify"},
    "saas": {"inventory_divergence"},
    "retail": set(),
    "manufacturing_ev": set(),
    "consumer": set(),
    "general": set(),
    "banks_nbfc": set(HEALTH_WEIGHTS.keys()),
}

# Numeric verification tolerance when checking an extracted number appears inside its verbatim source_row
SOURCE_ROW_MATCH_REL_TOL = 0.01  # Allow 1% rounding difference (e.g., 1,45,463 vs 145463 or unit rounding)
SOURCE_ROW_MATCH_ABS_TOL = 0.05  # Allow tiny display rounding (e.g., 23.6 vs 23.64)

# Trend rules (do NOT affect Health or Honesty scores)
TREND_MIN_QUARTERS = 3
TREND_TARGET_MAX_QUARTERS = 8
TREND_METRICS = [
    "revenue",
    "operating_margin_ex_exceptional",
    "cash_conversion",
    "accounts_receivable",
    "deferred_revenue",
]
