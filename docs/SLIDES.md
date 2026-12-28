# KaiPo — 5-Slide Hackathon Pitch Deck Outline

Ready to paste into **Google Slides / Canva / PowerPoint** (keep text minimal, show screenshots + big numbers!).

---

## Slide 1 — Title & Hook
- **Title:** **KaiPo**
- **Subtitle:** *Catch when a company's **talk** doesn't match its **math**.*
- **Line:** US & India Earnings & Filing Forensics Engine · Powered by **Google Gemini API**
- **Visual:** Screenshot of the dark dashboard Score Ring + Receipt Card.

## Slide 2 — The Problem
- **Headline:** *Headlines sell hype. Real risks hide in footnotes.*
- **3 Punchy Bullets:**
  - Quarterly filings (SEC 10-Q/10-K, NSE/BSE results) are **50–150 pages** of dense tables + PR spin.
  - Generic AI chatbots **hallucinate percentages**, ignore cash flow, and miss CEO-vs-CFO tone shifts.
  - Institutional forensic tools cost **$10,000+/year** — retail investors & students are locked out.

## Slide 3 — Architecture & Gemini API Stack *(Hits 50/100 pts!)*
- **Headline:** *Not a chatbot wrapper — a verified 5-step Gemini pipeline.*
- **Diagram:** Copy the Mermaid flowchart from `README.md`!
- **6 Native Gemini Tools Highlighted:**
  1. **Model Routing** (`gemini-2.5-flash` → `gemini-2.5-pro` + auto fallback)
  2. **Structured Outputs** (strict Pydantic JSON schemas)
  3. **Multimodal Input + Files API** (PDFs >10 MB + earnings call audio)
  4. **Google Search Grounding** (live peer & news URLs)
  5. **Code Execution** (live Python Q&A verification) + **Context Caching**
  6. **Gemini Multi-Speaker TTS** (Bull vs. Bear Voice Debate)

## Slide 4 — Live Demo Highlights *(Hits 40/100 pts!)*
- **Headline:** *Zero-jargon UX built for both analysts and beginners.*
- **4 Callout Screenshots:**
  - **11 Deterministic Python Checks** (e.g., Inventory `+31.4%` vs Revenue `+4.2%`)
  - **Simple (ELI15) ↔ Analyst Mode** instant toggle
  - **Bull vs. Bear Voice Debate** + **Speaker Hedging Scorecard**
  - **US (`USD`) vs. India (`₹ Cr`) Compare** + **One-Click Memo/PDF Export**

## Slide 5 — What We Learned, Benchmarks & Limitations *(Easy 10/10 pts!)*
- **Headline:** *Honest engineering beats blind AI hype.*
- **3 Key Learnings (from `docs/EXPERIMENTS.md`):**
  - Tightened FCF reconciliation materiality **`8% → 5%`** after our test suite caught a real `6.6%` gap.
  - Built **3-tier resilience** for SEC filings (*streamed HTML → XBRL JSON → Search Grounding fallback*).
  - Exposed every latency, token count, fallback, and **skipped cache threshold** transparently inside **Gemini Trace**.
- **Explicit Guardrails:** Confidence badges · Source quotes · Not financial advice · Offline snapshot backup.
