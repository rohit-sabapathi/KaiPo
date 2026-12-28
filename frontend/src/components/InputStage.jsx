import { useState } from 'react';
import {
  Upload,
  Sparkles,
  Mic,
  FileText,
  History,
  Search,
  ExternalLink,
  ArrowRight,
} from 'lucide-react';
import { lookupTicker } from '../api.js';

export default function InputStage({
  samples,
  enableSearch,
  setEnableSearch,
  onRunSample,
  onRunUpload,
  onRunSecUrl,
  health,
}) {
  const [filingFile, setFilingFile] = useState(null);
  const [priorFile, setPriorFile] = useState(null);
  const [audioFile, setAudioFile] = useState(null);
  const [market, setMarket] = useState('');
  const [ticker, setTicker] = useState('');

  const [lookupInput, setLookupInput] = useState('AAPL');
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupResult, setLookupResult] = useState(null);
  const [lookupErr, setLookupErr] = useState('');

  const handleSubmitUpload = (e) => {
    e.preventDefault();
    if (!filingFile) return;
    const fd = new FormData();
    fd.append('filing', filingFile);
    if (priorFile) fd.append('prior_filing', priorFile);
    if (audioFile) fd.append('audio', audioFile);
    fd.append('market', market);
    fd.append('ticker', ticker);
    fd.append('enable_search', String(enableSearch));
    onRunUpload(fd);
  };

  const handleLookup = async (e) => {
    e.preventDefault();
    if (!lookupInput.trim()) return;
    setLookupLoading(true);
    setLookupErr('');
    setLookupResult(null);
    try {
      const data = await lookupTicker(lookupInput.trim());
      setLookupResult(data);
    } catch (err) {
      setLookupErr(err.message);
    } finally {
      setLookupLoading(false);
    }
  };

  return (
    <div>
      <section className="hero">
        <span className="pill">
          <Sparkles size={13} />
          Multi-Tool Gemini Pipeline · Structured JSON · Python Verifier · Search Grounding
        </span>
        <h1>
          Catch when a company&apos;s <span>talk</span> doesn&apos;t match its <span>math</span>.
        </h1>
        <p>
          Upload any US (SEC 10-Q/10-K) or Indian (NSE/BSE) quarterly earnings report — plus optional
          prior-quarter filing or earnings call audio. KaiPo extracts executive claims, verifies
          every calculation in Python, cross-checks live news, and runs a grounded Bull vs. Bear debate.
        </p>
      </section>

      {health && !health.gemini_key_configured && (
        <div className="banner banner-warn">
          <strong>Setup reminder:</strong> Add your real <code>GEMINI_API_KEY</code> inside{' '}
          <code>d:\college\hacktowin\.env</code> and restart the backend before running an analysis.
        </div>
      )}

      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 14 }}>
        <h2 className="section-title" style={{ margin: 0 }}>
          <Sparkles size={16} color="#a5b4fc" />
          One-Click Benchmark Demos (US &amp; India)
        </h2>
      </div>

      <div className="sample-grid">
        {samples.map((s) => (
          <div
            key={s.sample_id}
            className="sample-card"
            onClick={() => onRunSample(s.sample_id)}
            role="button"
            tabIndex={0}
          >
            <div className="sample-top">
              <span className={`market-badge ${s.market === 'IN' ? 'market-in' : 'market-us'}`}>
                {s.market === 'IN' ? '🇮🇳 INDIA · NSE' : '🇺🇸 US · SEC'}
              </span>
              <span className="tag tag-neutral">{s.badge}</span>
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: '1.02rem' }}>{s.title}</div>
              <div className="mono xs muted" style={{ marginTop: 2 }}>
                {s.ticker} · {s.period} · {s.currency}
              </div>
            </div>
            <p className="small muted" style={{ margin: '2px 0 8px', lineHeight: 1.5, flex: 1 }}>
              {s.description}
            </p>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <span className="xs dim">
                {s.kind === 'demo_benchmark' ? 'Demo Benchmark Filing' : 'Local PDF'}
              </span>
              <span className="xs" style={{ color: '#a5b4fc', fontWeight: 600, display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                Run KaiPo <ArrowRight size={13} />
              </span>
            </div>
          </div>
        ))}
      </div>

      <div className="input-split">
        <form className="card" onSubmit={handleSubmitUpload}>
          <h3 className="section-title">
            <Upload size={16} color="#a5b4fc" />
            Upload Your Own Filing (PDF / TXT + Optional Audio)
          </h3>

          <div className="file-slot">
            <div>
              <div className="small" style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                <FileText size={14} color="#a5b4fc" /> Current Quarter Filing *
              </div>
              <div className="xs muted">PDF or TXT — US 10-Q/10-K or Indian NSE/BSE result</div>
            </div>
            <input
              type="file"
              accept=".pdf,.txt,.md"
              onChange={(e) => setFilingFile(e.target.files?.[0] || null)}
            />
          </div>

          <div className="file-slot">
            <div>
              <div className="small" style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                <History size={14} color="#f59e0b" /> Prior Quarter Filing (Optional)
              </div>
              <div className="xs muted">Unlocks cross-quarter Promise Tracker audit</div>
            </div>
            <input
              type="file"
              accept=".pdf,.txt,.md"
              onChange={(e) => setPriorFile(e.target.files?.[0] || null)}
            />
          </div>

          <div className="file-slot">
            <div>
              <div className="small" style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Mic size={14} color="#22d3ee" /> Earnings Call Audio (Optional)
              </div>
              <div className="xs muted">MP3/WAV/M4A — Gemini analyzes tone &amp; hedging</div>
            </div>
            <input
              type="file"
              accept="audio/*"
              onChange={(e) => setAudioFile(e.target.files?.[0] || null)}
            />
          </div>

          <div className="row" style={{ marginTop: 12, marginBottom: 14 }}>
            <div style={{ flex: 1, minWidth: 140 }}>
              <input
                className="input"
                placeholder="Ticker (optional, e.g. NVDA, TCS.NS)"
                value={ticker}
                onChange={(e) => setTicker(e.target.value)}
              />
            </div>
            <div style={{ width: 150 }}>
              <select
                className="input"
                value={market}
                onChange={(e) => setMarket(e.target.value)}
              >
                <option value="">Auto Market</option>
                <option value="US">US (USD)</option>
                <option value="IN">India (INR)</option>
              </select>
            </div>
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: '100%', justifyContent: 'center', padding: '10px 16px' }}
            disabled={!filingFile}
          >
            <Sparkles size={15} />
            Analyze Uploaded Filing
          </button>
        </form>

        <div className="card">
          <h3 className="section-title">
            <Search size={16} color="#22d3ee" />
            Live Filing Lookup (SEC EDGAR + NSE/BSE)
          </h3>
          <p className="small muted" style={{ marginTop: 0, lineHeight: 1.5 }}>
            Pull official recent 10-K / 10-Q / 8-K links for US stocks directly from SEC EDGAR, or
            check Indian ticker routing (<code>.NS</code> / <code>.BO</code>).
          </p>

          <form onSubmit={handleLookup} className="row" style={{ flexWrap: 'nowrap', marginBottom: 12 }}>
            <input
              className="input mono"
              placeholder="AAPL, NVDA, MSFT, TCS.NS..."
              value={lookupInput}
              onChange={(e) => setLookupInput(e.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={lookupLoading}>
              {lookupLoading ? '...' : 'Lookup'}
            </button>
          </form>

          <div className="row" style={{ marginBottom: 12 }}>
            {['AAPL', 'NVDA', 'TSLA', 'TCS.NS', 'INFY.NS'].map((sym) => (
              <button
                key={sym}
                type="button"
                className="btn btn-sm"
                onClick={() => setLookupInput(sym)}
              >
                {sym}
              </button>
            ))}
          </div>

          {lookupErr && <div className="banner banner-error">{lookupErr}</div>}

          {lookupResult && (
            <div className="card-subtle">
              <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
                <strong className="small">
                  {lookupResult.company_name || lookupResult.ticker}
                </strong>
                <span className={`market-badge ${lookupResult.market === 'IN' ? 'market-in' : 'market-us'}`}>
                  {lookupResult.market}
                </span>
              </div>
              <p className="xs muted" style={{ margin: '0 0 8px', lineHeight: 1.5 }}>
                {lookupResult.note}
              </p>
              {lookupResult.latest_filings?.length > 0 && (
                <div style={{ display: 'grid', gap: 6 }}>
                  {lookupResult.latest_filings.map((f) => (
                    <div
                      key={f.accession}
                      className="row xs"
                      style={{
                        justifyContent: 'space-between',
                        padding: '6px 8px',
                        borderRadius: 6,
                        background: 'rgba(7,11,20,0.65)',
                        border: '1px solid var(--border)',
                        gap: 8,
                      }}
                    >
                      <a
                        href={f.url}
                        target="_blank"
                        rel="noreferrer"
                        className="mono"
                        style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}
                      >
                        <strong>{f.form}</strong> · {f.filing_date} <ExternalLink size={11} />
                        {f.label && (
                          <span
                            className={`tag ${f.has_financials ? 'tag-green' : 'tag-neutral'}`}
                            style={{ fontSize: '0.64rem', padding: '1px 6px' }}
                          >
                            {f.label}
                          </span>
                        )}
                      </a>
                      {onRunSecUrl && (
                        <button
                          type="button"
                          className="btn btn-sm"
                          style={{ padding: '3px 8px', fontSize: '0.7rem' }}
                          onClick={() =>
                            onRunSecUrl({
                              url: f.url,
                              ticker: lookupResult.ticker,
                              enable_search: enableSearch,
                            })
                          }
                        >
                          <Sparkles size={11} color="#a5b4fc" /> Analyze Direct
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
