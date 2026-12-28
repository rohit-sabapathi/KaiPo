from __future__ import annotations

import asyncio
import re
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import urlparse

import httpx
from .config import SEC_USER_AGENT
from .schemas import LiveTickerResponse

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
ALLOWED_SEC_HOSTS = {"www.sec.gov", "data.sec.gov"}
_cik_cache: dict[str, tuple[str, str]] = {}


_SKIP_TAGS = {
    "script",
    "style",
    "noscript",
    "ix:header",
    "ix:hidden",
    "ix:references",
    "ix:resources",
    "xbrli:context",
    "xbrli:unit",
    "xbrldi:explicitmember",
}


class _HtmlTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        tl = tag.lower()
        if tl in _SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth > 0:
            return
        elif tl in {"p", "div", "tr", "br", "h1", "h2", "h3", "h4", "li"}:
            self._parts.append("\n")
        elif tl in {"td", "th"}:
            self._parts.append(" | ")

    def handle_endtag(self, tag: str) -> None:
        tl = tag.lower()
        if tl in _SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth > 0:
            return
        elif tl in {"p", "tr", "h1", "h2", "h3", "h4"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data.strip():
            self._parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self._parts)
        raw = re.sub(r"[ \t]+", " ", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


async def _resolve_cik(ticker: str) -> Optional[tuple[str, str]]:
    clean = ticker.strip().upper()
    if clean in _cik_cache:
        return _cik_cache[clean]
    if clean in POPULAR_US_CIKS:
        return POPULAR_US_CIKS[clean]
    headers = {
        "User-Agent": SEC_USER_AGENT,
        "Accept": "application/json",
        "Accept-Encoding": "gzip, deflate",
    }
    last_exc: Optional[Exception] = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=10.0), headers=headers) as client:
                resp = await client.get(SEC_TICKERS_URL)
                resp.raise_for_status()
                data = resp.json()
                for entry in data.values():
                    t = str(entry.get("ticker", "")).upper()
                    cik = str(entry.get("cik_str", "")).zfill(10)
                    title = str(entry.get("title", ""))
                    if t:
                        _cik_cache[t] = (cik, title)
            return _cik_cache.get(clean)
        except Exception as exc:
            last_exc = exc
            if attempt == 0:
                await asyncio.sleep(0.6)
    raise last_exc if last_exc else RuntimeError(f"Failed to resolve SEC CIK for {clean}.")


async def fetch_sec_xbrl_summary(ticker: str) -> str:
    """
    Lightweight fallback: pull real audited GAAP facts directly from SEC EDGAR's
    official XBRL companyfacts JSON API (fast, tiny, never hits 20 MB HTML timeouts).
    """
    resolved = await _resolve_cik(ticker)
    if not resolved:
        raise ValueError(f"Could not resolve SEC CIK for ticker '{ticker}'.")
    cik, company_name = resolved
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    headers = {
        "User-Agent": SEC_USER_AGENT,
        "Accept": "application/json",
        "Accept-Encoding": "gzip, deflate",
    }
    facts_json = None
    last_exc: Optional[Exception] = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=10.0), headers=headers) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                facts_json = resp.json()
                break
        except Exception as exc:
            last_exc = exc
            if attempt == 0:
                await asyncio.sleep(0.7)
    if facts_json is None:
        raise last_exc if last_exc else RuntimeError(f"Failed to fetch SEC XBRL facts for {ticker}.")

    us_gaap = facts_json.get("facts", {}).get("us-gaap", {})
    tag_map = [
        ("Revenue", ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"], "USD M", 1e6),
        ("Gross Profit", ["GrossProfit"], "USD M", 1e6),
        ("Operating Income", ["OperatingIncomeLoss"], "USD M", 1e6),
        ("Net Income", ["NetIncomeLoss"], "USD M", 1e6),
        ("Operating Cash Flow", ["NetCashProvidedByUsedInOperatingActivities"], "USD M", 1e6),
        ("CapEx", ["PaymentsToAcquirePropertyPlantAndEquipment"], "USD M", 1e6),
        ("Inventory", ["InventoryNet"], "USD M", 1e6),
        ("Accounts Receivable", ["AccountsReceivableNetCurrent"], "USD M", 1e6),
        ("Cash & Equivalents", ["CashAndCashEquivalentsAtCarryingValue"], "USD M", 1e6),
        ("Total Debt", ["LongTermDebt", "LongTermDebtNoncurrent"], "USD M", 1e6),
        ("Stock-Based Compensation", ["ShareBasedCompensation"], "USD M", 1e6),
        ("Diluted EPS", ["EarningsPerShareDiluted"], "USD/share", 1.0),
    ]

    # Match comparable durations (never pair 12M 10-K against 9M/3M 10-Q for flow items!)
    def _duration_days(entry: dict) -> Optional[int]:
        s_str, e_str = entry.get("start"), entry.get("end")
        if not s_str or not e_str:
            return None
        try:
            from datetime import date
            d0 = date.fromisoformat(str(s_str)[:10])
            d1 = date.fromisoformat(str(e_str)[:10])
            return (d1 - d0).days
        except Exception:
            return None

    rows: list[str] = []
    latest_period = "Latest Reported"
    for label, tags, unit, divisor in tag_map:
        unit_key = "USD/shares" if unit == "USD/share" else "USD"
        picked: list[dict] = []
        for tag in tags:
            entries = us_gaap.get(tag, {}).get("units", {}).get(unit_key, [])
            filtered = [e for e in entries if e.get("form") in {"10-K", "10-Q"} and e.get("val") is not None]
            if filtered:
                # Deduplicate by (duration_bucket, end_date) keeping newest filing
                by_key: dict[tuple[str, str], dict] = {}
                for e in filtered:
                    end = str(e.get("end", ""))
                    dd = _duration_days(e)
                    if dd is None:
                        bucket = "INST"
                    elif 70 <= dd <= 115:
                        bucket = "3M"
                    elif 160 <= dd <= 210:
                        bucket = "6M"
                    elif 250 <= dd <= 300:
                        bucket = "9M"
                    elif 340 <= dd <= 390:
                        bucket = "12M"
                    else:
                        continue
                    k = (bucket, end)
                    if end and (k not in by_key or str(e.get("filed", "")) >= str(by_key[k].get("filed", ""))):
                        e_copy = dict(e)
                        e_copy["_bucket"] = bucket
                        by_key[k] = e_copy
                # Prefer latest 3M for flow items if available, else 12M/6M/9M; balance sheet uses INST
                all_vals = list(by_key.values())
                all_vals.sort(key=lambda x: x.get("end", ""), reverse=True)
                if all_vals:
                    # Pick most recent bucket with at least 2 entries ~1 year apart if possible
                    chosen_bucket = all_vals[0]["_bucket"]
                    same_bucket = [x for x in all_vals if x["_bucket"] == chosen_bucket]
                    if len(same_bucket) < 2 and chosen_bucket == "12M":
                        # Check 3M fallback
                        m3 = [x for x in all_vals if x["_bucket"] == "3M"]
                        if len(m3) >= 2:
                            same_bucket = m3
                            chosen_bucket = "3M"
                    picked = same_bucket
                    break
        if len(picked) >= 1:
            curr = picked[0]
            curr_val = round(float(curr["val"]) / divisor, 2)
            curr_end = str(curr.get("end", ""))
            curr_form = curr.get("form", "")
            bucket = curr.get("_bucket", "3M")
            pm = "3" if bucket in {"3M", "INST"} else bucket.replace("M", "")
            if latest_period == "Latest Reported" and curr_end:
                latest_period = f"{curr_form} ended {curr_end} ({bucket})"
            # Find prior-year comparable (~330 to 400 days earlier) in same bucket
            prev = None
            try:
                from datetime import date
                cd = date.fromisoformat(curr_end[:10])
                yoy_candidates = [
                    x for x in picked[1:]
                    if 320 <= (cd - date.fromisoformat(str(x.get("end", ""))[:10])).days <= 410
                ]
                if yoy_candidates:
                    prev = yoy_candidates[0]
            except Exception:
                pass
            if prev is None and len(picked) >= 2:
                prev = picked[1]
            if prev is not None:
                prev_val = round(float(prev["val"]) / divisor, 2)
                rows.append(
                    f"{label} ({curr_end} vs {prev.get('end', '')}) | {curr_val} | {prev_val} | {unit} | {pm}M"
                )
            else:
                rows.append(f"{label} ({curr_end}) | {curr_val} | N/A | {unit} | {pm}M")

    if not rows:
        raise ValueError(f"No usable US-GAAP XBRL metrics found for {ticker}.")

    table = "\n".join(rows)
    return (
        f"[OFFICIAL SEC EDGAR XBRL COMPANYFACTS]\n"
        f"COMPANY: {company_name}\n"
        f"TICKER: {ticker.upper()} (US | CIK {cik})\n"
        f"PERIOD: {latest_period}\n"
        f"STATEMENT BASIS: consolidated\n"
        f"NOTE: Official audited US-GAAP XBRL facts loaded directly from SEC EDGAR (data.sec.gov) "
        f"with duration-matched YoY comparisons.\n\n"
        f"=== LINE ITEM | CURRENT | PRIOR | UNIT | PERIOD_MONTHS ===\n{table}\n\n"
        f"Note to analyst: No CEO/CFO narrative transcript is included in XBRL-only facts, "
        f"so focus forensic flags strictly on verified financial trends and clearly note the missing narrative in limitations."
    )


async def fetch_sec_quarterly_series(ticker: str, max_quarters: int = 8) -> dict[str, list[dict]]:
    """
    Fetch raw SEC EDGAR XBRL facts with FULL start/end/form/filed metadata so trends.py
    can enforce single-quarter duration matching (never mixing 3M, 6M, 9M, and 12M periods).
    """
    resolved = await _resolve_cik(ticker)
    if not resolved:
        raise ValueError(f"Could not resolve SEC CIK for ticker '{ticker}'.")
    cik, _ = resolved
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    headers = {
        "User-Agent": SEC_USER_AGENT,
        "Accept": "application/json",
        "Accept-Encoding": "gzip, deflate",
    }
    facts_json = None
    last_exc: Optional[Exception] = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=10.0), headers=headers) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                facts_json = resp.json()
                break
        except Exception as exc:
            last_exc = exc
            if attempt == 0:
                await asyncio.sleep(0.7)
    if facts_json is None:
        raise last_exc if last_exc else RuntimeError(f"Failed to fetch SEC XBRL facts for {ticker}.")

    us_gaap = facts_json.get("facts", {}).get("us-gaap", {})
    tag_map = {
        "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
        "operating_income": ["OperatingIncomeLoss"],
        "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
        "net_income": ["NetIncomeLoss"],
        "accounts_receivable": ["AccountsReceivableNetCurrent"],
        "deferred_revenue": ["DeferredRevenueCurrent", "ContractWithCustomerLiabilityCurrent", "DeferredRevenue"],
    }
    series: dict[str, list[dict]] = {}
    for key, tags in tag_map.items():
        picked: list[dict] = []
        for tag in tags:
            entries = us_gaap.get(tag, {}).get("units", {}).get("USD", [])
            filtered = [
                {
                    "start": e.get("start"),
                    "end": e.get("end"),
                    "val": e.get("val"),
                    "form": e.get("form"),
                    "filed": e.get("filed"),
                    "basis": "consolidated",
                }
                for e in entries
                if e.get("form") in {"10-K", "10-Q"} and e.get("val") is not None
            ]
            if filtered:
                picked = filtered
                break
        series[key] = picked
    return series


async def fetch_sec_filing_text(
    url: str,
    max_chars: int = 160_000,
    max_download_bytes: int = 3_500_000,
    ticker_fallback: Optional[str] = None,
) -> str:
    """Safely stream an official SEC EDGAR filing HTML/TXT into clean text, with XBRL fallback."""
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_SEC_HOSTS:
        raise ValueError("Only official https://www.sec.gov/... filing URLs are allowed.")
    if not parsed.path.startswith("/Archives/edgar/data/"):
        raise ValueError("URL must point to an SEC EDGAR archive document under /Archives/edgar/data/.")

    headers = {
        "User-Agent": SEC_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    }
    timeout = httpx.Timeout(25.0, connect=10.0)
    html_exc: Optional[Exception] = None

    for attempt in range(3):
        try:
            chunks: list[bytes] = []
            total = 0
            content_type = ""
            async with httpx.AsyncClient(timeout=timeout, headers=headers, follow_redirects=True) as client:
                async with client.stream("GET", url) as resp:
                    resp.raise_for_status()
                    content_type = resp.headers.get("content-type", "").lower()
                    async for chunk in resp.aiter_bytes(chunk_size=65_536):
                        chunks.append(chunk)
                        total += len(chunk)
                        if total >= max_download_bytes:
                            break
            raw_text = b"".join(chunks).decode("utf-8", errors="replace")

            if "html" in content_type or "<html" in raw_text[:800].lower():
                parser = _HtmlTextExtractor()
                parser.feed(raw_text)
                clean_text = parser.get_text()
            else:
                clean_text = re.sub(r"\n{3,}", "\n\n", raw_text).strip()

            if len(clean_text) < 200 and ticker_fallback:
                return await fetch_sec_xbrl_summary(ticker_fallback)

            if len(clean_text) > max_chars:
                clean_text = (
                    clean_text[:max_chars]
                    + f"\n\n[Truncated to {max_chars:,} characters for hackathon speed — upload PDF directly for full file.]"
                )
            return clean_text
        except Exception as exc:
            html_exc = exc
            if attempt < 2:
                await asyncio.sleep(0.6 * (attempt + 1))

    xbrl_note = ""
    if ticker_fallback:
        try:
            return await fetch_sec_xbrl_summary(ticker_fallback)
        except Exception as xbrl_exc:
            xbrl_note = f" XBRL fallback also failed ({type(xbrl_exc).__name__}: {xbrl_exc})."
    raise RuntimeError(
        f"SEC EDGAR blocked or timed out ({type(html_exc).__name__}: {html_exc}).{xbrl_note} "
        f"Tip: set SEC_USER_AGENT in .env to 'KaiPo/1.0 (your-real-email@example.com)' "
        f"or download & upload the filing PDF directly."
    ) from html_exc


POPULAR_US_CIKS: dict[str, tuple[str, str]] = {
    "AAPL": ("0000320193", "Apple Inc."),
    "NVDA": ("0001045810", "NVIDIA CORP"),
    "MSFT": ("0000789019", "MICROSOFT CORP"),
    "TSLA": ("0001318605", "Tesla, Inc."),
    "AMZN": ("0001018724", "AMAZON COM INC"),
    "GOOGL": ("0001652044", "Alphabet Inc."),
    "META": ("0001326801", "Meta Platforms, Inc."),
}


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

    headers = {
        "User-Agent": SEC_USER_AGENT,
        "Accept": "application/json",
        "Accept-Encoding": "gzip, deflate",
    }
    timeout = httpx.Timeout(15.0, connect=10.0)
    last_exc: Exception | None = None

    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=timeout, headers=headers) as client:
                match = _cik_cache.get(clean) or POPULAR_US_CIKS.get(clean)
                if not match and not _cik_cache:
                    resp = await client.get(SEC_TICKERS_URL)
                    resp.raise_for_status()
                    data = resp.json()
                    for entry in data.values():
                        t = str(entry.get("ticker", "")).upper()
                        cik_str = str(entry.get("cik_str", "")).zfill(10)
                        title_str = str(entry.get("title", ""))
                        if t:
                            _cik_cache[t] = (cik_str, title_str)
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

                fin_filings = []
                event_filings = []
                for form, fdate, acc, doc in zip(forms, dates, accessions, primary_docs):
                    if form in {"10-K", "10-Q"} and len(fin_filings) < 4:
                        acc_nodash = acc.replace("-", "")
                        cik_int = str(int(cik))
                        url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{doc}"
                        fin_filings.append(
                            {
                                "form": form,
                                "filing_date": fdate,
                                "accession": acc,
                                "url": url,
                                "has_financials": True,
                                "label": "Full Financials",
                            }
                        )
                    elif form == "8-K" and len(event_filings) < 2:
                        acc_nodash = acc.replace("-", "")
                        cik_int = str(int(cik))
                        url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{doc}"
                        event_filings.append(
                            {
                                "form": form,
                                "filing_date": fdate,
                                "accession": acc,
                                "url": url,
                                "has_financials": False,
                                "label": "Event Notice",
                            }
                        )
                    if len(fin_filings) >= 4 and len(event_filings) >= 2:
                        break
                filings = fin_filings + event_filings

                return LiveTickerResponse(
                    ticker=clean,
                    market="US",
                    company_name=title,
                    cik=cik,
                    latest_filings=filings,
                    note=(
                        f"Found {len(fin_filings)} full-financial filing(s) (10-Q/10-K) and "
                        f"{len(event_filings)} recent 8-K event notice(s) for {title} ({clean})."
                    ),
                )
        except Exception as exc:
            last_exc = exc
            if attempt == 0:
                await asyncio.sleep(0.6)
                continue

    return LiveTickerResponse(
        ticker=clean,
        market="US",
        note=(
            f"SEC EDGAR live lookup unavailable on this network ({type(last_exc).__name__}). "
            f"You can still upload any PDF or run built-in demos."
        ),
    )
