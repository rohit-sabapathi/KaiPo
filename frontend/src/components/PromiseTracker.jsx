const STATUS_META = {
  kept: { label: 'Kept', cls: 'badge-good' },
  missed: { label: 'Missed', cls: 'badge-risk' },
  dropped: { label: 'Dropped', cls: 'badge-risk' },
  partial: { label: 'Partial', cls: 'badge-warn' },
  unverifiable: { label: 'Unverifiable', cls: '' },
};

export default function PromiseTracker({ items, simpleMode }) {
  if (!items || items.length === 0) {
    return (
      <section className="surface">
        <h2 className="section-title">Promise Tracker</h2>
        <p className="small muted" style={{ margin: 0 }}>
          No prior promises found. Upload a previous quarter filing to track follow-through.
        </p>
      </section>
    );
  }

  return (
    <section className="surface stack-md">
      <div className="section-head" style={{ marginBottom: 0 }}>
        <h2 className="section-title">Promise Tracker ({items.length})</h2>
      </div>

      <div className="stack-sm">
        {items.map((item, idx) => {
          const meta = STATUS_META[item.status] || STATUS_META.unverifiable;
          return (
            <article key={idx} className="surface-tight stack-sm">
              <div className="row-between">
                <span className={`badge ${meta.cls}`}>{meta.label}</span>
                <span className="mono xs dim">
                  {item.source_quarter} · {item.citation}
                </span>
              </div>
              <div className="small" style={{ fontWeight: 700 }}>&ldquo;{item.promise}&rdquo;</div>
              <p className="xs muted" style={{ margin: 0 }}>
                {simpleMode ? item.simple_explanation : item.evidence}
              </p>
              {item.verbatim_quote && (
                <div className="quote-box">&ldquo;{item.verbatim_quote}&rdquo;</div>
              )}
              {(item.confidence || item.limitation_note) && (
                <div className="row-between xs dim">
                  <span>{item.limitation_note}</span>
                  {item.confidence && (
                    <span className="mono">Confidence {String(item.confidence).toUpperCase()}</span>
                  )}
                </div>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
