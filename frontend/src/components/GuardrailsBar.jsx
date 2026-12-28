import { ShieldAlert, Info } from 'lucide-react';

export default function GuardrailsBar({ limitations, disclaimer, generatedAt, isSample }) {
  return (
    <div className="guardrails">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: '#fde68a', fontWeight: 600 }}>
          <ShieldAlert size={14} /> Output Limitations &amp; Guardrails
        </span>
        <span className="mono xs dim">
          {isSample ? 'DEMO BENCHMARK · ' : 'LIVE UPLOAD · '}
          Generated {new Date(generatedAt).toLocaleString()}
        </span>
      </div>

      {limitations?.length > 0 && (
        <ul style={{ margin: '2px 0', paddingLeft: 18, lineHeight: 1.55 }}>
          {limitations.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      )}

      <div className="xs dim" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
        <Info size={12} /> {disclaimer}
      </div>
    </div>
  );
}
