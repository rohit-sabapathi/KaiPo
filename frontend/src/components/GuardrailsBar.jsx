import { ShieldAlert, ShieldCheck, Info } from 'lucide-react';

const ACTIVE_BIAS_PROTECTIONS = [
  'Zero-Math LLM',
  'Dual-Lens Falsifiers',
  'Intra-Speaker Audio Baseline',
  'Unit-Locked INR/USD',
];

export default function GuardrailsBar({ limitations, disclaimer, generatedAt, isSample }) {
  return (
    <div className="guardrails">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: '#fde68a', fontWeight: 600 }}>
          <ShieldAlert size={14} /> Output Limitations &amp; Anti-Bias Guardrails
        </span>
        <span className="mono xs dim">
          {isSample ? 'DEMO BENCHMARK · ' : 'LIVE UPLOAD · '}
          Generated {new Date(generatedAt).toLocaleString()}
        </span>
      </div>

      <div className="row" style={{ gap: 6, margin: '8px 0 6px', flexWrap: 'wrap' }}>
        {ACTIVE_BIAS_PROTECTIONS.map((label) => (
          <span key={label} className="tag tag-green" style={{ fontSize: '0.72rem' }}>
            <ShieldCheck size={11} /> {label}
          </span>
        ))}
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
