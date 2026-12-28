import { Mic, AlertTriangle, MessageSquareWarning } from 'lucide-react';

export default function HedgingScorecard({ scorecard, simpleMode }) {
  if (!scorecard) return null;

  const badgeCls =
    scorecard.overall_hedging_score >= 60
      ? 'tag-red'
      : scorecard.overall_hedging_score >= 30
        ? 'tag-amber'
        : 'tag-green';

  return (
    <div className="card" style={{ marginTop: 22 }}>
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
        <h3 className="section-title" style={{ margin: 0 }}>
          <Mic size={16} color="#f59e0b" />
          Speaker Hedging &amp; Q&amp;A Evasion Scorecard
        </h3>
        <div className="row">
          <span className={`tag ${badgeCls} mono`}>
            {scorecard.overall_hedging_score}/100 · {scorecard.risk_label}
          </span>
          <span className="tag tag-neutral mono">
            {scorecard.total_buzzword_hits} buzzword hits
          </span>
        </div>
      </div>

      <p className="small muted" style={{ margin: '0 0 14px', lineHeight: 1.55 }}>
        {simpleMode ? scorecard.simple_summary : scorecard.analyst_summary}
      </p>

      {scorecard.ceo_cfo_tone_gap && (
        <div className="banner banner-warn" style={{ marginBottom: 14 }}>
          <AlertTriangle size={15} />
          <span>
            <strong>CEO vs. CFO Tone Gap:</strong> {scorecard.ceo_cfo_tone_gap}
          </span>
        </div>
      )}

      {scorecard.speaker_scores?.length > 0 && (
        <div className="metrics-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', marginBottom: 16 }}>
          {scorecard.speaker_scores.map((s) => {
            const barColor =
              s.hedging_score >= 60 ? '#ef4444' : s.hedging_score >= 30 ? '#f59e0b' : '#10b981';
            return (
              <div key={s.speaker} className="card-subtle">
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
                  <strong className="small">{s.speaker}</strong>
                  <span className="mono xs" style={{ color: barColor, fontWeight: 700 }}>
                    {s.hedging_score}/100
                  </span>
                </div>
                <div
                  style={{
                    height: 8,
                    borderRadius: 999,
                    background: 'rgba(148,163,184,0.14)',
                    overflow: 'hidden',
                    marginBottom: 8,
                  }}
                >
                  <div
                    style={{
                      width: `${Math.max(4, s.hedging_score)}%`,
                      height: '100%',
                      background: barColor,
                      transition: 'width 0.5s ease',
                    }}
                  />
                </div>
                <div className="row xs dim mono" style={{ gap: 10, marginBottom: 6 }}>
                  <span>{s.total_claims} quotes</span>
                  <span>{s.bullish_count} bull</span>
                  <span>{s.cautious_count} cautious</span>
                  <span>{s.evasive_count + s.defensive_count} dodge/def</span>
                </div>
                {s.matched_terms?.length > 0 && (
                  <div className="row" style={{ gap: 5 }}>
                    {s.matched_terms.slice(0, 4).map((t) => (
                      <span key={t} className="tag tag-amber" style={{ fontSize: '0.68rem', padding: '2px 7px' }}>
                        &ldquo;{t}&rdquo;
                      </span>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {scorecard.evasive_exchanges?.length > 0 && (
        <div>
          <div className="xs" style={{ fontWeight: 700, color: '#fca5a5', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
            <MessageSquareWarning size={14} /> Flagged Evasive / Defensive Q&amp;A Moments ({scorecard.evasive_exchanges.length})
          </div>
          <div style={{ display: 'grid', gap: 8 }}>
            {scorecard.evasive_exchanges.map((ex, idx) => (
              <div key={idx} className="card-subtle" style={{ borderLeft: '3px solid var(--amber)' }}>
                <div className="row xs" style={{ justifyContent: 'space-between', marginBottom: 4 }}>
                  <span>
                    <strong>{ex.speaker}</strong> · <span className="dim">{ex.location}</span>
                  </span>
                  <span className="tag tag-amber">{ex.tone}</span>
                </div>
                <div className="small" style={{ fontStyle: 'italic', color: '#e2e8f0', marginBottom: 4 }}>
                  &ldquo;{ex.quote}&rdquo;
                </div>
                <div className="xs muted">{ex.reason}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
