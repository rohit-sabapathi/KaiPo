import { useState } from 'react';

export default function FlagCards({ flags, simpleMode }) {
  const [filter, setFilter] = useState('all');

  const counts = {
    all: flags.length,
    red: flags.filter((f) => f.severity === 'red').length,
    amber: flags.filter((f) => f.severity === 'amber').length,
    green: flags.filter((f) => f.severity === 'green').length,
  };

  const visible = filter === 'all' ? flags : flags.filter((f) => f.severity === filter);

  return (
    <section>
      <div className="section-head">
        <h2 className="section-title">Receipt Cards ({visible.length}/{flags.length})</h2>
        <div className="row">
          {[
            ['all', `All (${counts.all})`],
            ['red', `Risk (${counts.red})`],
            ['amber', `Watch (${counts.amber})`],
            ['green', `Good (${counts.green})`],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setFilter(key)}
              className={`badge badge-btn ${filter === key ? 'active' : ''}`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="stack-md">
        {visible.map((f, idx) => {
          const cardCls =
            f.severity === 'green'
              ? 'receipt-good'
              : f.severity === 'amber'
                ? 'receipt-warn'
                : 'receipt-risk';
          const badgeCls =
            f.severity === 'green'
              ? 'badge-good'
              : f.severity === 'amber'
                ? 'badge-warn'
                : 'badge-risk';
          const label =
            f.severity === 'green' ? 'Good' : f.severity === 'amber' ? 'Watch' : 'Risk';
          const conf = (f.confidence || 'medium').toUpperCase();
          const anchor = f.section_anchor || f.claim_location;

          return (
            <article key={idx} className={`receipt-card ${cardCls}`}>
              <div className="row-between" style={{ marginBottom: 8 }}>
                <div className="row">
                  <span className={`badge ${badgeCls}`}>{label}</span>
                  <span className="badge">{f.category.replace(/_/g, ' ')}</span>
                  {f.metric_id && <span className="badge mono">{f.metric_id}</span>}
                </div>
                <span className="xs dim mono">Confidence {conf}</span>
              </div>

              <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700 }}>{f.title}</h3>

              <div className="receipt-split">
                <div className="receipt-pane">
                  <div className="eyebrow" style={{ marginBottom: 6 }}>Claim · {anchor}</div>
                  <div className="small" style={{ fontStyle: 'italic' }}>
                    &ldquo;{f.verbatim_quote || f.claim_quote}&rdquo;
                  </div>
                </div>
                <div className="receipt-pane">
                  <div className="eyebrow" style={{ marginBottom: 6 }}>Verified Math</div>
                  <div className="small" style={{ fontWeight: 600 }}>{f.reality_summary}</div>
                  {f.python_formula_used && (
                    <div className="formula-box">{f.python_formula_used}</div>
                  )}
                </div>
              </div>

              <p className="small secondary" style={{ margin: '12px 0 0' }}>
                {simpleMode ? f.simple_explanation : f.analyst_explanation}
              </p>

              {(f.falsifier || f.accounting_nuance) && (
                <div className="nuance-grid">
                  {f.falsifier && (
                    <div className="nuance-box nuance-good">
                      <div className="eyebrow" style={{ marginBottom: 4 }}>
                        Falsifier
                      </div>
                      {f.falsifier}
                    </div>
                  )}
                  {f.accounting_nuance && (
                    <div className="nuance-box nuance-accent">
                      <div className="eyebrow eyebrow-red" style={{ marginBottom: 4 }}>
                        Accounting Nuance
                      </div>
                      {f.accounting_nuance}
                    </div>
                  )}
                </div>
              )}

              <div className="xs dim" style={{ marginTop: 10 }}>
                Limitation: {f.limitation_note}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
