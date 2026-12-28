export default function GuardrailsBar({ limitations, disclaimer, generatedAt, isSample }) {
  return (
    <footer className="guardrails">
      <div className="row-between">
        <span className="eyebrow">Limitations &amp; Safeguards</span>
        <span className="mono xs dim">
          {isSample ? 'Sample' : 'Upload'} · {new Date(generatedAt).toLocaleDateString()}
        </span>
      </div>

      <div className="row">
        <span className="badge">Zero-Math LLM</span>
        <span className="badge">Dual-Lens Falsifiers</span>
        <span className="badge">Intra-Speaker Baseline</span>
        <span className="badge">Unit-Locked INR / USD</span>
      </div>

      {limitations?.length > 0 && (
        <ul>
          {limitations.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      )}

      <div className="xs dim">{disclaimer}</div>
    </footer>
  );
}
