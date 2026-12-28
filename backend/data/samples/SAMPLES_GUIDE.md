# Real Public Datasets Guide for KaiPo (`backend/data/samples/`)

Drop any real PDF earnings report into this folder and **KaiPo auto-discovers it on the home screen**.

## 1. Real US Stocks (100% Free — Official SEC EDGAR)
- Go to **https://www.sec.gov/edgar/searchedgar/companysearch**
- Search **Apple (`AAPL`)**, **Nvidia (`NVDA`)**, **Microsoft (`MSFT`)**, or **Tesla (`TSLA`)**
- Download the latest **10-Q** or **8-K (Item 2.02 Earnings Release)** as PDF (or use KaiPo's built-in **Live Filing Lookup → Analyze Direct** button!).
- Save into `backend/data/samples/` (e.g., `apple_q1_2026.pdf`).

## 2. Real Indian Stocks (100% Free — BSE / NSE / Company IR)
- Visit **https://www.bseindia.com** or **https://www.nseindia.com** (or company Investor Relations page):
  - **TCS**, **Infosys**, **Reliance Industries**, **HDFC Bank**, **Zomato / Eternal**, **Tata Motors**
- Download the **Quarterly Results PDF** or **Investor Presentation** (typically 5–25 pages, very clean!).
- Save into `backend/data/samples/` (e.g., `infosys_q3_fy26.pdf`).
- **Bonus for Promise Tracker:** Grab **two consecutive quarters** (e.g., Q2 and Q3 PDFs) and upload both in the UI!

## 3. Earnings Call Audio Clip (2–4 Minutes)
- Download/trim a short public earnings-call clip (MP3/WAV/M4A, e.g., CEO opening remarks or a tough analyst Q&A exchange) from a company's IR webcast archive or YouTube.
- Upload it in the **Earnings Call Audio (Optional)** slot — Gemini analyzes tone, confidence shifts, hesitation, and hedging natively!

## 4. Tip for Context Caching Demos
- Built-in `.txt` demo filings are intentionally short (~600–900 tokens), so they run fast in **Direct Context** mode.
- To see a real **`CACHE HIT`** + speedup percentage in **Ask the Filing → Benchmark Cache**, test with a **real 10+ page PDF** (>1,200 tokens)!
