import { useState } from 'react';
import { Calculator, CheckCircle2, TrendingUp, TrendingDown, AlertTriangle } from 'lucide-react';

export default function MetricsGrid({ metrics, pythonChecks, simpleMode }) {
  const [openFormula, setOpenFormula] = useState(null);

  const fmtVal = (val, unit) => {
    if (val === null || val === undefined) return 'N/A';
    if (unit === '%') return `${Number(val).toFixed(1)}%`;
    return `${Number(val).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
  };

  return (
    <div>
      {pythonChecks?.length > 0 && (
        <div style={{ marginBottom: 22 }}>
          <h3 className="section-title">
            <Calculator size={16} color="#22d3ee" />
            Python Forensic Math Checks (Deterministic — Zero LLM Math)
          </h3>
          <div className="metrics-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))' }}>
            {pythonChecks.map((c) => {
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
            })}
          </div>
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
            <div key={m.key} className="metric-card">
              <div className="metric-label">
                <span>{m.label}</span>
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
    </div>
  );
}
