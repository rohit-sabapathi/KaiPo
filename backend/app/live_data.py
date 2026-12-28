from __future__ import annotations

import httpx
from .config import SEC_USER_AGENT
from .schemas import LiveTickerResponse

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
_cik_cache: dict[str, tuple[str, str]] = {}


async def lookup_ticker(ticker: str) -> LiveTickerResponse:
    """
    Look up live filing metadata for US stocks via free SEC EDGAR API,
    or return NSE/BSE metadata guidance for Indian tickers (.NS / .BO).
    """
    clean = ticker.strip().upper()
    if clean.endswith(".NS") or clean.endswith(".BO") or clean in {
        "TCS",
        "INFY",
        "RELIANCE",
        "HDFCBANK",
        "ICICIBANK",
        "WIPRO",
        "ZOMATO",
        "ETERNAL",
        "TATAMOTORS",
        "ITC",
        "SBIN",
    }:
        exchange = "BSE" if clean.endswith(".BO") else "NSE"
        base = clean.replace(".NS", "").replace(".BO", "")
        return LiveTickerResponse(
            ticker=clean,
            market="IN",
            company_name=base,
            latest_filings=[],
            note=(
                f"Indian {exchange} ticker detected. Upload the quarterly PDF/investor presentation from "
                f"NSE/BSE or company IR page for deep forensics — Google Search Grounding will automatically "
                f"cross-check live news, peer multiples, and analyst commentary for {base}."
            ),
        )

    headers = {"User-Agent": SEC_USER_AGENT, "Accept": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
            if not _cik_cache:
                resp = await client.get(SEC_TICKERS_URL)
                resp.raise_for_status()
                data = resp.json()
                for entry in data.values():
                    t = str(entry.get("ticker", "")).upper()
                    cik = str(entry.get("cik_str", "")).zfill(10)
                    title = str(entry.get("title", ""))
                    if t:
                        _cik_cache[t] = (cik, title)

            match = _cik_cache.get(clean)
            if not match:
                return LiveTickerResponse(
                    ticker=clean,
                    market="US",
                    note=f"Ticker '{clean}' was not found in SEC EDGAR. Try uploading its PDF directly.",
                )

            cik, title = match
            sub_url = f"https://data.sec.gov/submissions/CIK{cik}.json"
            sub_resp = await client.get(sub_url)
            sub_resp.raise_for_status()
            sub = sub_resp.json()
            recent = sub.get("filings", {}).get("recent", {})
            forms = recent.get("form", [])
            dates = recent.get("filingDate", [])
            accessions = recent.get("accessionNumber", [])
            primary_docs = recent.get("primaryDocument", [])

            filings = []
            for form, fdate, acc, doc in zip(forms, dates, accessions, primary_docs):
                if form in {"10-K", "10-Q", "8-K"}:
                    acc_nodash = acc.replace("-", "")
                    cik_int = str(int(cik))
                    url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{doc}"
                    filings.append(
                        {"form": form, "filing_date": fdate, "accession": acc, "url": url}
                    )
                if len(filings) >= 6:
                    break

            return LiveTickerResponse(
                ticker=clean,
                market="US",
                company_name=title,
                cik=cik,
                latest_filings=filings,
                note=f"Found {len(filings)} recent SEC EDGAR filings for {title} ({clean}).",
            )
    except Exception as exc:
        return LiveTickerResponse(
            ticker=clean,
            market="US",
            note=f"SEC EDGAR live lookup unavailable right now ({type(exc).__name__}). You can still upload any PDF or run built-in demos.",
        )
