import { X } from 'lucide-react';

const STATUS_CLS = {
  ok: 'badge-good',
  cached: 'badge-accent',
  fallback: 'badge-warn',
  skipped: '',
  error: 'badge-risk',
};

export default function PipelineDrawer({ open, onClose, trace }) {
  if (!open) return null;
  const totalMs = trace.reduce((sum, s) => sum + (s.latency_ms || 0), 0);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" onClick={(e) => e.stopPropagation()} aria-label="Pipeline trace">
        <div className="row-between">
          <h2 className="section-title">Pipeline Trace</h2>
          <button type="button" className="btn btn-sm btn-ghost" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>

        <div className="surface-tight row-between">
          <div>
            <div className="eyebrow">Steps</div>
            <strong className="mono small">{trace.length}</strong>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="eyebrow">Total Latency</div>
            <strong className="mono small">
              {(totalMs / 1000).toFixed(2)}s ({totalMs} ms)
            </strong>
          </div>
        </div>

        {trace.length === 0 ? (
          <div className="surface-inset xs muted">No steps recorded yet.</div>
        ) : (
          <div className="stack-sm">
            {trace.map((step, idx) => (
              <div key={idx} className="surface-tight stack-sm">
                <div className="row-between">
                  <strong className="small">{step.step}</strong>
                  <span className={`badge ${STATUS_CLS[step.status] || ''}`}>
                    {step.status}
                  </span>
                </div>
                <div className="row">
                  <span className="badge mono">{step.model}</span>
                  <span className="badge">{step.tool}</span>
                </div>
                <p className="xs muted" style={{ margin: 0 }}>{step.detail}</p>
                <div className="row-between xs dim mono">
                  <span>{step.latency_ms} ms</span>
                  {(step.tokens_in || step.tokens_out) && (
                    <span>in {step.tokens_in ?? '—'} · out {step.tokens_out ?? '—'}</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </aside>
    </div>
  );
}
