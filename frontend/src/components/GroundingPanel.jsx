import { Globe, ExternalLink, Info, Search } from 'lucide-react';

export default function GroundingPanel({ grounding, simpleMode }) {
  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 12 }}>
        <h3 className="section-title" style={{ margin: 0 }}>
          <Globe size={16} color="#22d3ee" />
          Google Search Grounding &amp; Peer Verification
        </h3>
        <span className={`tag ${grounding.enabled ? 'tag-green' : 'tag-neutral'}`}>
          {grounding.enabled ? 'Live Grounded' : 'Skipped / Offline'}
        </span>
      </div>

      <p className="small" style={{ margin: '0 0 14px', lineHeight: 1.65, color: '#e2e8f0' }}>
        {simpleMode ? grounding.summary_simple : grounding.summary_analyst}
      </p>

      {grounding.peer_signals?.length > 0 && (
        <div className="card-subtle" style={{ marginBottom: 14 }}>
          <div className="xs" style={{ fontWeight: 700, color: '#a5b4fc', marginBottom: 6 }}>
            Peer &amp; Sector Signals
          </div>
          <ul className="small muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.6 }}>
            {grounding.peer_signals.map((sig, i) => (
              <li key={i}>{sig}</li>
            ))}
          </ul>
        </div>
      )}

      {grounding.queries_used?.length > 0 && (
        <div style={{ marginBottom: 14 }}>
          <div className="xs dim" style={{ marginBottom: 6, display: 'flex', alignItems: 'center', gap: 5 }}>
            <Search size={12} /> Search Queries Gemini Executed
          </div>
          <div className="row">
            {grounding.queries_used.map((q, i) => (
              <span key={i} className="tag tag-neutral mono">{q}</span>
            ))}
          </div>
        </div>
      )}

      {grounding.sources?.length > 0 && (
        <div>
          <div className="xs dim" style={{ marginBottom: 8 }}>Verified Web Sources</div>
          <div style={{ display: 'grid', gap: 8 }}>
            {grounding.sources.map((s, i) => (
              <a
                key={i}
                href={s.url}
                target="_blank"
                rel="noreferrer"
                className="card-subtle row"
                style={{ justifyContent: 'space-between', padding: '9px 12px' }}
              >
                <span className="small" style={{ color: '#e2e8f0' }}>{s.title}</span>
                <ExternalLink size={13} color="#22d3ee" />
              </a>
            ))}
          </div>
        </div>
      )}

      {grounding.limitation_note && (
        <div className="xs dim" style={{ marginTop: 14, display: 'flex', alignItems: 'center', gap: 6 }}>
          <Info size={12} /> {grounding.limitation_note}
        </div>
      )}
    </div>
  );
}
