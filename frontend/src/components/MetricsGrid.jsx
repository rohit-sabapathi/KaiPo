import { useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';

export default function MetricsGrid({
  metrics = [],
  unverifiedMetrics = [],
  pythonChecks = [],
  simpleMode,
}) {
  const [openFormula, setOpenFormula] = useState(null);
  const [showUnavailable, setShowUnavailable] = useState(false);

  const fmtVal = (val, unit) => {
    if (val === null || val === undefined) return 'N/A';
    if (unit === '%') return `${Number(val).toFixed(1)}%`;
    return `${Number(val).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
  };

  const activeChecks = pythonChecks.filter((c) => ['red', 'amber', 'green'].includes(c.severity));
  const inactiveChecks = pythonChecks.filter((c) => !['red', 'amber', 'green'].includes(c.severity));

  const renderCheck = (c) => {
    const tone =
      c.severity === 'green'
        ? { cls: 'check-good', badge: 'badge-good', label: 'Good' }
        : c.severity === 'amber'
          ? { cls: 'check-warn', badge: 'badge-warn', label: 'Watch' }
          : c.severity === 'red'
            ? { cls: 'check-risk', badge: 'badge-risk', label: 'Risk' }
            : { cls: '', badge: '', label: c.severity.replace('_', ' ') };

    return (
      <div key={c.check_id} className={`check-card ${tone.cls}`}>
        <div className="row-between" style={{ marginBottom: 6 }}>
          <span className={`badge ${tone.badge}`}>{tone.label}</span>
          {c.weight > 0 && <span className="xs dim mono">w={c.weight}</span>}
        </div>
        <div className="small" style={{ fontWeight: 700 }}>{c.title}</div>
        <div className="mono xs secondary" style={{ margin: '4px 0' }}>{c.metric_summary}</div>
        <p className="xs muted" style={{ margin: '4px 0 6px' }}>
          {simpleMode ? c.simple_note : c.analyst_note}
        </p>
        {c.formula && c.formula !== 'N/A' && <div className="formula-box">{c.formula}</div>}
      </div>
    );
  };

  return (
    <div className="stack-lg">
      {pythonChecks.length > 0 && (
        <section>
          <div className="section-head">
            <h2 className="section-title">
              Forensic Checks ({activeChecks.length} scored)
            </h2>
            {inactiveChecks.length > 0 && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setShowUnavailable((v) => !v)}
              >
                {showUnavailable ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                {showUnavailable ? 'Hide' : 'Show'} N/A ({inactiveChecks.length})
              </button>
            )}
          </div>

          {activeChecks.length > 0 ? (
            <div className="checks-grid">{activeChecks.map(renderCheck)}</div>
          ) : (
            <div className="banner banner-warn">
              No quantitative checks could run on this filing.
            </div>
          )}

          {(showUnavailable || activeChecks.length === 0) && inactiveChecks.length > 0 && (
            <div className="checks-grid" style={{ marginTop: 12 }}>
              {inactiveChecks.map(renderCheck)}
            </div>
          )}
        </section>
      )}

      <section>
        <div className="section-head">
          <h2 className="section-title">Verified Metrics ({metrics.length})</h2>
        </div>

        <div className="metrics-grid">
          {metrics.map((m) => {
            const isOpen = openFormula === `${m.key}-${m.period_months}`;
            const badgeCls =
              m.signal === 'positive'
                ? 'badge-good'
                : m.signal === 'negative'
                  ? 'badge-risk'
                  : m.signal === 'warning'
                    ? 'badge-warn'
                    : '';

            return (
              <div key={`${m.key}-${m.period_months}`} className="metric-card">
                <div className="row-between">
                  <span className="xs muted" style={{ fontWeight: 600 }}>
                    {m.label}
                    {m.period_months && m.period_months !== 3 ? ` (${m.period_months}M)` : ''}
                  </span>
                  {m.delta_pct !== null && m.delta_pct !== undefined && (
                    <span
                      className={`badge mono ${badgeCls}`}
                      style={
                        m.signal === 'positive'
                          ? { color: 'var(--gain-ink)', borderColor: 'var(--gain)', background: '#fff' }
                          : m.signal === 'negative'
                            ? { color: 'var(--loss)', borderColor: 'var(--loss)', background: '#fff' }
                            : undefined
                      }
                    >
                      {m.delta_pct > 0 ? '+' : ''}
                      {m.delta_pct.toFixed(1)}
                      {m.unit === '%' || m.key.endsWith('_pct') ? ' pp' : '%'}
                    </span>
                  )}
                </div>

                <div
                  className="metric-value"
                  style={
                    m.current_value !== null && m.current_value !== undefined && m.current_value < 0
                      ? { color: 'var(--loss)' }
                      : m.signal === 'positive'
                        ? { color: 'var(--gain-ink)' }
                        : undefined
                  }
                >
                  {fmtVal(m.current_value, m.unit)}{' '}
                  {m.unit !== '%' && <span className="xs dim mono">{m.unit}</span>}
                </div>

                <div className="row-between">
                  <span className="xs dim tabular">Prior {fmtVal(m.prior_value, m.unit)}</span>
                  <button
                    type="button"
                    className="btn btn-sm btn-ghost"
                    style={{ padding: '2px 6px' }}
                    onClick={() => setOpenFormula(isOpen ? null : `${m.key}-${m.period_months}`)}
                  >
                    {isOpen ? 'Hide' : 'Formula'}
                  </button>
                </div>

                {isOpen && <div className="formula-box">{m.formula}</div>}
              </div>
            );
          })}
        </div>

        {unverifiedMetrics.length > 0 && (
          <div className="surface-inset" style={{ marginTop: 14 }}>
            <div className="eyebrow" style={{ marginBottom: 6 }}>
              Excluded ({unverifiedMetrics.length}) — failed source verification
            </div>
            <div className="stack-sm">
              {unverifiedMetrics.map((m, idx) => (
                <div key={`${m.key}-${idx}`} className="xs secondary">
                  <strong className="mono">{m.key}</strong>: {m.verification_note}
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
