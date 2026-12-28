import { useState } from 'react';
import { Trash2, X } from 'lucide-react';

function getMetricDelta(item, key) {
  const found = (item.metrics || []).find((m) => m.key === key);
  if (!found || found.delta_pct === null || found.delta_pct === undefined) return 'N/A';
  const suffix = found.unit === '%' || found.key.endsWith('_pct') ? ' pp' : '%';
  return `${found.delta_pct > 0 ? '+' : ''}${found.delta_pct.toFixed(1)}${suffix}`;
}

function getFlagCount(item, severity) {
  return (item.flags || []).filter((f) => f.severity === severity).length;
}

export default function HistoryCompare({ history, onSelect, onClear, onClose }) {
  const [leftId, setLeftId] = useState(history[0]?.analysis_id || '');
  const [rightId, setRightId] = useState(history[1]?.analysis_id || '');

  const left = history.find((h) => h.analysis_id === leftId);
  const right = history.find((h) => h.analysis_id === rightId);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer drawer-wide" onClick={(e) => e.stopPropagation()} aria-label="History and compare">
        <div className="row-between">
          <h2 className="section-title">Compare Filings</h2>
          <div className="row">
            {history.length > 0 && (
              <button type="button" className="btn btn-sm btn-ghost" onClick={onClear}>
                <Trash2 size={13} /> Clear
              </button>
            )}
            <button type="button" className="btn btn-sm btn-ghost" onClick={onClose} aria-label="Close">
              <X size={16} />
            </button>
          </div>
        </div>

        {history.length === 0 ? (
          <div className="surface-inset xs muted">No saved runs yet.</div>
        ) : (
          <div className="stack-md">
            <div className="stack-sm">
              <div className="eyebrow">Recent ({history.length})</div>
              {history.map((item) => {
                const scoreCls =
                  item.kaipo_score === null || item.kaipo_score === undefined
                    ? ''
                    : item.kaipo_score >= 75
                      ? 'badge-good'
                      : item.kaipo_score >= 50
                        ? 'badge-warn'
                        : 'badge-risk';
                return (
                  <button
                    key={item.analysis_id}
                    type="button"
                    className="surface-tight row-between"
                    style={{ cursor: 'pointer', textAlign: 'left', width: '100%' }}
                    onClick={() => {
                      onSelect(item);
                      onClose();
                    }}
                  >
                    <div>
                      <div className="small" style={{ fontWeight: 700 }}>
                        {item.company_name}{' '}
                        <span className="mono xs dim">{item.ticker}</span>
                      </div>
                      <div className="xs dim">
                        {item.market} · {item.period} · {item.verdict_label}
                      </div>
                    </div>
                    <span className={`badge mono ${scoreCls}`}>
                      {item.kaipo_score ?? 'N/A'}
                    </span>
                  </button>
                );
              })}
            </div>

            {history.length >= 2 && (
              <div className="surface-inset stack-sm">
                <div className="eyebrow">Side-by-Side</div>
                <div className="meta-row-2" style={{ gridTemplateColumns: '1fr 1fr' }}>
                  <select className="select xs" value={leftId} onChange={(e) => setLeftId(e.target.value)}>
                    {history.map((h) => (
                      <option key={h.analysis_id} value={h.analysis_id}>
                        {h.ticker} ({h.market}) · {h.period}
                      </option>
                    ))}
                  </select>
                  <select className="select xs" value={rightId} onChange={(e) => setRightId(e.target.value)}>
                    {history.map((h) => (
                      <option key={h.analysis_id} value={h.analysis_id}>
                        {h.ticker} ({h.market}) · {h.period}
                      </option>
                    ))}
                  </select>
                </div>

                {left && right && (
                  <div className="table-wrap">
                    <table className="table">
                      <thead>
                        <tr>
                          <th>Metric</th>
                          <th className="num mono">{left.ticker}</th>
                          <th className="num mono">{right.ticker}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {[
                          ['Health Score', left.health_score ?? 'N/A', right.health_score ?? 'N/A'],
                          ['Honesty Score', left.honesty_score ?? 'N/A', right.honesty_score ?? 'N/A'],
                          ['Verdict', left.verdict_label, right.verdict_label],
                          ['Market', left.market, right.market],
                          ['Revenue delta', getMetricDelta(left, 'revenue'), getMetricDelta(right, 'revenue')],
                          ['Gross margin delta', getMetricDelta(left, 'gross_margin_pct'), getMetricDelta(right, 'gross_margin_pct')],
                          ['Inventory delta', getMetricDelta(left, 'inventory'), getMetricDelta(right, 'inventory')],
                          ['Debt delta', getMetricDelta(left, 'total_debt'), getMetricDelta(right, 'total_debt')],
                          ['Risk cards', getFlagCount(left, 'red'), getFlagCount(right, 'red')],
                          ['Watch cards', getFlagCount(left, 'amber'), getFlagCount(right, 'amber')],
                          [
                            'Hedging',
                            left.hedging_scorecard ? left.hedging_scorecard.overall_hedging_score : 'N/A',
                            right.hedging_scorecard ? right.hedging_scorecard.overall_hedging_score : 'N/A',
                          ],
                        ].map(([label, lv, rv]) => (
                          <tr key={label}>
                            <td className="muted">{label}</td>
                            <td className="num mono">{lv}</td>
                            <td className="num mono">{rv}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </aside>
    </div>
  );
}
