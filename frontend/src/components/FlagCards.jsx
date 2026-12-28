import { AlertOctagon, AlertTriangle, CheckCircle2, Info, Quote } from 'lucide-react';

export default function FlagCards({ flags, simpleMode }) {
  return (
    <div style={{ marginTop: 26 }}>
      <h3 className="section-title">
        <Quote size={16} color="#a5b4fc" />
        Claim vs. Reality Receipt Cards ({flags.length})
      </h3>
      <div className="flags-grid">
        {flags.map((f, idx) => {
          const Icon =
            f.severity === 'red'
              ? AlertOctagon
              : f.severity === 'amber'
                ? AlertTriangle
                : CheckCircle2;
          const tagClass =
            f.severity === 'red' ? 'tag-red' : f.severity === 'amber' ? 'tag-amber' : 'tag-green';

          return (
            <div key={idx} className={`flag-card flag-${f.severity}`}>
              <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
                <div className="row" style={{ gap: 8 }}>
                  <span className={`tag ${tagClass}`}>
                    <Icon size={12} /> {f.severity.toUpperCase()}
                  </span>
                  <span className="tag tag-neutral">{f.category.replace(/_/g, ' ')}</span>
                </div>
                <span className="xs muted">
                  Confidence: <strong style={{ color: '#e2e8f0' }}>{f.confidence}</strong>
                </span>
              </div>

              <div style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 6 }}>{f.title}</div>

              <div className="receipt-compare">
                <div className="receipt-col">
                  <div className="receipt-col-label">
                    What Management Claimed · {f.claim_location}
                  </div>
                  <div style={{ fontStyle: 'italic', color: '#e2e8f0' }}>
                    &ldquo;{f.claim_quote}&rdquo;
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

              <p className="small" style={{ margin: '10px 0 8px', lineHeight: 1.55, color: '#cbd5e1' }}>
                {simpleMode ? f.simple_explanation : f.analyst_explanation}
              </p>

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
