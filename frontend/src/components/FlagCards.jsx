import { useState } from 'react';
import { AlertOctagon, AlertTriangle, CheckCircle2, Info, Quote, Scale, ShieldCheck } from 'lucide-react';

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
    <div style={{ marginTop: 26 }}>
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 14 }}>
        <h3 className="section-title" style={{ margin: 0 }}>
          <Quote size={16} color="#a5b4fc" />
          Claim vs. Reality Receipt Cards ({visible.length}/{flags.length})
        </h3>
        <div className="row" style={{ gap: 6 }}>
          {[
            ['all', `All (${counts.all})`, 'tag-indigo'],
            ['red', `Red (${counts.red})`, 'tag-red'],
            ['amber', `Amber (${counts.amber})`, 'tag-amber'],
            ['green', `Green (${counts.green})`, 'tag-green'],
          ].map(([key, label, activeCls]) => (
            <button
              key={key}
              type="button"
              onClick={() => setFilter(key)}
              className={`tag ${filter === key ? activeCls : 'tag-neutral'}`}
              style={{ cursor: 'pointer', background: filter === key ? undefined : 'transparent' }}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="flags-grid">
        {visible.map((f, idx) => {
          const Icon =
            f.severity === 'red'
              ? AlertOctagon
              : f.severity === 'amber'
                ? AlertTriangle
                : CheckCircle2;
          const tagClass =
            f.severity === 'red' ? 'tag-red' : f.severity === 'amber' ? 'tag-amber' : 'tag-green';
          const confLabel = (f.confidence || 'medium').toUpperCase();
          const anchor = f.section_anchor || f.claim_location;

          return (
            <div key={idx} className={`flag-card flag-${f.severity}`}>
              <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
                <div className="row" style={{ gap: 8 }}>
                  <span className={`tag ${tagClass}`}>
                    <Icon size={12} /> {f.severity.toUpperCase()}
                  </span>
                  <span className="tag tag-neutral">{f.category.replace(/_/g, ' ')}</span>
                  {f.metric_id && (
                    <span className="tag tag-indigo mono">ref: {f.metric_id}</span>
                  )}
                </div>
                <span className="xs muted">
                  Confidence: <strong style={{ color: '#e2e8f0' }}>{confLabel}</strong>
                </span>
              </div>

              <div style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 6 }}>{f.title}</div>

              <div className="receipt-compare">
                <div className="receipt-col">
                  <div className="receipt-col-label">
                    What Management Claimed · {anchor}
                  </div>
                  <div style={{ fontStyle: 'italic', color: '#e2e8f0' }}>
                    &ldquo;{f.verbatim_quote || f.claim_quote}&rdquo;
                  </div>
                </div>
                <div className="receipt-col">
                  <div className="receipt-col-label">What The Verified Math Shows</div>
                  <div style={{ color: '#f8fafc', fontWeight: 500 }}>{f.reality_summary}</div>
                  {f.python_formula_used && (
                    <div className="formula-box">{f.python_formula_used}</div>
                  )}
                </div>
              </div>

              <p className="small" style={{ margin: '10px 0 10px', lineHeight: 1.55, color: '#cbd5e1' }}>
                {simpleMode ? f.simple_explanation : f.analyst_explanation}
              </p>

              {(f.falsifier || f.accounting_nuance) && (
                <div
                  style={{
                    display: 'grid',
                    gap: 8,
                    marginBottom: 10,
                    gridTemplateColumns: f.falsifier && f.accounting_nuance ? 'repeat(auto-fit, minmax(220px, 1fr))' : '1fr',
                  }}
                >
                  {f.falsifier && (
                    <div
                      className="xs"
                      style={{
                        padding: '8px 10px',
                        borderRadius: 8,
                        background: 'rgba(16, 185, 129, 0.08)',
                        border: '1px solid rgba(16, 185, 129, 0.25)',
                        color: '#d1fae5',
                        lineHeight: 1.5,
                      }}
                    >
                      <div
                        style={{
                          fontWeight: 700,
                          color: '#6ee7b7',
                          marginBottom: 3,
                          display: 'flex',
                          alignItems: 'center',
                          gap: 5,
                        }}
                      >
                        <ShieldCheck size={12} /> What Could Prove This Wrong
                      </div>
                      {f.falsifier}
                    </div>
                  )}

                  {f.accounting_nuance && (
                    <div
                      className="xs"
                      style={{
                        padding: '8px 10px',
                        borderRadius: 8,
                        background: 'rgba(99, 102, 241, 0.09)',
                        border: '1px solid rgba(99, 102, 241, 0.28)',
                        color: '#e0e7ff',
                        lineHeight: 1.5,
                      }}
                    >
                      <div
                        style={{
                          fontWeight: 700,
                          color: '#a5b4fc',
                          marginBottom: 3,
                          display: 'flex',
                          alignItems: 'center',
                          gap: 5,
                        }}
                      >
                        <Scale size={12} /> Accounting Nuance (Cash vs. Non-Cash)
                      </div>
                      {f.accounting_nuance}
                    </div>
                  )}
                </div>
              )}

              <div className="xs dim" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <Info size={12} />
                <span>Limitation: {f.limitation_note}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
