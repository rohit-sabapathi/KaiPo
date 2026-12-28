# KaiPo Financial Forensics Playbook

> **Important:** This playbook guides **explanation wording and Analyst View interpretation only**. It NEVER changes any score, threshold, or weight. All scoring lives strictly in `backend/app/rulebook.py` and Python code.

---

## 1. Cash Conversion (`OCF / Net Income`)
- **What it means:** How many cents/paise of actual operating cash flow the company collected per dollar/rupee of reported net profit over the **exact same period** (note: match cumulative 6M/9M cash flow with 6M/9M profit!).
- **Why it matters:** Profit on an income statement can be lifted by non-cash accruals, credit sales, or accounting estimates. Cash pays bills, debt, and dividends.
- **Innocent explanations:** Temporary seasonal working-capital build ahead of peak quarters, large upfront supplier prepayments, delayed government/enterprise receivables clearing right after quarter-end, or big tax/bonus timing payments.
- **Sector differences:** SaaS/IT services often convert >1.0x thanks to upfront billings; fast-scaling manufacturing/EV firms often dip below 1.0x during working-capital expansion.

## 2. Receivables Divergence (`Receivables Δ − Revenue Δ`)
- **What it means:** Whether unpaid customer bills (`Accounts Receivable` / `Trade Receivables`) are growing meaningfully faster than top-line sales.
- **Why it matters:** Could signal slower customer collections, extended credit terms to close deals ("channel stuffing" / pull-forward), or bad-debt risk.
- **Innocent explanations:** Large enterprise/government contracts billed late in the quarter, rupee/dollar FX translation on export receivables, or temporary subsidy disbursement cycles (e.g., India EV subsidies).
- **Sector differences:** IT services & B2B industrials watch DSO closely; consumer retail typically has very low receivables so small percentage swings can look dramatic.

## 3. Operating Margin Ex-Exceptional (`EBIT ex-one-offs / Revenue`)
- **What it means:** Core day-to-day profitability after COGS, R&D, and SG&A — **excluding one-off/exceptional items** so restructuring charges, litigation settlements, or asset sale gains don't mask real operating performance.
- **Why it matters:** Shows pricing power, wage/input-cost discipline, and operating leverage. Note: add back exceptional items ONLY when reported operating income actually includes them.
- **Innocent explanations:** Deliberate upfront R&D/AI hiring, new factory/store ramp-up, seasonal utilization dips (e.g., furloughs in Q3 for Indian IT), or temporary input-cost spikes.
- **Sector differences:** Indian IT services typically run 18–25%+ operating margins (sensitive to utilization & wage hikes); retail/auto run much lower single-digit/low-teens margins.

## 4. Revenue Growth (`Revenue YoY %`)
- **What it means:** Year-over-year change in comparable-period sales (same quarter last year, same basis: consolidated or standalone).
- **Why it matters:** Separates genuine demand expansion from cost-cutting-only earnings beats.
- **Innocent explanations:** Divestitures, planned product transitions, FX headwinds (constant-currency growth may differ), or exceptionally strong prior-year base.
- **Sector differences:** Mature staples/IT grow slower steadily; high-growth EV/SaaS names are judged relative to capacity & bookings.

## 5. Gross Margin (`Gross Profit / Revenue`)
- **What it means:** Share of each sales unit left after direct product/delivery costs.
- **Why it matters:** Captures pricing power, discounting/markdown pressure, and input-cost pass-through.
- **Innocent explanations:** Temporary mix shift toward lower-margin hardware/new launches or deliberate land-and-expand pricing.
- **Sector differences:** **Not applicable** to pure IT services (where people cost sits below or mixes inconsistently across Indian Ind-AS reporting).

## 6. Inventory Divergence (`Inventory Δ − Revenue Δ`)
- **What it means:** Whether unsold goods/raw materials are growing faster than sales.
- **Why it matters:** Piling inventory risks future clearance markdowns, obsolescence, and cash tie-up.
- **Innocent explanations:** Deliberate pre-festive/holiday stocking (e.g., Q2/Q3 ahead of Diwali/Christmas), strategic component pre-buys against supply shortages, or new store openings.
- **Sector differences:** Critical for retail and manufacturing/EV; **not applicable** for IT services and pure SaaS.

## 7. Deferred Revenue Divergence (`Deferred Rev Δ − Revenue Δ`)
- **What it means:** Whether upfront prepaid customer billings/contract liabilities are growing in line with recognized revenue.
- **Why it matters:** Leading indicator of future subscription/contract demand.
- **Innocent explanations:** Shift from annual upfront billing to monthly/quarterly invoicing, or multi-year billing timing around renewals.
- **Sector differences:** Most informative for SaaS/cloud and recurring-contract businesses; optional/missing for traditional retail or auto.

## 8. Free Cash Flow & Runway (`OCF − |CapEx|`)
- **What it means:** Cash generated after maintaining/expanding physical assets. When negative, runway estimates how many **quarters** current cash lasts at that quarterly burn rate.
- **Why it matters:** Distinguishes self-funding compounders from businesses reliant on debt or equity raises.
- **Innocent explanations:** Peak multi-year capex cycles (gigafactories, AI data centers, distribution hubs) where investment temporarily depresses FCF before generating future returns.
- **Sector differences:** Asset-light IT/SaaS usually generate strong FCF; EV/infra companies intentionally burn FCF during expansion.

## 9. FCF Reconciliation *(Honesty Score)*
- **What it means:** Whether management's headline "Adjusted / Reported Free Cash Flow" matches standard `OCF − |CapEx|`.
- **Why it matters:** Large unexplained exclusions ("strategic capex" removed from CapEx) can make cash generation look healthier than reality.
- **Innocent explanations:** Standard finance-lease principal repayments or clearly disclosed one-off acquisition/land deposits.

## 10. Debt-to-Cash Ratio & Debt Surge
- **What it means:** Balance-sheet cushion (`Debt / Cash`) and rapid borrowing growth (`Debt Δ %`).
- **Why it matters:** High or rising leverage magnifies interest-rate risk and reduces flexibility in downturns.
- **Innocent explanations:** Low-cost long-term project financing, working-capital lines, or debt issued to fund buybacks/acquisitions with strong cash flow.

## 11. Stock-Based Compensation (`SBC / Revenue`)
- **What it means:** Share of sales paid to employees in equity instead of cash.
- **Why it matters:** Non-GAAP profit adds back SBC, which can hide real compensation expense and dilute shareholders over time.
- **Innocent explanations:** Retention grants for scarce AI/engineering talent or newly public tech companies normalizing post-IPO grants.

## General Guidance for Indian vs. US Filings
- **Consolidated vs. Standalone:** Indian results (NSE/BSE Ind-AS) show *both* tables side-by-side — **default to Consolidated** and never mix figures across bases!
- **Numbering & Units:** Watch Indian digit grouping (`1,45,463` = `145463`), bracketed negatives `(1,250)` = `-1250`, and `Crore`/`Lakh` consistency.
- **Banks & NBFCs:** Standard corporate checks (inventory, gross margin, cash conversion, FCF) do **not** apply to financial institutions whose raw material is money — mark sector as unsupported.
