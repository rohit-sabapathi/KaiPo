# KaiPo — 3-Minute Winning Demo Script

> **Goal:** Make both *technical* and *non-stock* judges say **"WHOA"** while visibly proving all 5 rubric categories.

---

## Before Stepping Up (30-Second Prep)
1. Ensure backend (`8000`) and frontend (`5173`) are running.
2. Run **`Apex Outdoor Retail`** (`US`) **and** **`Vayu Electric Mobility`** (`India`) once beforehand so:
   - Both sit in **Compare / History** ready to showcase side-by-side!
   - Both are saved via **Save Snapshot** as emergency Wi-Fi backup.
3. Open `http://localhost:5173` in **Simple (ELI15)** mode.

---

## Minute-by-Minute Script (3:00 Total)

### **0:00–0:25 — The Hook (Plain English)**
> *"Companies love celebrating 'record demand' on earnings calls—while hiding warning signs like piling unsold stock or shrinking cash inside a 100-page PDF. **KaiPo** is a forensic engine for **US and Indian stocks** that catches when a company's **talk** doesn't match its **math**—powered end-to-end by **Google Gemini**."*

### **0:25–1:05 — The Reveal: Red Flags + Simple/Analyst Toggle**
- Click **`Apex Outdoor Retail`** (paired Q1+Q2 filing). *(Or open from Compare if Wi-Fi is slow.)*
- Point to the **KaiPo Score Ring** (`Red Flag Alert`) and the **11 Python Forensic Checks** (`Inventory +31.4% vs Revenue +4.2%`, `OCF/NI = 0.42x`).
- Click **Python Formula** on one metric:
  > *"Crucial design choice: we NEVER trust an LLM's mental math. Gemini extracts strict JSON; **Python** verifies every single formula."*
- Flip the header toggle **`Simple (ELI15)` → `Analyst Mode` → back to `Simple`**.
- Show the **Receipt Cards** (filter to **`Red`**!) + **Speaker Hedging & CEO-vs-CFO Tone Gap**.

### **1:05–1:35 — Visual Charts & US vs. India Compare**
- Click **`Charts`** tab → show the diverging growth bars (*Inventory shooting right, Revenue barely moving*).
- Click **`Compare`** in the header → show **US (`APEX`) vs. India (`VAYUMOT.NS`, ₹ Cr)** side-by-side!

### **1:35–2:15 — The "WHOA" Moment: Bull vs. Bear Voice Debate**
- Click **`Bull vs. Bear Debate`** tab → point to the Arbiter bar & falsifiers.
- Click **`Generate Bull vs. Bear Voice Debate`** → play **10–15 seconds** of the two-voice trading-floor clash (*Gemini Multi-Speaker TTS, with automatic browser 2-voice fallback!*).

### **2:15–2:45 — Under the Hood (Locks in 50/100 Engineering + Gemini Score!)**
- Click **`Ask the Filing`** → mention **Context Caching** + **Gemini Code Execution** (show **`Benchmark Cache`** if you have a large PDF loaded!).
- Click **`Gemini Trace`** in the header to open the slide-over **Pipeline Inspector**:
  > *"Every single step is transparent: Flash Structured Extraction → Python Verifier → Google Search Grounding → Pro Synthesis (w/ auto Flash fallback) → Context Caching—with exact ms latency and token counts."*

### **2:45–3:00 — Learning, Limitations & Close**
- Point to the **Output Limitations & Guardrails** bar (*confidence levels, explicit disclaimers, honest fallbacks*).
- Highlight **1 real thing you learned & fixed** from `docs/EXPERIMENTS.md`:
  > *"When our automated test caught a 6.6% non-GAAP cash-flow gap slipping past an 8% threshold, we tightened materiality to 5% and added XBRL + Search Grounding fallbacks for campus Wi-Fi blocks."*
- End with **`Memo (.md)` / `PDF`** export mention and: *"Thank you — happy to take questions or run a live filing!"*

---

## Tough Judge Questions (30-Second Answers Ready)
- **"Why not just paste the PDF into ChatGPT/Gemini web?"**
  → *"A chat window hallucinates math, mixes units, gives no structured UI, has no deterministic audit checks, and doesn't separate hype from cash flow. KaiPo chains **6 Gemini capabilities** with **11 Python checks**, live grounding, caching, and a transparent trace."*
- **"How do you handle hallucinations / financial advice risk?"**
  → *"Every number is locked to Python formulas and source quotes; external claims use Search Grounding URLs; debate agents can only cite verified facts; every flag includes a confidence rating and limitation note; and we clearly state it is **not financial advice**."*
- **"Why did you build both US and India support?"**
  → *"Retail investors globally read filings in both `USD M` and `INR Cr`. We handle SEC EDGAR (w/ XBRL + Search fallback) for US stocks and NSE/BSE PDF uploads + Search Grounding for Indian stocks."*
