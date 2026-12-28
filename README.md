# KaiPo — US & India Earnings Forensics Engine

> **Why "KaiPo"?**  
> The name **KaiPo** is inspired by *Kung Fu Panda 3* — **Kai** is the **Bull**, and **Po** is the **Bear**. Every filing in KaiPo is put through a grounded Bull vs. Bear cross-examination backed by deterministic Python math.

**Catch when a company's *talk* doesn't match its *math*.**  
Built for the **MLH x Google Gemini API** Hackathon (*Best Use of the Google Gemini API*).

KaiPo reads quarterly earnings reports (**US SEC 10-Q/10-K** and **Indian NSE/BSE Ind-AS** filings — PDFs, text reports, or earnings call audio), extracts executive claims and raw financial figures into strict JSON, **verifies every calculation deterministically in Python**, audits prior-quarter promises, synthesizes a **multi-speaker Bull vs. Bear voice debate** with live **Stop & Ask** interruption, and provides a deterministic **Portfolio Allocator** simulation page.

---

## 1. Anti-Bias & Hallucination Control Architecture

KaiPo runs an institutional anti-bias layer grounded in *FinRobot*, *TradingAgents*, *SEC-RAG*, and *FinBen* patterns:

1. **Anti-Sycophancy & Spin Neutralization (`ANTI_BIAS_SYSTEM_INSTRUCTION`):** Executive commentary is extracted verbatim and separated from raw financial rows; optimistic claims are never treated as fact.
2. **Zero-Mental-Math Separation:** Gemini is forbidden from calculating growth rates, margins, deltas, or ratios. All math is recomputed deterministically in `backend/app/verifier.py`.
3. **Dual-Lens Reconciliation & Falsifiers:** Distinguishes non-cash GAAP/Ind-AS charges (convertible note/SAFE revaluations, SBC/ESOPs) from Operating/Free Cash Flow burn. Receipt Cards include mandatory `falsifier` ("What Could Prove This Wrong"), `accounting_nuance`, and `limitation_note` fields.
4. **Adversarial Symmetry:** Bull and Bear cases use symmetric schemas citing verified `verifier.py` metric/check IDs, filing spans, or grounding URLs.
5. **Span-Level Grounding:** Claims, flags, and `PromiseTracker` statuses include exact `verbatim_quote` substrings, `section_anchor`, `confidence`, and `limitation_note`.
6. **Market & Currency Normalization:** Strictly separates `INR Cr` / `INR Lakh` (Ind-AS, Indian digit grouping, consolidated vs. standalone) from `USD M` / `USD B` (US SEC GAAP) and prevents QoQ vs. YoY conflation.
7. **Acoustic & Cultural Neutrality:** Multimodal audio analysis (`VoiceForensics`) uses an **accent-neutral intra-speaker baseline** comparing unscripted Q&A shifts strictly against that same speaker's scripted opening remarks.

---

## 2. Pipeline & Gemini API Stack

```mermaid
flowchart LR
    U["Filing PDF / TXT / Audio / SEC 10-Q"] --> S1["1. Structured Extraction (google-genai)"]
    S1 --> S2["2. Python Verifier + Rulebook (11 Checks)"]
    S2 --> S3["3. Explanation Synthesis & Debate"]
    S3 --> S4["4. Context Cache (4096+ tok, 8s cap)"]
    S4 --> S5["5. Trends & Validated Analyst View"]
    S5 --> UI["KaiPo Dashboard + Allocator + Pipeline Trace"]
```

| Feature | Implementation |
| :--- | :--- |
| **Model Routing & Key Rotation** | Env-configurable Gemini 3 routing (`config.py`) with SHA-256 extraction caching, per-model timeout cooldowns, and thread-safe round-robin multi-key rotation (`GEMINI_API_KEYS`) with automatic `429` quota failover. |
| **Deterministic Scoring Engine** | Versioned `rulebook.py` + `scoring.py` + `verifier.py` emit **Health Score** (11 weighted checks) and **Honesty Score** (bullish claim contradiction checks + FCF reconciliation). Gemini never picks or modifies scores. |
| **SEC EDGAR Live Loader** | `live_data.py` prioritizes `10-Q`/`10-K` filings (`Full Financials`) ahead of `8-K` notices, strips inline-XBRL `<ix:header>` metadata, retries transient disconnects, and supplements event-only `8-K` or truncated filings with duration-matched YoY XBRL facts. |
| **Multi-Speaker Voice Debate** | `gemini_pipeline.py` & `voice_debate.py` share a `v1beta` multi-speaker TTS helper (`gemini-3.8-flash-lite-tts` / `gemini-3.8-flash-tts`, `SpeechMetadata` parts, `Bull: Puck` / `Bear: Kore`) producing clean 44-byte RIFF WAV audio played via Blob URLs with automatic browser SpeechSynthesis fallback. |
| **Stop & Ask Mid-Debate** | Users can interrupt native `<audio>` or browser speech at any turn, inject the active turn's context into `POST /api/ask`, review verified answers inline, and resume/replay without losing Q&A history. |
| **Deterministic Portfolio Allocator** | Separate page calling `POST /api/allocate`: scores up to 5 companies sequentially (`Quality = 0.60 * Health + 0.40 * Honesty`), excludes red flags/low scores/unsupported sectors, applies iterative diversification caps (**40%** for 3+ names, **70%** for 2, **100%** for 1), and reconciles rounding to the exact budget. |

*(Note: Google Search Grounding is context-only and never feeds into scoring. On free-tier Gemini keys without billing enabled, the `google_search` tool returns `429 RESOURCE_EXHAUSTED`; KaiPo surfaces the exact diagnostic message cleanly and continues with filing facts.)*

---

## 3. Built-In Benchmark Filings

| Sample ID | Company | Market / Period | Focus |
| :--- | :--- | :--- | :--- |
| `us_anthropic_s1_q3_2026` | **Anthropic, PBC (S-1)** | `US · USD` · Q3 / 9M 2026 | Revenue scale ($33.2B 9M, $65B+ run-rate), QoQ compute margin shift (48.0% -> 58.2%), -$567M operating loss, $901B commitments, and -$72.4B non-cash convertible note revaluation (dual-lens anti-sensationalism test). |
| `us_apex_retail_q2` | **Apex Outdoor Retail** | `US · USD` · Q2 FY2026 | Paired Q1 + Q2 filings: optimistic CEO commentary vs. +31% inventory buildup, weak cash conversion, and promise audit. |
| `in_vayu_motors_q3` | **Vayu Electric Mobility** | `IN · INR` · Q3 FY26 | Indian EV filing in INR Cr: strong revenue growth alongside heavy CapEx burn and hedging language. |
| `us_nova_cloud_q4` | **NovaCloud Systems** | `US · USD` · Q4 FY2026 | Clean SaaS cash conversion backed by bookings with one SBC watchpoint. |

Any `.pdf` dropped into `backend/data/samples/` is also auto-discovered by `GET /api/samples`.

---

## 4. Project Structure

```text
KaiPo/
├── .env.example                     # Safe template (placeholders only)
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── test_track_a.py              # Routes, verifier, hedging, SSRF guard, snapshots
│   ├── test_scoring.py              # Indian grouping, TCS Sep 2026, trends, Analyst View validator
│   ├── test_allocator.py            # Budget sum, guardrails, 40%/70%/100% caps, zero-eligible
│   ├── data/
│   │   ├── samples/                 # Built-in filings + custom local PDFs
│   │   ├── snapshots/               # Verified offline fallback JSON snapshots
│   │   └── extraction_cache/        # SHA-256 deterministic extraction cache
│   └── app/
│       ├── config.py                # Validated model routing + thread-safe API key pool
│       ├── schemas.py               # Pydantic schemas (anti-bias, audio, debate, allocator)
│       ├── rulebook.py              # Versioned thresholds, weights, sector matrix
│       ├── verifier.py              # Zero-LLM-math parsing, grounding, 11 checks
│       ├── scoring.py               # Health Score, Honesty Score, Bull/Bear bar
│       ├── allocator.py             # Deterministic Portfolio Allocator engine
│       ├── hedging.py               # Speaker hedging & evasion scorecard
│       ├── trends.py                # Duration-matched trends & Analyst View validator
│       ├── gemini_pipeline.py       # Anti-bias pipeline, v1beta TTS, key failover, caching
│       ├── voice_debate.py          # Legacy /api/debate/audio using shared TTS helper
│       ├── live_data.py             # SEC EDGAR lookup, <ix:header>-clean HTML & XBRL loader
│       ├── samples.py               # Built-in sample loader + PDF discovery
│       ├── snapshots.py             # Offline fallback snapshot persistence
│       ├── extraction_cache.py      # SHA-256 extraction cache
│       ├── playbook.md              # Wording guide (never modifies scores)
│       └── main.py                  # FastAPI endpoints
└── frontend/
    ├── index.html
    ├── public/favicon.svg           # Custom geometric KaiPo mark
    ├── package.json
    ├── vite.config.js               # Proxies /api -> http://127.0.0.1:8000
    └── src/
        ├── api.js
        ├── index.css                # Neo-brutalist + glassmorphic token system
        ├── App.jsx
        ├── utils/exportMemo.js      # Markdown memo export
        └── components/
            ├── Header.jsx
            ├── InputStage.jsx
            ├── PortfolioAllocator.jsx
            ├── MetricsGrid.jsx
            ├── FlagCards.jsx
            ├── ChartsPanel.jsx
            ├── DebateArena.jsx      # Blob WAV sync, Stop & Ask, Audio Forensics timeline
            ├── HedgingScorecard.jsx
            ├── PromiseTracker.jsx
            ├── GroundingPanel.jsx
            ├── AskFiling.jsx
            ├── PipelineDrawer.jsx
            ├── HistoryCompare.jsx
            ├── GuardrailsBar.jsx
            └── ui/KaiPoLogo.jsx
```

---

## 5. Frontend Design System

- **Neo-brutalist typography + frosted glassmorphic components** in `frontend/src/index.css` (single unified CSS system, zero emojis).
- **Palette:** Warm off-white canvas (`#F4F2EF`), stark white glass panels, near-black ink (`#0A0A0A`), **signal orange (`#EA580C`)** as the primary brand accent, with **green (`#059669` / `#047857`)** and **red (`#DC2626`)** reserved strictly for gains, losses, charts, and numeric amounts.
- **Typography:** Heavy tightly tracked grotesk headings, wide-tracked uppercase monospace labels, tabular numerals for all financial figures, and clean black-and-white `@media print` memo layout.
- Responsive across desktop (`1440px`), tablet (`1024px`), and mobile (`390px`), respecting `prefers-reduced-motion` and keyboard focus visibility.

---

## 6. Local Setup

### Prerequisites
- **Python 3.10+**
- **Node.js 18+**
- One or more **Google Gemini API keys** from [Google AI Studio](https://aistudio.google.com/apikey)

### 1. Configure `.env`
```powershell
Copy-Item .env.example .env
```
Set your key(s) in `.env` (**never commit `.env`** — it is ignored in `.gitignore`):
```env
GEMINI_API_KEY=your_gemini_api_key_here
# Optional: comma-separated keys for round-robin rotation & 429 failover
GEMINI_API_KEYS=your_key_1,your_key_2,your_key_3

GEMINI_EXTRACTION_MODEL=gemini-3.5-flash-lite
GEMINI_FLASH_MODEL=gemini-3.5-flash
GEMINI_PRO_MODEL=gemini-3.5-flash
GEMINI_SEARCH_MODEL=gemini-3.5-flash
GEMINI_FALLBACK_MODELS=gemini-3.5-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite

GEMINI_TTS_MODEL=gemini-3.8-flash-lite-tts
GEMINI_TTS_FALLBACK_MODEL=gemini-3.8-flash-tts
GEMINI_TTS_API_VERSION=v1beta

SEC_USER_AGENT=KaiPoHackathon/1.0 (your-real-email@example.com)
```

### 2. Start Backend (Terminal 1)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Start Frontend (Terminal 2)
```powershell
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`**.

---

## 7. Verification Commands

```powershell
# Backend offline suites
backend\.venv\Scripts\python.exe backend\test_track_a.py
backend\.venv\Scripts\python.exe backend\test_scoring.py
backend\.venv\Scripts\python.exe backend\test_allocator.py

# Frontend production build
npm --prefix frontend run build
```

---

## 8. API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Status, active model names, API key configuration, and rotated key count. |
| `GET` | `/api/samples` | Lists built-in benchmark filings and auto-discovered local PDFs. |
| `GET` | `/api/ticker/{ticker}` | Live SEC EDGAR lookup (`10-Q`/`10-K` prioritized ahead of `8-K`) or India routing note. |
| `POST` | `/api/analyze/sample/{sample_id}` | Runs the full pipeline on a built-in sample (with optional offline snapshot fallback). |
| `POST` | `/api/analyze/upload` | Multipart upload: `filing` (PDF/TXT), optional `prior_filing`, optional `audio`. |
| `POST` | `/api/analyze/sec-url` | SSRF-safe `sec.gov` fetch with inline-XBRL cleanup and XBRL supplement for `8-K`/truncated filings. |
| `GET` | `/api/analyses/{analysis_id}` | Fetches a completed analysis from session store. |
| `POST` | `/api/ask` | Q&A with cache, Python Code Execution, optional web search, and optional mid-debate turn context. |
| `POST` | `/api/debate/audio/{analysis_id}` | 6-turn Bull vs. Bear cross-examination script + clean 44-byte WAV multi-speaker TTS (`Puck`/`Kore`). |
| `POST` | `/api/debate/audio` | Legacy voice debate endpoint backed by the same shared `v1beta` TTS helper. |
| `POST` | `/api/allocate` | Deterministic Portfolio Allocator simulation for 1–5 companies (zero LLM weights). |
| `POST` | `/api/benchmark/cache` | Compares uncached vs. cached latency and token usage. |
| `GET` | `/api/snapshots` | Lists saved offline fallback snapshots. |
| `POST` | `/api/snapshots/save/{analysis_id}` | Saves a verified analysis as an offline fallback snapshot. |

---

## Disclaimer

**KaiPo** is an AI-assisted forensic research and simulation tool built for hackathon demonstration and education. It does **not** constitute financial, investment, legal, or trading advice.
