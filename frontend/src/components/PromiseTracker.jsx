import { History, CheckCircle2, XCircle, AlertCircle, HelpCircle } from 'lucide-react';

const STATUS_META = {
  kept: { label: 'KEPT', cls: 'tag-green', Icon: CheckCircle2 },
  missed: { label: 'MISSED', cls: 'tag-red', Icon: XCircle },
  dropped: { label: 'QUIETLY DROPPED', cls: 'tag-red', Icon: XCircle },
  partial: { label: 'PARTIAL', cls: 'tag-amber', Icon: AlertCircle },
  unverifiable: { label: 'UNVERIFIABLE', cls: 'tag-neutral', Icon: HelpCircle },
};

export default function PromiseTracker({ items, simpleMode }) {
  if (!items || items.length === 0) {
    return (
      <div className="card">
        <h3 className="section-title">
          <History size={16} color="#f59e0b" /> Promise Tracker
        </h3>
        <p className="small muted">
          No prior-quarter promises were detected in this filing. Upload a previous quarter PDF in
          the optional slot on the home screen to audit management follow-through across quarters.
        </p>
      </div>
    );
  }

  return (
    <div className="card">
      <h3 className="section-title">
        <History size={16} color="#f59e0b" />
        Did Management Keep Their Word? ({items.length} Checked)
      </h3>
      <div style={{ display: 'grid', gap: 12 }}>
        {items.map((item, idx) => {
          const meta = STATUS_META[item.status] || STATUS_META.unverifiable;
          const Icon = meta.Icon;
          return (
            <div key={idx} className="card-subtle">
              <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
                <span className={`tag ${meta.cls}`}>
                  <Icon size={12} /> {meta.label}
                </span>
                <span className="mono xs dim">{item.source_quarter} · {item.citation}</span>
              </div>
              <div style={{ fontWeight: 700, fontSize: '0.92rem', marginBottom: 5 }}>
                &ldquo;{item.promise}&rdquo;
              </div>
              <p className="small muted" style={{ margin: 0, lineHeight: 1.55 }}>
                {simpleMode ? item.simple_explanation : item.evidence}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
