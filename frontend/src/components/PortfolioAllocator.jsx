import { useState } from 'react';
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileSearch,
  Globe,
  Loader2,
  PieChart,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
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

const BAR_COLORS = ['#10b981', '#06b6d4', '#34d399', '#22d3ee', '#71717a'];

function formatMoney(val, currency) {
  const num = Number(val || 0);
  const symbol = currency === 'INR' ? '₹' : '$';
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
      setError('Enter a valid amount greater than 0.');
      return;
    }
    if (parsedCompanies.length === 0) {
      setError('Enter at least 1 company name or ticker.');
      return;
    }
    if (parsedCompanies.length > 5) {
      setError('Maximum 5 companies per allocation run.');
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
      setError(`Could not open report: ${err.message}`);
    } finally {
      setOpeningId('');
    }
  };

  const allocatedItems = result?.items?.filter((i) => i.status === 'allocated') || [];

  return (
    <div>
      <div className="flex items-center justify-between gap-2 mb-3">
        <span className="pill">
          <PieChart size={12} />
          DETERMINISTIC QUALITY-WEIGHTED ALLOCATOR · ZERO LLM MATH
        </span>
      </div>
      <div className="mb-5">
        <h1 className="text-2xl md:text-3xl font-extrabold tracking-tight text-white m-0">
          Illustrative <span className="text-cyan-400">Forensic</span> Portfolio Allocator
        </h1>
        <p className="mt-1.5 text-sm text-zinc-400 max-w-2xl">
          Enter a budget and up to 5 company names or tickers. KaiPo analyzes each filing through
          the deterministic Health &amp; Honesty pipeline, filters out red flags, and computes a
          capped, rounded simulation weight.
        </p>
      </div>

      <div className="banner banner-warn" style={{ marginBottom: 20 }}>
        <ShieldAlert size={18} style={{ flexShrink: 0 }} />
        <div>
          <strong>Research / Simulation Only — Not Investment Advice:</strong> All allocations are
          purely illustrative outputs derived from deterministic filing scores and diversification
          caps. KaiPo does not provide financial, investment, legal, or trading advice.
        </div>
      </div>

      <form className="card" onSubmit={handleSubmit} style={{ marginBottom: 22 }}>
        <div className="allocator-form-grid">
          <div>
            <label className="xs muted" style={{ display: 'block', marginBottom: 6, fontWeight: 600 }}>
              Simulation Amount
            </label>
            <input
              type="number"
              step="any"
              min="1"
              className="input mono"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="10000"
              disabled={loading}
            />
          </div>

          <div>
            <label className="xs muted" style={{ display: 'block', marginBottom: 6, fontWeight: 600 }}>
              Currency
            </label>
            <select
              className="input"
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
              disabled={loading}
            >
              <option value="USD">USD ($)</option>
              <option value="INR">INR (₹)</option>
            </select>
          </div>

          <div className="allocator-companies-field">
            <label className="xs muted" style={{ display: 'block', marginBottom: 6, fontWeight: 600 }}>
              Companies or Tickers (comma-separated, max 5) — {parsedCompanies.length}/5
            </label>
            <input
              className="input mono"
              value={companiesInput}
              onChange={(e) => setCompaniesInput(e.target.value)}
              placeholder="AAPL, MSFT, NVDA or TCS.NS, INFY.NS"
              disabled={loading}
            />
          </div>
        </div>

        <div className="row" style={{ justifyContent: 'space-between', marginTop: 14, gap: 12 }}>
          <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
            <span className="xs dim">Quick fill:</span>
            {QUICK_FILLS.map((q) => (
              <button
                key={q.label}
                type="button"
                className="btn btn-sm"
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
            <Globe size={14} color="#22d3ee" />
            Web Grounding (context only)
          </label>
        </div>

        <button
          type="submit"
          className="btn btn-primary"
          disabled={loading}
          style={{ width: '100%', justifyContent: 'center', marginTop: 16, padding: '11px 16px' }}
        >
          {loading ? <Loader2 size={15} className="spin" /> : <Sparkles size={15} />}
          {loading
            ? `Analyzing ${parsedCompanies.length} Company Filing(s) Sequentially...`
            : 'Run Forensic Portfolio Allocation'}
        </button>
      </form>

      {error && (
        <div className="banner banner-error" style={{ marginBottom: 18 }}>
          <AlertTriangle size={16} />
          <span>{error}</span>
        </div>
      )}

      {loading && (
        <div className="card loader-box" style={{ marginBottom: 22 }}>
          <Loader2 size={32} color="#6366f1" className="spin" />
          <h3 style={{ margin: '12px 0 6px' }}>Running Sequential Forensic Audits...</h3>
          <p className="small muted" style={{ margin: 0 }}>
            Analyzing {parsedCompanies.join(', ')} one at a time to respect Gemini &amp; SEC EDGAR
            rate limits. Allocation weights will be calculated deterministically in Python.
          </p>
        </div>
      )}

      {!loading && result && (
        <div>
          <div className="card" style={{ marginBottom: 20 }}>
            <div className="row" style={{ justifyContent: 'space-between', marginBottom: 14 }}>
              <h3 className="section-title" style={{ margin: 0 }}>
                <PieChart size={16} color="#a5b4fc" />
                Illustrative Allocation Summary
              </h3>
              <span className="xs dim mono">
                Generated {new Date(result.generated_at).toLocaleString()}
              </span>
            </div>

            <div className="allocator-summary-grid">
              <div className="card-subtle">
                <div className="xs dim">Total Budget</div>
                <div className="allocator-amount">{formatMoney(result.amount, result.currency)}</div>
              </div>
              <div className="card-subtle" style={{ borderColor: 'rgba(16, 185, 129, 0.3)' }}>
                <div className="xs dim">Allocated ({allocatedItems.length} qualified)</div>
                <div className="allocator-amount" style={{ color: '#6ee7b7' }}>
                  {formatMoney(result.total_allocated, result.currency)}
                </div>
              </div>
              <div className="card-subtle" style={{ borderColor: 'rgba(245, 158, 11, 0.3)' }}>
                <div className="xs dim">Unallocated / Cash</div>
                <div className="allocator-amount" style={{ color: result.unallocated_cash > 0 ? '#fcd34d' : '#cbd5e1' }}>
                  {formatMoney(result.unallocated_cash, result.currency)}
                </div>
              </div>
            </div>

            {allocatedItems.length > 0 && (
              <div style={{ marginTop: 14 }}>
                <div className="allocator-bar">
                  {allocatedItems.map((item, idx) => (
                    <div
                      key={`${item.input_name}-${idx}`}
                      style={{
                        width: `${item.allocation_pct}%`,
                        background: BAR_COLORS[idx % BAR_COLORS.length],
                      }}
                      title={`${item.ticker || item.input_name}: ${item.allocation_pct.toFixed(2)}%`}
                    />
                  ))}
                </div>
                <div className="row" style={{ gap: 12, marginTop: 8, flexWrap: 'wrap' }}>
                  {allocatedItems.map((item, idx) => (
                    <span key={`${item.input_name}-leg-${idx}`} className="xs muted" style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                      <span
                        style={{
                          width: 9,
                          height: 9,
                          borderRadius: 3,
                          background: BAR_COLORS[idx % BAR_COLORS.length],
                          display: 'inline-block',
                        }}
                      />
                      <strong className="mono" style={{ color: '#e2e8f0' }}>
                        {item.ticker || item.input_name}
                      </strong>{' '}
                      {item.allocation_pct.toFixed(2)}%
                    </span>
                  ))}
                </div>
              </div>
            )}

            <button
              type="button"
              className="btn btn-sm btn-ghost"
              style={{ marginTop: 12, paddingLeft: 4 }}
              onClick={() => setShowMethodology((v) => !v)}
            >
              {showMethodology ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
              {showMethodology ? 'Hide Deterministic Methodology' : 'Show Deterministic Methodology'}
            </button>

            {showMethodology && (
              <div className="card-subtle xs muted" style={{ marginTop: 8, lineHeight: 1.6 }}>
                {result.methodology}
              </div>
            )}

            <div className="xs dim" style={{ marginTop: 10 }}>
              {result.disclaimer}
            </div>
          </div>

          <div style={{ display: 'grid', gap: 14 }}>
            {result.items.map((item, idx) => {
              const statusCls =
                item.status === 'allocated'
                  ? 'tag-green'
                  : item.status === 'excluded'
                    ? 'tag-amber'
                    : 'tag-red';
              const borderCol =
                item.status === 'allocated'
                  ? 'var(--green)'
                  : item.status === 'excluded'
                    ? 'var(--amber)'
                    : 'var(--red)';

              return (
                <div
                  key={`${item.input_name}-${idx}`}
                  className="card"
                  style={{ borderLeft: `4px solid ${borderCol}` }}
                >
                  <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
                    <div>
                      <div className="row" style={{ gap: 8, marginBottom: 6, flexWrap: 'wrap' }}>
                        <span className={`tag ${statusCls}`}>{item.status.toUpperCase()}</span>
                        {item.market && (
                          <span className={`market-badge ${item.market === 'IN' ? 'market-in' : 'market-us'}`}>
                            {item.market === 'IN' ? '🇮🇳 IN' : '🇺🇸 US'}
                          </span>
                        )}
                        {item.ticker && <span className="tag tag-neutral mono">{item.ticker}</span>}
                        {item.period && <span className="tag tag-neutral">{item.period}</span>}
                        {item.source_mode && <span className="tag tag-indigo mono xs">{item.source_mode}</span>}
                      </div>
                      <h4 style={{ margin: '0 0 6px', fontSize: '1.1rem' }}>
                        {item.resolved_name || item.input_name}
                      </h4>
                      <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                        <span className="tag tag-neutral mono">
                          Health: {item.health_score ?? 'N/A'}
                        </span>
                        <span className="tag tag-neutral mono">
                          Honesty: {item.honesty_score ?? 'N/A'}
                        </span>
                        <span className="tag tag-indigo mono">
                          Quality: {item.quality_score !== null && item.quality_score !== undefined ? item.quality_score.toFixed(2) : 'N/A'}
                        </span>
                        {item.verdict_label && (
                          <span className="tag tag-neutral">{item.verdict_label}</span>
                        )}
                      </div>
                    </div>

                    <div style={{ textAlign: 'right', minWidth: 150 }}>
                      <div
                        className="allocator-amount"
                        style={{
                          color: item.status === 'allocated' ? '#6ee7b7' : '#94a3b8',
                        }}
                      >
                        {formatMoney(item.allocation_amount, result.currency)}
                      </div>
                      <div className="mono small muted">{item.allocation_pct.toFixed(2)}%</div>
                    </div>
                  </div>

                  <p className="small" style={{ margin: '12px 0 10px', lineHeight: 1.55, color: '#e2e8f0' }}>
                    {item.rationale}
                  </p>

                  {item.error && (
                    <div className="banner banner-error" style={{ marginBottom: 10 }}>
                      {item.error}
                    </div>
                  )}

                  {item.key_risks?.length > 0 && (
                    <div className="card-subtle" style={{ marginBottom: 10 }}>
                      <div className="xs" style={{ fontWeight: 700, color: '#fca5a5', marginBottom: 4 }}>
                        Key Watchpoints / Risks
                      </div>
                      <ul className="xs muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.55 }}>
                        {item.key_risks.map((r, rIdx) => (
                          <li key={rIdx}>{r}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {item.grounding_sources?.length > 0 && (
                    <div style={{ marginBottom: 10 }}>
                      <div className="xs dim" style={{ marginBottom: 4 }}>
                        Grounding Sources ({item.grounding_status})
                      </div>
                      <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                        {item.grounding_sources.map((src, sIdx) => (
                          <a
                            key={sIdx}
                            href={src.url}
                            target="_blank"
                            rel="noreferrer"
                            className="tag tag-neutral xs"
                            style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}
                          >
                            {src.title} <ExternalLink size={10} />
                          </a>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
                    <div className="xs dim" style={{ flex: 1 }}>
                      {item.limitations?.length > 0
                        ? `Limitations: ${item.limitations.join(' · ')}`
                        : item.grounding_status
                          ? `Grounding: ${item.grounding_status}`
                          : ''}
                    </div>
                    {item.analysis_id && (
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={openingId === item.analysis_id}
                        onClick={() => handleOpenReport(item.analysis_id)}
                      >
                        {openingId === item.analysis_id ? (
                          <Loader2 size={13} className="spin" />
                        ) : (
                          <FileSearch size={13} color="#a5b4fc" />
                        )}
                        Open full forensic report
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
