import { useState } from 'react';
import { ArrowRight, ExternalLink, Search, Upload } from 'lucide-react';
import { lookupTicker } from '../api.js';

export default function InputStage({
  samples,
  enableSearch,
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

  const [lookupInput, setLookupInput] = useState('MSFT');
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
    <div className="stack-lg">
      {/* Neo-Brutalist Hero Grid */}
      <section className="hero-grid">
        <div className="hero-main">
          <div className="eyebrow eyebrow-red">US SEC · India Ind-AS · Zero-Math LLM</div>
          <h1 className="hero-title">
            Talk vs. <span className="mark-red">Math.</span>
          </h1>
          <p className="hero-sub">
            Extract verbatim filing figures, run deterministic Python checks, and catch executive
            spin before it hides in footnotes.
          </p>
        </div>
        <div className="hero-stamp">
          <span className="eyebrow" style={{ color: 'rgba(255,255,255,0.86)' }}>
            Forensic Engine
          </span>
          <div className="hero-stamp-num">11</div>
          <span className="xs mono" style={{ fontWeight: 700, letterSpacing: '0.08em' }}>
            DETERMINISTIC CHECKS
          </span>
        </div>
      </section>

      {health && !health.gemini_key_configured && (
        <div className="banner banner-warn">
          <span>Configure <code>GEMINI_API_KEY</code> in <code>.env</code> and restart the backend.</span>
        </div>
      )}

      {/* Sample Benchmark Grid */}
      <section>
        <div className="section-head">
          <h2 className="section-title">Benchmarks</h2>
          <span className="xs dim mono">{samples.length} filings</span>
        </div>
        <div className="sample-grid">
          {samples.map((s) => (
            <button
              key={s.sample_id}
              type="button"
              className="sample-card"
              onClick={() => onRunSample(s.sample_id)}
            >
              <div className="row-between">
                <span className="badge mono">
                  {s.market} · {s.currency}
                </span>
                <span className="xs dim mono">{s.ticker}</span>
              </div>
              <div className="sample-card-title">{s.title}</div>
              <div className="xs dim">{s.period}</div>
              <p className="sample-card-desc">{s.description}</p>
              <div className="row-between" style={{ paddingTop: 6, borderTop: '1px solid var(--line)' }}>
                <span className="xs dim">{s.badge}</span>
                <ArrowRight size={14} />
              </div>
            </button>
          ))}
        </div>
      </section>

      {/* Upload + SEC Lookup Split */}
      <section className="input-split">
        <form className="surface stack-md" onSubmit={handleSubmitUpload}>
          <div className="section-head" style={{ marginBottom: 0 }}>
            <h2 className="section-title">
              <Upload size={14} /> Upload Filing
            </h2>
          </div>

          <div className="stack-sm">
            <div className="file-slot">
              <div>
                <div className="small" style={{ fontWeight: 600 }}>Current filing *</div>
                <div className="xs dim">PDF or TXT</div>
              </div>
              <input
                type="file"
                accept=".pdf,.txt,.md"
                onChange={(e) => setFilingFile(e.target.files?.[0] || null)}
              />
            </div>

            <div className="file-slot">
              <div>
                <div className="small" style={{ fontWeight: 600 }}>Prior filing</div>
                <div className="xs dim">Optional · promise audit</div>
              </div>
              <input
                type="file"
                accept=".pdf,.txt,.md"
                onChange={(e) => setPriorFile(e.target.files?.[0] || null)}
              />
            </div>

            <div className="file-slot">
              <div>
                <div className="small" style={{ fontWeight: 600 }}>Call audio</div>
                <div className="xs dim">Optional · intra-speaker baseline</div>
              </div>
              <input
                type="file"
                accept="audio/*"
                onChange={(e) => setAudioFile(e.target.files?.[0] || null)}
              />
            </div>
          </div>

          <div className="meta-row-2">
            <input
              className="input mono"
              placeholder="Ticker (optional)"
              value={ticker}
              onChange={(e) => setTicker(e.target.value)}
            />
            <select
              className="select"
              value={market}
              onChange={(e) => setMarket(e.target.value)}
            >
              <option value="">Auto market</option>
              <option value="US">US (USD)</option>
              <option value="IN">IN (INR)</option>
            </select>
          </div>

          <button type="submit" className="btn btn-primary btn-block" disabled={!filingFile}>
            Analyze Filing
          </button>
        </form>

        <div className="surface stack-md">
          <div className="section-head" style={{ marginBottom: 0 }}>
            <h2 className="section-title">
              <Search size={14} /> Filing Lookup
            </h2>
          </div>

          <form onSubmit={handleLookup} className="lookup-bar">
            <input
              className="input mono"
              placeholder="MSFT, AAPL, TCS.NS"
              value={lookupInput}
              onChange={(e) => setLookupInput(e.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={lookupLoading}>
              {lookupLoading ? 'Loading' : 'Lookup'}
            </button>
          </form>

          <div className="row">
            {['MSFT', 'AAPL', 'NVDA', 'TSLA', 'TCS.NS', 'INFY.NS'].map((sym) => (
              <button
                key={sym}
                type="button"
                className="btn btn-sm mono"
                onClick={() => setLookupInput(sym)}
              >
                {sym}
              </button>
            ))}
          </div>

          {lookupErr && <div className="banner banner-risk">{lookupErr}</div>}

          {lookupResult && (
            <div className="stack-sm">
              <div className="row-between">
                <strong className="small">{lookupResult.company_name || lookupResult.ticker}</strong>
                <span className="badge mono">{lookupResult.market}</span>
              </div>
              <div className="xs muted">{lookupResult.note}</div>

              {lookupResult.latest_filings?.length > 0 && (
                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Form</th>
                        <th>Date</th>
                        <th>Scope</th>
                        <th className="num">Run</th>
                      </tr>
                    </thead>
                    <tbody>
                      {lookupResult.latest_filings.map((f) => (
                        <tr key={f.accession}>
                          <td className="mono">
                            <a href={f.url} target="_blank" rel="noreferrer" className="row" style={{ gap: 4 }}>
                              <strong>{f.form}</strong>
                              <ExternalLink size={11} />
                            </a>
                          </td>
                          <td className="mono xs muted">{f.filing_date}</td>
                          <td>
                            <span className={`badge ${f.has_financials ? 'badge-good' : ''}`}>
                              {f.label || (f.has_financials ? 'Financials' : 'Event')}
                            </span>
                          </td>
                          <td className="num">
                            {onRunSecUrl && (
                              <button
                                type="button"
                                className="btn btn-sm"
                                onClick={() =>
                                  onRunSecUrl({
                                    url: f.url,
                                    ticker: lookupResult.ticker,
                                    enable_search: enableSearch,
                                  })
                                }
                              >
                                Analyze
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
