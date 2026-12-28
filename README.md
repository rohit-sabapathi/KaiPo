# KaiPo — US & India Earnings & Filing Forensics Engine

> **Catch when a company's *talk* doesn't match its *math*.**  
> Built for the **MLH × Google Gemini API** Challenge (*Best Use of the Google Gemini API*).

KaiPo reads quarterly earnings reports (**US SEC 10-Q/10-K** and **Indian NSE/BSE** filings — PDFs, text reports, or earnings call audio), extracts executive claims & financial numbers into strict JSON, **verifies every single calculation in Python**, cross-checks live news & peer context using **Google Search Grounding**, runs a grounded **Bull vs. Bear debate**, tracks prior-quarter promises, and exposes every API call live inside the **Gemini Pipeline Inspector**.

---

## 1. Architecture & Gemini API Tool Stack

```mermaid
flowchart LR
    U["User Input (PDF / Text / Audio / Prior Quarter)"] --> S1["1. Gemini Flash: Multimodal + Structured JSON"]
    S1 --> S2["2. Python Verifier: Deterministic Math Audit"]
    S2 --> S3["3. Google Search Grounding: Live News & Peers"]
    S3 --> S4["4. Gemini Pro (Flash fallback): Bull/Bear Debate + Receipt Cards"]
    S4 --> S5["5. Context Caching: Fast Q&A + Code Execution"]
    S5 --> UI["KaiPo Dashboard + Live Gemini Pipeline Inspector"]
```

| Gemini API Tool / Feature | What It Does in KaiPo | Rubric Category Boosted |
| :--- | :--- | :--- |
| **Model Routing (`gemini-2.5-flash` → `gemini-2.5-pro`)** | Flash handles fast structured extraction; Pro runs deep forensic synthesis & Bull/Bear debate (automatic Flash fallback on errors/rate limits). | Technical Implementation (25) |
| **Structured Outputs (`response_schema`)** | All extractions, red flags, debate points, and promise audits conform to strict Pydantic JSON schemas. | Functionality & Reliability (20) |
| **Deterministic Python Verifier + Gemini Code Execution** | Eliminates LLM mental-math hallucinations — every % delta, margin shift, divergence, and cash ratio is verified with exact formulas. | Gemini Integration & Limitations (25) |
| **Google Search Grounding** | Cross-checks peer performance, analyst commentary, and recent news with clickable URLs for US & Indian tickers. | Gemini Integration & Limitations (25) |
| **Native Multimodal (PDF + Audio)** | Accepts PDF filings and MP3/WAV/M4A earnings call audio directly without external OCR or Whisper glue. | Technical Implementation (25) |
| **Context Caching** | Caches filings for rapid follow-up Q&A (`Ask the Filing`) with live `CACHE HIT` vs `DIRECT` latency tracking. | Learning & Experimentation (10) |

---

## 2. Project Structure

```text
KaiPo/
├── .env.example                 # Copy to .env and add GEMINI_API_KEY
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── test_track_a.py          # Offline & --live Track A verification script
│   ├── data/
│   │   ├── samples/             # Drop real US/Indian PDFs here for auto-discovery
│   │   │   ├── us_apex_retail_q2.txt
│   │   │   ├── in_vayu_motors_q3.txt
│   │   │   └── us_nova_cloud_q4.txt
│   │   └── snapshots/           # Saved verified JSON snapshots for offline fallback
│   └── app/
│       ├── config.py            # Env vars, model names, paths
│       ├── schemas.py           # Pydantic models (API + Gemini response_schema)
│       ├── verifier.py          # Deterministic Python forensic math checks (11 checks)
│       ├── gemini_pipeline.py   # Multi-tool Gemini orchestrator + Files API + caching
│       ├── live_data.py         # SEC EDGAR lookup + SSRF-safe direct filing fetch
│       ├── samples.py           # Built-in demo loader + local PDF auto-discovery
│       ├── snapshots.py         # Offline demo fallback snapshot save/load
│       └── main.py              # FastAPI routes
└── frontend/
    ├── package.json
    ├── vite.config.js           # Proxies /api → http://127.0.0.1:8000
    ├── index.html
    └── src/
        ├── api.js               # Frontend API client
        ├── index.css            # Dark fintech UI design system
        ├── App.jsx              # Main app state, tabs, score ring, loading stepper
        └── components/
            ├── Header.jsx       # Branding, Simple/Analyst toggle, Gemini Trace button
            ├── InputStage.jsx   # Demo cards, PDF/Audio upload, Live ticker lookup
            ├── MetricsGrid.jsx  # Python forensic checks + KPI cards w/ formula toggles
            ├── FlagCards.jsx    # Claim vs. Reality Receipt Cards
            ├── DebateArena.jsx  # Bull vs. Bear grounded debate + arbiter bar
            ├── PromiseTracker.jsx
            ├── GroundingPanel.jsx
            ├── AskFiling.jsx    # Cached Q&A + Code Execution output viewer
            ├── PipelineDrawer.jsx
            └── GuardrailsBar.jsx
```

---

## 3. Feature Status — What's Built vs. To Be Implemented

### Already Built (Core MVP Complete)
- [x] **FastAPI backend** with health check, sample runner, multipart upload (current PDF + prior PDF + audio), live ticker lookup, and Q&A endpoints.
- [x] **Multi-tool Gemini pipeline** (`gemini-2.5-flash` → Python verifier → Google Search Grounding → `gemini-2.5-pro` w/ Flash fallback → Context Caching).
- [x] **Deterministic Python forensic checks** (`inventory_divergence`, `receivables_divergence`, `cash_conversion`, `gross_margin_verify`, `fcf_reconciliation`, `fcf_negative`, `debt_surge`, `sbc_dilution`).
- [x] **3 built-in benchmark filings** (2 US + 1 India, clearly tagged as Demo Benchmarks) + auto-discovery of any `.pdf` dropped into `backend/data/samples/`.
- [x] **React + Vite dashboard** with `Simple (ELI15)` vs. `Analyst Mode` global toggle.
- [x] **Claim vs. Reality Receipt Cards** with quote, verified math, formula, confidence, and limitation note.
- [x] **Grounded Bull vs. Bear Debate** with arbiter strength bar & falsifiers.
- [x] **Promise Tracker** (`KEPT`, `MISSED`, `QUIETLY DROPPED`, `PARTIAL`, `UNVERIFIABLE`).
- [x] **Ask the Filing** with Context Cache toggle, Gemini Code Execution code/output viewer, and per-query latency readout.
- [x] **Collapsible Gemini Pipeline Inspector** drawer showing every step, model, tool, status, token count, and latency.
- [x] **Live US SEC EDGAR lookup** + Indian NSE/BSE ticker routing.

---

### Features To Be Implemented (Teammate Roadmap)

Pick tasks from different tracks so everyone can work **simultaneously without merge conflicts**.

#### Track A — Backend & Gemini Pipeline (`backend/app/gemini_pipeline.py`, `verifier.py`, `live_data.py`, `snapshots.py`)
- [ ] **Real End-to-End Live Test & Prompt Tuning** *(prompt tuned for consistent units & YoY/QoQ labeling; run `python test_track_a.py --live` once `.env` has `GEMINI_API_KEY`)*
  - Test all 3 demo filings + 1 real US PDF + 1 real Indian PDF using a real `GEMINI_API_KEY`.
  - Verify `response_schema` JSON stability and tune prompts if any edge-case filing returns missing units (`USD M` vs `INR Cr` vs `USD B`).
- [x] **Large File Support via Gemini Files API**
  - Automatically switches PDFs/audio >10 MB to `client.files.upload(...)` + polls until `ACTIVE` + cleans up remote uploads in `finally`.
- [x] **Auto-Fetch SEC EDGAR Filing Text Directly**
  - Added SSRF-safe `fetch_sec_filing_text()` in `live_data.py` + `POST /api/analyze/sec-url` endpoint to fetch, strip HTML, and analyze official SEC filings inside KaiPo.
- [x] **Expanded Forensic Checks (`verifier.py`)**
  - Added: **Operating Margin Shift** (`operating_margin_verify`), **Debt-to-Cash Ratio** (`debt_to_cash_ratio`), **Cash Runway (quarters)** (`cash_runway`), and **Deferred Revenue vs. Revenue Growth** (`deferred_rev_divergence`) — **11 total deterministic checks**.
- [x] **Context Cache Benchmark Endpoint (`POST /api/benchmark/cache`)**
  - Runs the exact same Q&A prompt *once uncached* and *once cached*, returning `uncached_ms`, `cached_ms`, `speedup_pct`, and `tokens_saved` for the **Learning & Experimentation (10 pts)** slide.
- [x] **Offline Demo Fallback Snapshot Mode**
  - Added `backend/app/snapshots.py`, `GET /api/snapshots`, `POST /api/snapshots/save/{analysis_id}`, and automatic transparent fallback (`is_fallback_snapshot=True`) on `/api/analyze/sample/{sample_id}`. *(Populated automatically when running `python test_track_a.py --live`.)*

#### Track B — Real Datasets & Multimodal Audio (`backend/data/samples/`, new voice module)
- [ ] **Collect 2–3 Real Public Filings**
  - 1 real **US filing** (e.g., Apple, Nvidia, or Tesla quarterly 10-Q / earnings release PDF) → drop into `backend/data/samples/`.
  - 1 real **Indian filing** (e.g., TCS, Infosys, Reliance, or Eternal/Zomato BSE/NSE quarterly results PDF) → drop into `backend/data/samples/`.
  - 1 **Prior Quarter PDF pair** (e.g., Q1 + Q2 of the same company) to showcase the live **Promise Tracker** upload flow.
  - 1 short **earnings call audio clip** (2–4 min MP3/WAV) to demo native Gemini audio tone & hedging detection.
- [ ] **Bull vs. Bear Voice Debate Mode *(Bonus WOW Feature!)***
  - Add an optional `POST /api/debate/audio` endpoint that scripts a punchy 45-second back-and-forth exchange between a **Bull Analyst** and **Bear Analyst** using the verified KaiPo findings, then plays it in the UI with synchronized highlighted points (inspired by multi-agent trading-floor demos).
- [ ] **Hedging / Evasion Scorecard**
  - Quantify hedging density per speaker (CEO vs. CFO) and highlight **Q&A non-answers** visually.

#### Track C — Frontend UX, Visualizations & Export (`frontend/src/components/`)
- [ ] **Interactive Financial Charts (`recharts`)**
  - Add a new `ChartsPanel.jsx` component comparing **Prior vs. Current** Revenue, Profit, Cash Flow, Inventory, and Debt side-by-side so non-stock judges immediately *see* the gap!
  - Highlight divergence visually (e.g., red bar pair when Inventory grows faster than Revenue).
- [ ] **Click-to-Highlight Source Evidence / PDF Preview**
  - Allow users who upload a PDF to preview the page or jump directly to the cited section when clicking a Receipt Card.
- [ ] **Export Forensic Memo (Markdown / Print-to-PDF)**
  - Add a **"Download KaiPo Memo"** button in the dashboard header exporting the verdict, verified metrics, red flags, Bull/Bear debate, sources, and disclaimer as a clean report.
- [ ] **Cache Benchmark Widget inside `AskFiling.jsx`**
  - Show a live side-by-side bar (`Uncached vs. Cached Latency`) once a user runs both modes (or via the new Track A benchmark endpoint).
- [ ] **Saved Analysis History / Compare Two Companies**
  - Keep analyzed runs in `localStorage` so judges can quickly toggle between **US vs. Indian** companies or compare two companies side-by-side.
- [ ] **UI Polish & Responsive Check**
  - Test desktop + laptop projector resolution (1280×720 / 1366×768) and mobile layout, refine spacing/contrast, and add subtle card reveal animations.

#### Track D — Testing, Benchmarks & Hackathon Pitch (`docs/`)
- [ ] **Document Evaluation Metrics (`docs/EXPERIMENTS.md`)**
  - Record before/after results to max out the **Learning & Experimentation (10 pts)** rubric criterion:
    - Model routing latency & quality (`Flash` vs. `Pro` extraction & synthesis).
    - LLM mental-math mistake vs. Python-verified math fix (real example screenshot!).
    - Context caching latency & token savings.
    - Failure modes hit and how we mitigated them (JSON schema, fallback routing, disclaimer).
- [ ] **3-Minute Demo Script & Slide Deck**
  - Slide 1: Problem in 1 sentence (*"Companies spin headlines; retail investors miss the math."*).
  - Slide 2: Live demo (`Apex` red flags → **Simple vs. Analyst toggle** → `Vayu India` → **Ask the Filing + Code Execution** → **Gemini Pipeline Inspector**).
  - Slide 3: Architecture diagram (multi-tool Gemini stack).
  - Slide 4: **What We Learned, Experiments & Limitations** (easy 10/10 marks!).
- [ ] **Deployment *(Optional)***
  - Deploy backend to Render/Railway/Cloud Run and frontend to Vercel (set `VITE_API_BASE` to backend URL).

---

## 4. Parallel Team Workflow (Avoid Merge Conflicts!)

To work simultaneously on Git, assign **separate files/branches** per teammate:

| Role | Branch Name | Primary Files Owned |
| :--- | :--- | :--- |
| **Backend / Gemini Lead** | `feat/gemini-pipeline` | `backend/app/gemini_pipeline.py`, `verifier.py`, `live_data.py`, `schemas.py` |
| **Data & Multimodal Lead** | `feat/datasets-voice` | `backend/data/samples/*`, `backend/app/samples.py`, new audio/debate route |
| **Frontend / Charts Lead** | `feat/ui-charts-export` | `frontend/src/components/*`, `frontend/src/index.css` |
| **Pitch / Docs / QA Lead** | `feat/docs-pitch-qa` | `docs/*`, end-to-end testing, demo script, screenshots |

```powershell
# Quick branch workflow for each teammate
git checkout -b feat/your-track-name
# ... make changes only inside your track's files ...
git add .
git commit -m "feat: describe what you built"
git push -u origin feat/your-track-name
```

---

## 5. Local Setup (Everyone Needs This Once)

### Prerequisites
- **Python 3.10+**
- **Node.js 18+**
- A **Google Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey) *(make sure your API key project has billing/tier enabled if hitting free-tier limits)*

### Step 1: Configure `.env`
```powershell
Copy-Item .env.example .env
```
Open `.env` and set:
```env
GEMINI_API_KEY=your_real_key_here
```
> **Never commit `.env` to Git.** It is already ignored in `.gitignore`.

### Step 2: Run the Backend (Terminal 1)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Step 3: Run the Frontend (Terminal 2)
```powershell
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** and click any benchmark card to run **KaiPo**!

---

## 6. API Endpoints Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Backend health, active model names, and API key status. |
| `GET` | `/api/samples` | Lists built-in demo filings + auto-discovered PDFs in `backend/data/samples/`. |
| `GET` | `/api/ticker/{ticker}` | Live SEC EDGAR filing metadata (US) or NSE/BSE routing note (India). |
| `POST` | `/api/analyze/sample/{sample_id}?enable_search=true` | Runs the full 5-step KaiPo pipeline on a sample filing. |
| `POST` | `/api/analyze/upload` | Multipart upload: `filing` (required PDF/TXT), `prior_filing` (optional), `audio` (optional), `market`, `ticker`, `enable_search`. |
| `POST` | `/api/ask` | Follow-up Q&A with `use_cache`, `use_code_execution`, and `use_search` flags. |
| `GET` | `/api/analyses/{analysis_id}` | Fetch a previously generated analysis from session memory. |
| `POST` | `/api/analyze/sec-url` | Fetches an official `sec.gov` filing HTML/TXT directly (SSRF-safe) and runs the full pipeline. |
| `POST` | `/api/benchmark/cache` | Runs the same prompt uncached vs. cached and reports latency delta & tokens saved. |
| `GET` | `/api/snapshots` | Lists saved offline fallback snapshots in `backend/data/snapshots/`. |
| `POST` | `/api/snapshots/save/{analysis_id}` | Saves a verified live analysis JSON as an offline fallback snapshot. |

---

## 7. Hackathon Evaluation Rubric Alignment

- **Technical Implementation (25):** Multi-step FastAPI + React architecture, strict Pydantic schemas, deterministic Python verifier, model routing, and graceful fallbacks.
- **Gemini Integration & Effective Use (25):** Flash + Pro routing, multimodal PDF/audio, Structured Outputs, Google Search Grounding, Code Execution, Context Caching, plus visible limitation handling & confidence badges.
- **Design & UX (20):** Clean fintech dark UI, `Simple (ELI15)` vs. `Analyst Mode` toggle, Claim vs. Reality Receipt Cards, and one-click sample demos.
- **Functionality & Completion (20):** Complete end-to-end flow for both US (`USD`) & Indian (`INR Cr`) filings, plus custom upload & live Q&A.
- **Learning & Experimentation (10):** Live **Gemini Pipeline Inspector** (latency, tokens, cache hits, fallbacks) + `docs/EXPERIMENTS.md` benchmark findings.

---

## Disclaimer
**KaiPo** is an AI-assisted analytical and educational research tool built for hackathon demonstration. It does **not** provide financial, investment, legal, or trading advice.
