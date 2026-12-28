import { X, Cpu, Clock, CheckCircle2, Zap, AlertTriangle, SkipForward } from 'lucide-react';

const STATUS_BADGE = {
  ok: { cls: 'tag-green', label: 'OK', Icon: CheckCircle2 },
  cached: { cls: 'tag-indigo', label: 'CACHED', Icon: Zap },
  fallback: { cls: 'tag-amber', label: 'FALLBACK', Icon: AlertTriangle },
  skipped: { cls: 'tag-neutral', label: 'SKIPPED', Icon: SkipForward },
  error: { cls: 'tag-red', label: 'ERROR', Icon: AlertTriangle },
};

export default function PipelineDrawer({ open, onClose, trace }) {
  if (!open) return null;
  const totalMs = trace.reduce((sum, s) => sum + (s.latency_ms || 0), 0);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" onClick={(e) => e.stopPropagation()}>
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div className="row">
            <Cpu size={18} color="#22d3ee" />
            <strong style={{ fontSize: '1rem' }}>Gemini Pipeline Inspector</strong>
          </div>
          <button className="btn btn-sm btn-ghost" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        <p className="xs muted" style={{ margin: 0, lineHeight: 1.5 }}>
          Live telemetry of every Gemini API tool, model routing decision, fallback, and
          deterministic Python verification pass run in this session.
        </p>

        <div className="card-subtle row" style={{ justifyContent: 'space-between' }}>
          <div>
            <div className="xs dim">Total Steps Logged</div>
            <strong className="mono">{trace.length}</strong>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="xs dim">Cumulative Latency</div>
            <strong className="mono" style={{ color: '#22d3ee' }}>
              {(totalMs / 1000).toFixed(2)}s ({totalMs} ms)
            </strong>
          </div>
        </div>

        {trace.length === 0 ? (
          <div className="card-subtle small muted">
            Run any benchmark demo or upload a filing to inspect the live Gemini tool trace.
          </div>
        ) : (
          <div style={{ display: 'grid', gap: 10 }}>
            {trace.map((step, idx) => {
              const meta = STATUS_BADGE[step.status] || STATUS_BADGE.ok;
              const Icon = meta.Icon;
              return (
                <div key={idx} className="trace-card">
                  <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
                    <span className="small" style={{ fontWeight: 700 }}>{step.step}</span>
                    <span className={`tag ${meta.cls}`}>
                      <Icon size={11} /> {meta.label}
                    </span>
                  </div>
                  <div className="row xs" style={{ marginBottom: 6 }}>
                    <span className="tag tag-neutral mono">{step.model}</span>
                    <span className="tag tag-indigo">{step.tool}</span>
                  </div>
                  <p className="xs muted" style={{ margin: '0 0 8px', lineHeight: 1.5 }}>
                    {step.detail}
                  </p>
                  <div className="row xs dim mono" style={{ justifyContent: 'space-between' }}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                      <Clock size={11} /> {step.latency_ms} ms
                    </span>
                    {(step.tokens_in || step.tokens_out) && (
                      <span>
                        in: {step.tokens_in ?? '—'} · out: {step.tokens_out ?? '—'} tok
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </aside>
    </div>
  );
}
