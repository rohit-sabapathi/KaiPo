import { useState } from 'react';
import { Calculator, CheckCircle2, TrendingUp, TrendingDown, AlertTriangle, ChevronDown, ChevronUp } from 'lucide-react';

export default function MetricsGrid({ metrics = [], unverifiedMetrics = [], pythonChecks = [], simpleMode }) {
  const [openFormula, setOpenFormula] = useState(null);
  const [showUnavailable, setShowUnavailable] = useState(false);

  const fmtVal = (val, unit) => {
    if (val === null || val === undefined) return 'N/A';
    if (unit === '%') return `${Number(val).toFixed(1)}%`;
    return `${Number(val).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
  };

  const activeChecks = pythonChecks.filter((c) => ['red', 'amber', 'green'].includes(c.severity));
  const inactiveChecks = pythonChecks.filter((c) => !['red', 'amber', 'green'].includes(c.severity));
  const renderCheckCard = (c) => {
    const tagClass =
      c.severity === 'red'
        ? 'tag-red'
        : c.severity === 'amber'
          ? 'tag-amber'
          : c.severity === 'green'
            ? 'tag-green'
            : 'tag-neutral';
    const borderVar =
      c.severity === 'red'
        ? 'var(--red)'
        : c.severity === 'amber'
          ? 'var(--amber)'
          : c.severity === 'green'
            ? 'var(--green)'
            : 'var(--border-strong)';
    return (
      <div key={c.check_id} className="card-subtle" style={{ borderLeft: `3px solid ${borderVar}` }}>
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
          <span className={`tag ${tagClass}`}>{c.severity.replace('_', ' ').toUpperCase()}</span>
          <span className="xs dim" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <CheckCircle2 size={12} color="#10b981" /> {c.weight > 0 ? `w=${c.weight}` : 'Python'}
          </span>
        </div>
        <div style={{ fontWeight: 700, fontSize: '0.88rem' }}>{c.title}</div>
        <div className="mono xs" style={{ color: '#e2e8f0', margin: '4px 0' }}>
          {c.metric_summary}
        </div>
        <p className="xs muted" style={{ margin: '4px 0 8px', lineHeight: 1.5 }}>
          {simpleMode ? c.simple_note : c.analyst_note}
        </p>
        <div className="formula-box">{c.formula}</div>
      </div>
    );
  };

  return (
    <div>
      {pythonChecks?.length > 0 && (
        <div style={{ marginBottom: 22 }}>
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
            <h3 className="section-title" style={{ margin: 0 }}>
              <Calculator size={16} color="#22d3ee" />
              Python Forensic Math Checks ({activeChecks.length} Scored · {inactiveChecks.length} N/A or Missing)
            </h3>
            {inactiveChecks.length > 0 && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setShowUnavailable((v) => !v)}
              >
                {showUnavailable ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                {showUnavailable
                  ? 'Hide N/A & Missing'
                  : `Show ${inactiveChecks.length} N/A / Missing`}
              </button>
            )}
          </div>

          {activeChecks.length > 0 ? (
            <div className="metrics-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))' }}>
              {activeChecks.map(renderCheckCard)}
            </div>
          ) : (
            <div className="banner banner-warn" style={{ marginBottom: 10 }}>
              No quantitative checks could run on this filing (usually a non-financial 8-K or missing statements).
            </div>
          )}

          {(showUnavailable || activeChecks.length === 0) && inactiveChecks.length > 0 && (
            <div
              className="metrics-grid"
              style={{
                gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))',
                marginTop: 12,
                opacity: 0.88,
              }}
            >
              {inactiveChecks.map(renderCheckCard)}
            </div>
          )}
        </div>
      )}

      <h3 className="section-title">
        <CheckCircle2 size={16} color="#10b981" />
        Extracted &amp; Verified Financial Metrics ({metrics.length})
      </h3>
      <div className="metrics-grid">
        {metrics.map((m) => {
          const isOpen = openFormula === m.key;
          const deltaColor =
            m.signal === 'positive'
              ? '#6ee7b7'
              : m.signal === 'negative'
                ? '#fca5a5'
                : m.signal === 'warning'
                  ? '#fcd34d'
                  : '#cbd5e1';

          return (
            <div key={`${m.key}-${m.period_months}`} className="metric-card">
              <div className="metric-label">
                <span>
                  {m.label}{' '}
                  {m.period_months && m.period_months !== 3 && (
                    <span className="xs dim mono">({m.period_months}M)</span>
                  )}
                </span>
                {m.signal === 'positive' && <TrendingUp size={13} color="#10b981" />}
                {m.signal === 'negative' && <TrendingDown size={13} color="#ef4444" />}
                {m.signal === 'warning' && <AlertTriangle size={13} color="#f59e0b" />}
              </div>
              <div className="metric-val">
                {fmtVal(m.current_value, m.unit)}{' '}
                {m.unit !== '%' && <span className="xs muted" style={{ fontWeight: 500 }}>{m.unit}</span>}
              </div>
              <div className="row xs" style={{ justifyContent: 'space-between' }}>
                <span className="dim">Prior: {fmtVal(m.prior_value, m.unit)}</span>
                {m.delta_pct !== null && m.delta_pct !== undefined && (
                  <span className="mono" style={{ color: deltaColor, fontWeight: 600 }}>
                    {m.delta_pct > 0 ? '+' : ''}
                    {m.delta_pct.toFixed(1)}
                    {m.unit === '%' || m.key.endsWith('_pct') ? ' pp' : '%'}
                  </span>
                )}
              </div>
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                style={{ justifyContent: 'space-between', padding: '4px 6px', marginTop: 4 }}
                onClick={() => setOpenFormula(isOpen ? null : m.key)}
              >
                <span className="xs" style={{ color: '#a5b4fc' }}>
                  {isOpen ? 'Hide Formula' : 'Python Formula'}
                </span>
                <span className="xs dim">{m.source_section}</span>
              </button>
              {isOpen && <div className="formula-box">{m.formula}</div>}
            </div>
          );
        })}
      </div>

      {unverifiedMetrics?.length > 0 && (
        <div className="card-subtle" style={{ marginTop: 16, borderColor: 'rgba(245, 158, 11, 0.3)' }}>
          <div className="row" style={{ marginBottom: 8 }}>
            <span className="tag tag-amber">
              <AlertTriangle size={12} /> Excluded From Scoring ({unverifiedMetrics.length})
            </span>
            <span className="xs dim">Failed verbatim source-row or basis check (anti-hallucination guard).</span>
          </div>
          <div style={{ display: 'grid', gap: 6 }}>
            {unverifiedMetrics.map((m, idx) => (
              <div key={`${m.key}-${idx}`} className="xs muted">
                <strong className="mono" style={{ color: '#fde68a' }}>{m.key}</strong>: {m.verification_note}
                {m.source_row ? <span className="dim"> · row: &ldquo;{m.source_row.slice(0, 90)}&rdquo;</span> : null}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
