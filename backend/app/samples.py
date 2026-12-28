from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from .config import SAMPLES_DIR


@dataclass
class SampleMeta:
    sample_id: str
    title: str
    ticker: str
    market: str  # "US" or "IN"
    period: str
    currency: str
    badge: str
    description: str
    filename: str
    is_pdf: bool = False
    prior_filename: Optional[str] = None


BUILTIN_SAMPLES: list[SampleMeta] = [
    SampleMeta(
        sample_id="us_anthropic_s1_q3_2026",
        title="Anthropic, PBC (S-1)",
        ticker="ANTH",
        market="US",
        period="Q3 / 9M 2026",
        currency="USD",
        badge="Anti-Bias · Dual-Lens S-1",
        description="Flagship benchmark: $33.2B 9M revenue ($65B+ run-rate), compute margin jump (48%→58.2%), -$567M op loss, $901B commitments, vs. $72.4B non-cash convertible note loss.",
        filename="us_anthropic_s1_q3_2026.txt",
    ),
    SampleMeta(
        sample_id="us_apex_retail_q2",
        title="Apex Outdoor Retail",
        ticker="APEX",
        market="US",
        period="Q2 FY2026",
        currency="USD",
        badge="Dual-Qtr · Spin Alert",
        description="Paired Q1+Q2 filing: CEO celebrates 'record demand', while inventory jumps +31% and cash conversion collapses.",
        filename="us_apex_retail_q2.txt",
        prior_filename="us_apex_retail_q1_prior.txt",
    ),
    SampleMeta(
        sample_id="in_vayu_motors_q3",
        title="Vayu Electric Mobility",
        ticker="VAYUMOT.NS",
        market="IN",
        period="Q3 FY26",
        currency="INR",
        badge="India EV · CapEx & Margin",
        description="Indian EV maker reports strong revenue growth in ₹ Cr, alongside heavy capex burn and hedging language.",
        filename="in_vayu_motors_q3.txt",
    ),
    SampleMeta(
        sample_id="us_nova_cloud_q4",
        title="NovaCloud Systems",
        ticker="NVCL",
        market="US",
        period="Q4 FY2026",
        currency="USD",
        badge="Clean vs SBC Check",
        description="High-quality SaaS cash flow backed by real bookings, with one amber watchpoint on stock-based pay.",
        filename="us_nova_cloud_q4.txt",
    ),
]


def list_samples() -> list[dict]:
    items: list[dict] = []
    known_files = {s.filename for s in BUILTIN_SAMPLES}
    for s in BUILTIN_SAMPLES:
        path = SAMPLES_DIR / s.filename
        if path.exists():
            items.append(
                {
                    "sample_id": s.sample_id,
                    "title": s.title,
                    "ticker": s.ticker,
                    "market": s.market,
                    "period": s.period,
                    "currency": s.currency,
                    "badge": s.badge,
                    "description": s.description,
                    "is_pdf": s.is_pdf,
                    "kind": "demo_benchmark",
                }
            )
    # Auto-discover any real PDFs dropped into backend/data/samples/
    if SAMPLES_DIR.exists():
        for pdf in sorted(SAMPLES_DIR.glob("*.pdf")):
            if pdf.name in known_files:
                continue
            sid = f"pdf_{pdf.stem.lower().replace(' ', '_')}"
            items.append(
                {
                    "sample_id": sid,
                    "title": pdf.stem.replace("_", " ").replace("-", " ").title(),
                    "ticker": "PDF",
                    "market": "US",
                    "period": "Uploaded File",
                    "currency": "USD",
                    "badge": "Real PDF Filing",
                    "description": f"Local filing auto-detected from data/samples/{pdf.name}.",
                    "is_pdf": True,
                    "kind": "local_pdf",
                }
            )
    return items


def load_sample_content(sample_id: str) -> tuple[SampleMeta, Optional[str], Optional[bytes]]:
    for s in BUILTIN_SAMPLES:
        if s.sample_id == sample_id:
            path = SAMPLES_DIR / s.filename
            if not path.exists():
                raise FileNotFoundError(f"Sample file missing: {path}")
            content = path.read_text(encoding="utf-8")
            if s.prior_filename:
                prior_path = SAMPLES_DIR / s.prior_filename
                if prior_path.exists():
                    content += "\n\n=== PRIOR QUARTER FILING (AUTO-ATTACHED FOR PROMISE AUDIT) ===\n" + prior_path.read_text(encoding="utf-8")
            return s, content, None

    if sample_id.startswith("pdf_") and SAMPLES_DIR.exists():
        for pdf in SAMPLES_DIR.glob("*.pdf"):
            sid = f"pdf_{pdf.stem.lower().replace(' ', '_')}"
            if sid == sample_id:
                meta = SampleMeta(
                    sample_id=sid,
                    title=pdf.stem,
                    ticker="",
                    market="US",
                    period="Custom PDF",
                    currency="USD",
                    badge="Real PDF Filing",
                    description=pdf.name,
                    filename=pdf.name,
                    is_pdf=True,
                )
                return meta, None, pdf.read_bytes()

    raise KeyError(f"Sample '{sample_id}' not found.")
