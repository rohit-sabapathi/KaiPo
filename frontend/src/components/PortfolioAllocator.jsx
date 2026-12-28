import { useState } from 'react';
import { ChevronDown, ChevronUp, ExternalLink, Loader2 } from 'lucide-react';
import { allocatePortfolio, fetchAnalysis } from '../api.js';

const QUICK_FILLS = [
  { label: 'AAPL, MSFT, NVDA', companies: 'AAPL, MSFT, NVDA', currency: 'USD', amount: '10000' },
  { label: 'TCS.NS, INFY.NS', companies: 'TCS.NS, INFY.NS', currency: 'INR', amount: '100000' },
  {
    label: 'ANTH, APEX, NVCL, VAYUMOT.NS',
    companies: 'ANTH, APEX, NVCL, VAYUMOT.NS',
    currency: 'USD',
    amount: '10000',
  },
];

const BAR_COLORS = ['#0A0A0A', '#EA580C', '#525252', '#8A8680', '#C2410C'];

function formatMoney(val, currency) {
  const num = Number(val || 0);
  const symbol = currency === 'INR' ? 'INR ' : '$';
  const locale = currency === 'INR' ? 'en-IN' : 'en-US';
  return `${symbol}${num.toLocaleString(locale, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export default function PortfolioAllocator({ onOpenAnalysis }) {
  const [amount, setAmount] = useState('10000');
  const [currency, setCurrency] = useState('USD');
  const [companiesInput, setCompaniesInput] = useState('ANTH, APEX, NVCL, VAYUMOT.NS');
  const [enableSearch, setEnableSearch] = useState(false);
  const [loading, setLoading] = useState(false);
  const [openingId, setOpeningId] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [showMethodology, setShowMethodology] = useState(false);

  const parsedCompanies = companiesInput
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const numAmount = Number(amount);
    if (!Number.isFinite(numAmount) || numAmount <= 0) {
      setError('Enter an amount greater than 0.');
      return;
    }
    if (parsedCompanies.length === 0) {
      setError('Enter at least 1 company or ticker.');
      return;
    }
    if (parsedCompanies.length > 5) {
      setError('Maximum 5 companies per run.');
      return;
    }

    setLoading(true);
    try {
      const data = await allocatePortfolio({
        amount: numAmount,
        currency,
        companies: parsedCompanies,
        enable_search: enableSearch,
        use_extraction_cache: true,
      });
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleOpenReport = async (analysisId) => {
    if (!analysisId || !onOpenAnalysis) return;
    setOpeningId(analysisId);
    setError('');
    try {
      const fullAnalysis = await fetchAnalysis(analysisId);
      onOpenAnalysis(fullAnalysis);
    } catch (err) {
      setError(err.message);
    } finally {
      setOpeningId('');
    }
  };

  const allocatedItems = result?.items?.filter((i) => i.status === 'allocated') || [];

  return (
    <div className="stack-lg">
      <section className="hero-grid">
        <div className="hero-main">
          <div className="eyebrow eyebrow-red">Deterministic Simulation · Zero LLM Weights</div>
          <h1 className="hero-title" style={{ fontSize: 'clamp(2rem, 4.2vw, 3.25rem)' }}>
            Portfolio <span className="mark-red">Allocator</span>
          </h1>
          <p className="hero-sub">
            Weighted by Health (60%) and Honesty (40%) with automatic red-flag exclusions and
            diversification caps.
          </p>
        </div>
        <div className="hero-stamp">
          <span className="eyebrow" style={{ color: 'rgba(255,255,255,0.86)' }}>Max Cap</span>
          <div className="hero-stamp-num">40%</div>
          <span className="xs mono" style={{ fontWeight: 700, letterSpacing: '0.08em' }}>
            FOR 3+ ELIGIBLE NAMES
          </span>
        </div>
      </section>

      <div className="banner banner-warn">
        <span>
          <strong>Simulation only — not investment advice.</strong> Outputs are illustrative and
          computed deterministically from historical filings.
        </span>
      </div>

      <form className="surface stack-md" onSubmit={handleSubmit}>
        <div className="allocator-form-grid">
          <div>
            <label className="field-label" htmlFor="alloc-amount">Amount</label>
            <input
              id="alloc-amount"
              type="number"
              step="any"
              min="1"
              className="input mono"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              disabled={loading}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="alloc-currency">Currency</label>
            <select
              id="alloc-currency"
              className="select"
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
              disabled={loading}
            >
              <option value="USD">USD</option>
              <option value="INR">INR</option>
            </select>
          </div>

          <div>
            <label className="field-label" htmlFor="alloc-companies">
              Companies or Tickers ({parsedCompanies.length}/5)
            </label>
            <input
              id="alloc-companies"
              className="input mono"
              value={companiesInput}
              onChange={(e) => setCompaniesInput(e.target.value)}
              placeholder="AAPL, MSFT, NVDA"
              disabled={loading}
            />
          </div>
        </div>

        <div className="row-between">
          <div className="row">
            {QUICK_FILLS.map((q) => (
              <button
                key={q.label}
                type="button"
                className="btn btn-sm mono"
                disabled={loading}
                onClick={() => {
                  setCompaniesInput(q.companies);
                  setCurrency(q.currency);
                  setAmount(q.amount);
                }}
              >
                {q.label}
              </button>
            ))}
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={enableSearch}
              onChange={(e) => setEnableSearch(e.target.checked)}
              disabled={loading}
            />
            Web grounding
          </label>
        </div>

        <button type="submit" className="btn btn-primary btn-block" disabled={loading}>
          {loading ? <Loader2 size={14} className="spin" /> : null}
          {loading ? `Analyzing ${parsedCompanies.length} filings` : 'Run Allocation'}
        </button>
      </form>

      {error && <div className="banner banner-risk">{error}</div>}

      {loading && (
        <section className="surface loader-box">
          <Loader2 size={26} className="spin" />
          <h3 style={{ margin: '12px 0 4px' }}>Running sequential checks</h3>
          <p className="xs muted" style={{ margin: 0 }}>
            {parsedCompanies.join(', ')}
          </p>
        </section>
      )}

      {!loading && result && (
        <div className="stack-lg">
          <section className="surface stack-md">
            <div className="row-between">
              <h2 className="section-title">Summary</h2>
              <span className="xs dim mono">
                {new Date(result.generated_at).toLocaleDateString()}
              </span>
            </div>

            <div className="allocator-summary-grid">
              <div className="surface-tight">
                <div className="eyebrow">Budget</div>
                <div className="allocator-amount">{formatMoney(result.amount, result.currency)}</div>
              </div>
              <div className="surface-tight">
                <div className="eyebrow">Allocated ({allocatedItems.length})</div>
                <div className="allocator-amount" style={{ color: 'var(--gain-ink)' }}>
                  {formatMoney(result.total_allocated, result.currency)}
                </div>
              </div>
              <div className="surface-tight">
                <div className="eyebrow">Unallocated Cash</div>
                <div className="allocator-amount">
                  {formatMoney(result.unallocated_cash, result.currency)}
                </div>
              </div>
            </div>

            {allocatedItems.length > 0 && (
              <div className="stack-sm">
                <div className="ratio-bar">
                  {allocatedItems.map((item, idx) => (
                    <div
                      key={`${item.input_name}-${idx}`}
                      style={{
                        width: `${item.allocation_pct}%`,
                        background: BAR_COLORS[idx % BAR_COLORS.length],
                      }}
                    />
                  ))}
                </div>
                <div className="row" style={{ gap: 14 }}>
                  {allocatedItems.map((item, idx) => (
                    <span key={`${item.input_name}-leg-${idx}`} className="xs mono muted">
                      <span
                        style={{
                          display: 'inline-block',
                          width: 8,
                          height: 8,
                          borderRadius: 2,
                          background: BAR_COLORS[idx % BAR_COLORS.length],
                          marginRight: 5,
                        }}
                      />
                      {item.ticker || item.input_name} {item.allocation_pct.toFixed(2)}%
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div>
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                onClick={() => setShowMethodology((v) => !v)}
              >
                {showMethodology ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                Methodology
              </button>
              {showMethodology && (
                <div className="surface-inset xs muted" style={{ marginTop: 8 }}>
                  {result.methodology}
                </div>
              )}
            </div>

            <div className="xs dim">{result.disclaimer}</div>
          </section>

          <div className="stack-md">
            {result.items.map((item, idx) => {
              const badgeCls =
                item.status === 'allocated'
                  ? 'badge-good'
                  : item.status === 'excluded'
                    ? 'badge-warn'
                    : 'badge-risk';
              const cardBorder =
                item.status === 'allocated'
                  ? 'receipt-good'
                  : item.status === 'excluded'
                    ? 'receipt-warn'
                    : 'receipt-risk';

              return (
                <article key={`${item.input_name}-${idx}`} className={`receipt-card ${cardBorder}`}>
                  <div className="row-between" style={{ alignItems: 'flex-start' }}>
                    <div className="stack-sm">
                      <div className="row">
                        <span className={`badge ${badgeCls}`}>{item.status}</span>
                        {item.market && <span className="badge mono">{item.market}</span>}
                        {item.ticker && <span className="badge mono">{item.ticker}</span>}
                        {item.period && <span className="badge">{item.period}</span>}
                        {item.source_mode && <span className="badge mono">{item.source_mode}</span>}
                      </div>
                      <h3 style={{ margin: 0, fontSize: '1.125rem', fontWeight: 700 }}>
                        {item.resolved_name || item.input_name}
                      </h3>
                      <div className="row">
                        <span className="badge mono">Health {item.health_score ?? 'N/A'}</span>
                        <span className="badge mono">Honesty {item.honesty_score ?? 'N/A'}</span>
                        <span className="badge badge-accent mono">
                          Quality {item.quality_score !== null && item.quality_score !== undefined ? item.quality_score.toFixed(2) : 'N/A'}
                        </span>
                        {item.verdict_label && <span className="badge">{item.verdict_label}</span>}
                      </div>
                    </div>

                    <div style={{ textAlign: 'right' }}>
                      <div
                        className="allocator-amount"
                        style={{
                          color:
                            item.status === 'allocated'
                              ? 'var(--gain-ink)'
                              : item.status === 'error'
                                ? 'var(--loss)'
                                : undefined,
                        }}
                      >
                        {formatMoney(item.allocation_amount, result.currency)}
                      </div>
                      <div className="mono xs muted">{item.allocation_pct.toFixed(2)}%</div>
                    </div>
                  </div>

                  <p className="small secondary" style={{ margin: '12px 0 0' }}>
                    {item.rationale}
                  </p>

                  {item.error && (
                    <div className="banner banner-risk" style={{ marginTop: 10 }}>
                      {item.error}
                    </div>
                  )}

                  {item.key_risks?.length > 0 && (
                    <div className="surface-inset" style={{ marginTop: 12 }}>
                      <div className="eyebrow" style={{ marginBottom: 4 }}>Watchpoints</div>
                      <ul className="xs secondary" style={{ margin: 0, paddingLeft: 18 }}>
                        {item.key_risks.map((r, rIdx) => (
                          <li key={rIdx}>{r}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {item.grounding_sources?.length > 0 && (
                    <div className="row" style={{ marginTop: 10 }}>
                      <span className="eyebrow">Sources ({item.grounding_status})</span>
                      {item.grounding_sources.map((src, sIdx) => (
                        <a
                          key={sIdx}
                          href={src.url}
                          target="_blank"
                          rel="noreferrer"
                          className="badge"
                        >
                          {src.title} <ExternalLink size={10} />
                        </a>
                      ))}
                    </div>
                  )}

                  <div className="row-between" style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--line)' }}>
                    <span className="xs dim">
                      {item.limitations?.join(' · ') || item.grounding_status}
                    </span>
                    {item.analysis_id && (
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={openingId === item.analysis_id}
                        onClick={() => handleOpenReport(item.analysis_id)}
                      >
                        {openingId === item.analysis_id ? (
                          <Loader2 size={12} className="spin" />
                        ) : null}
                        Open full forensic report
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
