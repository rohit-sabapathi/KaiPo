import { ExternalLink } from 'lucide-react';

export default function GroundingPanel({ grounding, simpleMode }) {
  return (
    <section className="surface stack-md">
      <div className="row-between">
        <h2 className="section-title">Web Grounding</h2>
        <span className={`badge ${grounding.enabled ? 'badge-good' : ''}`}>
          {grounding.enabled ? 'Grounded' : 'Unavailable'}
        </span>
      </div>

      <p className="small secondary" style={{ margin: 0 }}>
        {simpleMode ? grounding.summary_simple : grounding.summary_analyst}
      </p>

      {grounding.peer_signals?.length > 0 && (
        <div className="surface-inset">
          <div className="eyebrow" style={{ marginBottom: 6 }}>Peer Signals</div>
          <ul className="xs secondary" style={{ margin: 0, paddingLeft: 18 }}>
            {grounding.peer_signals.map((sig, i) => (
              <li key={i}>{sig}</li>
            ))}
          </ul>
        </div>
      )}

      {grounding.queries_used?.length > 0 && (
        <div className="row">
          {grounding.queries_used.map((q, i) => (
            <span key={i} className="badge mono">{q}</span>
          ))}
        </div>
      )}

      {grounding.sources?.length > 0 && (
        <div className="stack-sm">
          {grounding.sources.map((s, i) => (
            <a
              key={i}
              href={s.url}
              target="_blank"
              rel="noreferrer"
              className="surface-tight row-between"
            >
              <span className="small">{s.title}</span>
              <ExternalLink size={12} />
            </a>
          ))}
        </div>
      )}

      {grounding.limitation_note && <div className="xs dim">{grounding.limitation_note}</div>}
    </section>
  );
}
