import { useState } from 'react';

const CHART_KEYS = [
  'revenue',
  'gross_profit',
  'operating_income',
  'net_income',
  'operating_cash_flow',
  'free_cash_flow',
  'inventory',
  'accounts_receivable',
  'total_debt',
  'cash_and_equivalents',
  'deferred_revenue',
  'sbc',
];

function fmtCompact(val) {
  if (val === null || val === undefined) return 'N/A';
  if (Math.abs(val) >= 1000) return `${(val / 1000).toFixed(1)}k`;
  return `${val.toFixed(1)}`;
}

export default function ChartsPanel({ metrics, currency }) {
  const [hovered, setHovered] = useState(null);

  const comparable = (metrics || []).filter(
    (m) =>
      CHART_KEYS.includes(m.key) &&
      m.current_value !== null &&
      m.current_value !== undefined &&
      m.prior_value !== null &&
      m.prior_value !== undefined &&
      m.unit !== '%'
  );

  const growthItems = comparable.filter((m) => m.delta_pct !== null && m.delta_pct !== undefined);

  if (comparable.length === 0) {
    return (
      <section className="surface">
        <h2 className="section-title">Comparison Charts</h2>
        <p className="small muted" style={{ margin: 0 }}>
          No comparable two-period metrics available.
        </p>
      </section>
    );
  }

  const maxAbs = Math.max(
    1,
    ...comparable.flatMap((m) => [Math.abs(m.current_value || 0), Math.abs(m.prior_value || 0)])
  );
  const maxGrowth = Math.max(10, ...growthItems.map((m) => Math.abs(m.delta_pct || 0)));
  const unitLabel = comparable[0]?.unit || currency || '';

  return (
    <div className="stack-lg">
      <section className="surface stack-md">
        <div className="row-between">
          <h2 className="section-title">Prior vs. Current ({unitLabel})</h2>
          <div className="row xs mono dim">
            <span>Prior (gray)</span>
            <span>·</span>
            <span style={{ color: 'var(--gain-ink)' }}>Gain (green)</span>
            <span>·</span>
            <span style={{ color: 'var(--loss)' }}>Loss (red)</span>
          </div>
        </div>

        <div className="stack-sm">
          {comparable.map((m) => {
            const pWidth = (Math.abs(m.prior_value) / maxAbs) * 100;
            const cWidth = (Math.abs(m.current_value) / maxAbs) * 100;
            const currColor =
              m.current_value < 0 || m.signal === 'negative'
                ? 'var(--loss)'
                : m.signal === 'positive'
                  ? 'var(--gain)'
                  : m.signal === 'warning'
                    ? 'var(--gray-400)'
                    : 'var(--ink)';
            const deltaColor =
              m.signal === 'positive'
                ? 'var(--gain-ink)'
                : m.signal === 'negative' || (m.delta_pct !== null && m.delta_pct < 0)
                  ? 'var(--loss)'
                  : undefined;
            const badgeCls =
              m.signal === 'positive'
                ? 'badge-good'
                : m.signal === 'warning'
                  ? 'badge-warn'
                  : m.signal === 'negative'
                    ? 'badge-risk'
                    : '';

            return (
              <div
                key={m.key}
                className="surface-tight"
                onMouseEnter={() => setHovered(m.key)}
                onMouseLeave={() => setHovered(null)}
              >
                <div className="row-between" style={{ marginBottom: 8 }}>
                  <strong className="small">{m.label}</strong>
                  <div className="row mono xs">
                    <span className="dim">Prior {fmtCompact(m.prior_value)}</span>
                    <strong style={{ color: m.current_value < 0 ? 'var(--loss)' : m.signal === 'positive' ? 'var(--gain-ink)' : undefined }}>
                      Curr {fmtCompact(m.current_value)}
                    </strong>
                    {m.delta_pct !== null && m.delta_pct !== undefined && (
                      <span
                        className={`badge ${badgeCls}`}
                        style={deltaColor ? { color: deltaColor, borderColor: deltaColor, background: '#fff' } : undefined}
                      >
                        {m.delta_pct > 0 ? '+' : ''}
                        {m.delta_pct.toFixed(1)}%
                      </span>
                    )}
                  </div>
                </div>

                <div className="stack-sm" style={{ gap: 5 }}>
                  <div className="row" style={{ flexWrap: 'nowrap' }}>
                    <span className="xs dim" style={{ width: 38 }}>Prior</span>
                    <div className="bar-track">
                      <div className="bar-fill" style={{ width: `${Math.max(2, pWidth)}%`, background: 'var(--gray-300)' }} />
                    </div>
                  </div>
                  <div className="row" style={{ flexWrap: 'nowrap' }}>
                    <span className="xs dim" style={{ width: 38 }}>Curr</span>
                    <div className="bar-track">
                      <div className="bar-fill" style={{ width: `${Math.max(2, cWidth)}%`, background: currColor }} />
                    </div>
                  </div>
                </div>

                {hovered === m.key && m.formula && <div className="formula-box">{m.formula}</div>}
              </div>
            );
          })}
        </div>
      </section>

      {growthItems.length > 0 && (
        <section className="surface stack-md">
          <h2 className="section-title">Period Change (%)</h2>
          <div className="stack-sm">
            {growthItems.map((m) => {
              const pct = m.delta_pct || 0;
              const barPct = Math.min(100, (Math.abs(pct) / maxGrowth) * 100);
              const color =
                m.signal === 'negative' || pct < 0
                  ? 'var(--loss)'
                  : m.signal === 'positive' || pct > 0
                    ? 'var(--gain)'
                    : 'var(--gray-400)';

              return (
                <div key={m.key} className="chart-row-div">
                  <span className="xs secondary" style={{ fontWeight: 600 }}>{m.label}</span>
                  <div className="div-track">
                    <div className="div-left">
                      {pct < 0 && <div style={{ width: `${barPct}%`, height: '100%', background: color }} />}
                    </div>
                    <div className="div-right">
                      {pct >= 0 && <div style={{ width: `${barPct}%`, height: '100%', background: color }} />}
                    </div>
                  </div>
                  <span className="mono xs" style={{ textAlign: 'right', fontWeight: 700, color }}>
                    {pct > 0 ? '+' : ''}
                    {pct.toFixed(1)}%
                  </span>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
