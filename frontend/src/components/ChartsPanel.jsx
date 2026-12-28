import { useState } from 'react';
import { BarChart3, TrendingUp, AlertTriangle } from 'lucide-react';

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
  const abs = Math.abs(val);
  if (abs >= 1000) return `${(val / 1000).toFixed(1)}k`;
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

  const growthItems = comparable.filter(
    (m) => m.delta_pct !== null && m.delta_pct !== undefined
  );

  if (comparable.length === 0) {
    return (
      <div className="card">
        <h3 className="section-title">
          <BarChart3 size={16} color="#22d3ee" /> Visual Financial Comparison
        </h3>
        <p className="small muted">
          No comparable two-period numeric metrics were available to plot for this filing.
        </p>
      </div>
    );
  }

  const maxAbs = Math.max(
    1,
    ...comparable.flatMap((m) => [Math.abs(m.current_value || 0), Math.abs(m.prior_value || 0)])
  );
  const maxGrowth = Math.max(
    10,
    ...growthItems.map((m) => Math.abs(m.delta_pct || 0))
  );

  const unitLabel = comparable[0]?.unit || currency || '';

  return (
    <div style={{ display: 'grid', gap: 18 }}>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: 14 }}>
          <h3 className="section-title" style={{ margin: 0 }}>
            <BarChart3 size={16} color="#22d3ee" />
            Prior vs. Current Period ({unitLabel})
          </h3>
          <div className="row xs dim">
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span style={{ width: 10, height: 10, borderRadius: 2, background: '#475569' }} /> Prior
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span style={{ width: 10, height: 10, borderRadius: 2, background: '#6366f1' }} /> Current
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <span style={{ width: 10, height: 10, borderRadius: 2, background: '#ef4444' }} /> Negative / Risk
            </span>
          </div>
        </div>

        <div style={{ display: 'grid', gap: 12 }}>
          {comparable.map((m) => {
            const pWidth = (Math.abs(m.prior_value) / maxAbs) * 100;
            const cWidth = (Math.abs(m.current_value) / maxAbs) * 100;
            const currColor =
              m.current_value < 0 || m.signal === 'negative'
                ? '#ef4444'
                : m.signal === 'warning'
                  ? '#f59e0b'
                  : m.signal === 'positive'
                    ? '#10b981'
                    : '#6366f1';
            const isHover = hovered === m.key;

            return (
              <div
                key={m.key}
                className="card-subtle"
                onMouseEnter={() => setHovered(m.key)}
                onMouseLeave={() => setHovered(null)}
                style={{
                  padding: '10px 12px',
                  borderColor: isHover ? 'rgba(99, 102, 241, 0.55)' : 'var(--border)',
                  transition: 'border-color 0.15s ease',
                }}
              >
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
                  <strong className="small">{m.label}</strong>
                  <div className="row mono xs" style={{ gap: 10 }}>
                    <span className="dim">Prior: {fmtCompact(m.prior_value)}</span>
                    <span style={{ color: '#f8fafc', fontWeight: 700 }}>
                      Curr: {fmtCompact(m.current_value)}
                    </span>
                    {m.delta_pct !== null && m.delta_pct !== undefined && (
                      <span
                        className={`tag ${
                          m.signal === 'positive'
                            ? 'tag-green'
                            : m.signal === 'warning'
                              ? 'tag-amber'
                              : m.signal === 'negative'
                                ? 'tag-red'
                                : 'tag-neutral'
                        }`}
                        style={{ padding: '1px 7px' }}
                      >
                        {m.delta_pct > 0 ? '+' : ''}
                        {m.delta_pct.toFixed(1)}%
                      </span>
                    )}
                  </div>
                </div>

                <div style={{ display: 'grid', gap: 4 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span className="xs dim" style={{ width: 42 }}>Prior</span>
                    <div style={{ flex: 1, height: 8, background: 'rgba(148,163,184,0.1)', borderRadius: 999, overflow: 'hidden' }}>
                      <div
                        style={{
                          width: `${Math.max(2, pWidth)}%`,
                          height: '100%',
                          background: '#475569',
                          borderRadius: 999,
                          transition: 'width 0.5s ease',
                        }}
                      />
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span className="xs dim" style={{ width: 42 }}>Curr</span>
                    <div style={{ flex: 1, height: 10, background: 'rgba(148,163,184,0.1)', borderRadius: 999, overflow: 'hidden' }}>
                      <div
                        style={{
                          width: `${Math.max(2, cWidth)}%`,
                          height: '100%',
                          background: currColor,
                          borderRadius: 999,
                          transition: 'width 0.5s ease',
                        }}
                      />
                    </div>
                  </div>
                </div>

                {isHover && m.formula && (
                  <div className="formula-box" style={{ marginTop: 8 }}>
                    {m.formula}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {growthItems.length > 0 && (
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: 12 }}>
            <h3 className="section-title" style={{ margin: 0 }}>
              <TrendingUp size={16} color="#a5b4fc" />
              Growth Rate &amp; Divergence View (% Change)
            </h3>
            <span className="xs dim" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              <AlertTriangle size={12} color="#f59e0b" /> Spot when Inventory/Debt grows faster than Revenue
            </span>
          </div>

          <div style={{ display: 'grid', gap: 10 }}>
            {growthItems.map((m) => {
              const pct = m.delta_pct || 0;
              const barPct = Math.min(100, (Math.abs(pct) / maxGrowth) * 100);
              const isPos = pct >= 0;
              const color =
                m.signal === 'positive'
                  ? '#10b981'
                  : m.signal === 'warning'
                    ? '#f59e0b'
                    : m.signal === 'negative'
                      ? '#ef4444'
                      : isPos
                        ? '#6366f1'
                        : '#ef4444';

              return (
                <div key={m.key} style={{ display: 'grid', gridTemplateColumns: '150px 1fr 70px', alignItems: 'center', gap: 12 }}>
                  <span className="xs" style={{ color: '#cbd5e1', fontWeight: 600 }}>{m.label}</span>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', alignItems: 'center', height: 14, background: 'rgba(148,163,184,0.08)', borderRadius: 6, overflow: 'hidden' }}>
                    <div style={{ display: 'flex', justifyContent: 'flex-end', height: '100%', borderRight: '1px solid rgba(148,163,184,0.35)' }}>
                      {!isPos && (
                        <div style={{ width: `${barPct}%`, height: '100%', background: color, borderRadius: '4px 0 0 4px' }} />
                      )}
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'flex-start', height: '100%' }}>
                      {isPos && (
                        <div style={{ width: `${barPct}%`, height: '100%', background: color, borderRadius: '0 4px 4px 0' }} />
                      )}
                    </div>
                  </div>
                  <span className="mono xs" style={{ textAlign: 'right', color, fontWeight: 700 }}>
                    {pct > 0 ? '+' : ''}{pct.toFixed(1)}%
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
