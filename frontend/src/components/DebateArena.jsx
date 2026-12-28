import { Scale, TrendingUp, TrendingDown, ShieldAlert } from 'lucide-react';

export default function DebateArena({ debate, simpleMode }) {
  const total = Math.max(1, (debate.bull_score || 0) + (debate.bear_score || 0));
  const bullPct = Math.round(((debate.bull_score || 50) / total) * 100);
  const bearPct = 100 - bullPct;

  return (
    <div>
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
          <h3 className="section-title" style={{ margin: 0 }}>
            <Scale size={16} color="#a5b4fc" />
            Grounded Bull vs. Bear Arbiter Verdict
          </h3>
          <div className="row mono xs">
            <span style={{ color: '#6ee7b7' }}>BULL {debate.bull_score}/100</span>
            <span className="dim">vs</span>
            <span style={{ color: '#fca5a5' }}>BEAR {debate.bear_score}/100</span>
          </div>
        </div>

        <div className="debate-bar-wrap">
          <div className="debate-bar">
            <div style={{ width: `${bullPct}%`, background: 'linear-gradient(90deg, #059669, #10b981)' }} />
            <div style={{ width: `${bearPct}%`, background: 'linear-gradient(90deg, #ef4444, #b91c1c)' }} />
          </div>
        </div>

        <p className="small" style={{ margin: 0, lineHeight: 1.6, color: '#e2e8f0' }}>
          {simpleMode ? debate.verdict_simple : debate.verdict_analyst}
        </p>
      </div>

      <div className="debate-grid">
        <div className="card" style={{ borderTop: '3px solid var(--green)' }}>
          <h3 className="section-title" style={{ color: '#6ee7b7' }}>
            <TrendingUp size={16} /> Bull Case (Optimist View)
          </h3>
          <div style={{ display: 'grid', gap: 12 }}>
            {debate.bull_points.map((p, i) => (
              <div key={i} className="card-subtle">
                <div style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 4 }}>{p.headline}</div>
                <p className="small muted" style={{ margin: '0 0 6px', lineHeight: 1.5 }}>
                  {simpleMode ? p.simple_takeaway : p.evidence}
                </p>
                <span className="tag tag-green mono">{p.supporting_metric}</span>
              </div>
            ))}
          </div>

          <div className="card-subtle" style={{ marginTop: 14, borderColor: 'rgba(239,68,68,0.25)' }}>
            <div className="xs" style={{ fontWeight: 700, color: '#fca5a5', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 5 }}>
              <ShieldAlert size={13} /> What Would Prove the Bull Wrong
            </div>
            <ul className="xs muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.6 }}>
              {debate.what_proves_bull_wrong.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>
        </div>

        <div className="card" style={{ borderTop: '3px solid var(--red)' }}>
          <h3 className="section-title" style={{ color: '#fca5a5' }}>
            <TrendingDown size={16} /> Bear Case (Skeptic View)
          </h3>
          <div style={{ display: 'grid', gap: 12 }}>
            {debate.bear_points.map((p, i) => (
              <div key={i} className="card-subtle">
                <div style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 4 }}>{p.headline}</div>
                <p className="small muted" style={{ margin: '0 0 6px', lineHeight: 1.5 }}>
                  {simpleMode ? p.simple_takeaway : p.evidence}
                </p>
                <span className="tag tag-red mono">{p.supporting_metric}</span>
              </div>
            ))}
          </div>

          <div className="card-subtle" style={{ marginTop: 14, borderColor: 'rgba(16,185,129,0.25)' }}>
            <div className="xs" style={{ fontWeight: 700, color: '#6ee7b7', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 5 }}>
              <ShieldAlert size={13} /> What Would Prove the Bear Wrong
            </div>
            <ul className="xs muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.6 }}>
              {debate.what_proves_bear_wrong.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
