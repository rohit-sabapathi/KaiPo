import { useState } from 'react';
import { GitCompare, Trash2, X } from 'lucide-react';

function getMetricDelta(item, key) {
  const found = (item.metrics || []).find((m) => m.key === key);
  if (!found || found.delta_pct === null || found.delta_pct === undefined) return 'N/A';
  const suffix = found.unit === '%' || found.key.endsWith('_pct') ? ' pp' : '%';
  return `${found.delta_pct > 0 ? '+' : ''}${found.delta_pct.toFixed(1)}${suffix}`;
}

function getCheckCount(item, severity) {
  return (item.flags || []).filter((f) => f.severity === severity).length;
}

export default function HistoryCompare({ history, onSelect, onClear, onClose }) {
  const [leftId, setLeftId] = useState(history[0]?.analysis_id || '');
  const [rightId, setRightId] = useState(history[1]?.analysis_id || '');

  const left = history.find((h) => h.analysis_id === leftId);
  const right = history.find((h) => h.analysis_id === rightId);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" style={{ width: 'min(640px, 100vw)' }} onClick={(e) => e.stopPropagation()}>
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div className="row">
            <GitCompare size={18} color="#a5b4fc" />
            <strong style={{ fontSize: '1rem' }}>History &amp; Compare Two Companies</strong>
          </div>
          <div className="row">
            {history.length > 0 && (
              <button type="button" className="btn btn-sm btn-ghost" onClick={onClear} title="Clear history">
                <Trash2 size={14} /> Clear
              </button>
            )}
            <button type="button" className="btn btn-sm btn-ghost" onClick={onClose}>
              <X size={16} />
            </button>
          </div>
        </div>

        {history.length === 0 ? (
          <div className="card-subtle small muted">
            Analyze 1 or more filings (e.g., a US company and an Indian company) to save them here
            and compare them side-by-side.
          </div>
        ) : (
          <>
            <div style={{ display: 'grid', gap: 8 }}>
              <div className="xs dim">Recent Runs ({history.length}) — Click to Reopen</div>
              {history.map((item) => (
                <button
                  key={item.analysis_id}
                  type="button"
                  className="card-subtle row"
                  style={{
                    justifyContent: 'space-between',
                    cursor: 'pointer',
                    textAlign: 'left',
                    width: '100%',
                  }}
                  onClick={() => {
                    onSelect(item);
                    onClose();
                  }}
                >
                  <div>
                    <div className="small" style={{ fontWeight: 700, color: '#f1f5f9' }}>
                      {item.company_name} <span className="mono xs muted">({item.ticker})</span>
                    </div>
                    <div className="xs dim">
                      {item.market === 'IN' ? '🇮🇳 INDIA' : '🇺🇸 US'} · {item.period} · {item.verdict_label}
                    </div>
                  </div>
                  <span
                    className={`tag mono ${
                      item.kaipo_score >= 75
                        ? 'tag-green'
                        : item.kaipo_score >= 50
                          ? 'tag-amber'
                          : 'tag-red'
                    }`}
                  >
                    {item.kaipo_score}/100
                  </span>
                </button>
              ))}
            </div>

            {history.length >= 2 && (
              <div className="card-subtle" style={{ marginTop: 8 }}>
                <div className="small" style={{ fontWeight: 700, marginBottom: 10, color: '#c7d2fe' }}>
                  Side-by-Side Comparison
                </div>
                <div className="row" style={{ flexWrap: 'nowrap', marginBottom: 12 }}>
                  <select className="input xs" value={leftId} onChange={(e) => setLeftId(e.target.value)}>
                    {history.map((h) => (
                      <option key={h.analysis_id} value={h.analysis_id}>
                        {h.ticker} ({h.market}) — {h.period}
                      </option>
                    ))}
                  </select>
                  <span className="xs dim">vs</span>
                  <select className="input xs" value={rightId} onChange={(e) => setRightId(e.target.value)}>
                    {history.map((h) => (
                      <option key={h.analysis_id} value={h.analysis_id}>
                        {h.ticker} ({h.market}) — {h.period}
                      </option>
                    ))}
                  </select>
                </div>

                {left && right && (
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--text-dim)' }}>
                        <th style={{ textAlign: 'left', padding: '6px 4px' }}>Metric</th>
                        <th style={{ textAlign: 'right', padding: '6px 4px' }}>{left.ticker}</th>
                        <th style={{ textAlign: 'right', padding: '6px 4px' }}>{right.ticker}</th>
                      </tr>
                    </thead>
                    <tbody className="mono">
                      {[
                        ['KaiPo Score', `${left.kaipo_score}/100`, `${right.kaipo_score}/100`],
                        ['Verdict', left.verdict_label, right.verdict_label],
                        ['Market', left.market, right.market],
                        ['Revenue Δ', getMetricDelta(left, 'revenue'), getMetricDelta(right, 'revenue')],
                        ['Gross Margin Δ', getMetricDelta(left, 'gross_margin_pct'), getMetricDelta(right, 'gross_margin_pct')],
                        ['Inventory Δ', getMetricDelta(left, 'inventory'), getMetricDelta(right, 'inventory')],
                        ['Debt Δ', getMetricDelta(left, 'total_debt'), getMetricDelta(right, 'total_debt')],
                        ['Red Flags', getCheckCount(left, 'red'), getCheckCount(right, 'red')],
                        ['Amber Flags', getCheckCount(left, 'amber'), getCheckCount(right, 'amber')],
                        [
                          'Hedging Score',
                          left.hedging_scorecard ? `${left.hedging_scorecard.overall_hedging_score}/100` : 'N/A',
                          right.hedging_scorecard ? `${right.hedging_scorecard.overall_hedging_score}/100` : 'N/A',
                        ],
                      ].map(([label, lv, rv]) => (
                        <tr key={label} style={{ borderBottom: '1px solid rgba(148,163,184,0.08)' }}>
                          <td style={{ padding: '7px 4px', color: 'var(--text-muted)', fontFamily: 'var(--font-sans)' }}>
                            {label}
                          </td>
                          <td style={{ textAlign: 'right', padding: '7px 4px', color: '#f1f5f9' }}>{lv}</td>
                          <td style={{ textAlign: 'right', padding: '7px 4px', color: '#f1f5f9' }}>{rv}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            )}
          </>
        )}
      </aside>
    </div>
  );
}
