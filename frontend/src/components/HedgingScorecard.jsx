export default function HedgingScorecard({ scorecard, simpleMode }) {
  if (!scorecard) return null;

  const badgeCls =
    scorecard.overall_hedging_score >= 60
      ? 'badge-risk'
      : scorecard.overall_hedging_score >= 30
        ? 'badge-warn'
        : 'badge-good';

  return (
    <section className="surface stack-md">
      <div className="row-between">
        <h2 className="section-title">Speaker Hedging</h2>
        <div className="row">
          <span className={`badge mono ${badgeCls}`}>
            {scorecard.overall_hedging_score}/100 · {scorecard.risk_label}
          </span>
          <span className="badge mono">{scorecard.total_buzzword_hits} hits</span>
        </div>
      </div>

      <p className="small muted" style={{ margin: 0 }}>
        {simpleMode ? scorecard.simple_summary : scorecard.analyst_summary}
      </p>

      {scorecard.ceo_cfo_tone_gap && (
        <div className="banner banner-warn">
          <span><strong>CEO/CFO tone gap:</strong> {scorecard.ceo_cfo_tone_gap}</span>
        </div>
      )}

      {scorecard.speaker_scores?.length > 0 && (
        <div className="metrics-grid">
          {scorecard.speaker_scores.map((s) => {
            const barColor =
              s.hedging_score >= 60
                ? 'var(--red)'
                : s.hedging_score >= 30
                  ? 'var(--gray-400)'
                  : 'var(--ink)';
            return (
              <div key={s.speaker} className="surface-tight stack-sm">
                <div className="row-between">
                  <strong className="small">{s.speaker}</strong>
                  <span className="mono xs" style={{ fontWeight: 700, color: barColor }}>
                    {s.hedging_score}/100
                  </span>
                </div>
                <div className="bar-track">
                  <div
                    className="bar-fill"
                    style={{ width: `${Math.max(4, s.hedging_score)}%`, background: barColor }}
                  />
                </div>
                <div className="row xs dim mono">
                  <span>{s.total_claims} quotes</span>
                  <span>·</span>
                  <span>{s.bullish_count} bull</span>
                  <span>·</span>
                  <span>{s.evasive_count + s.defensive_count} evasive</span>
                </div>
                {s.matched_terms?.length > 0 && (
                  <div className="row">
                    {s.matched_terms.slice(0, 4).map((t) => (
                      <span key={t} className="badge">{t}</span>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {scorecard.evasive_exchanges?.length > 0 && (
        <div className="stack-sm">
          <div className="eyebrow">Flagged Exchanges ({scorecard.evasive_exchanges.length})</div>
          {scorecard.evasive_exchanges.map((ex, idx) => (
            <div key={idx} className="check-card check-warn stack-sm">
              <div className="row-between xs">
                <span><strong>{ex.speaker}</strong> · <span className="dim">{ex.location}</span></span>
                <span className="badge badge-warn">{ex.tone}</span>
              </div>
              <div className="quote-box" style={{ marginTop: 0 }}>&ldquo;{ex.quote}&rdquo;</div>
              <div className="xs muted">{ex.reason}</div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
