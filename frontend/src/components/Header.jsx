import { Activity, ShieldCheck, RotateCcw, GitCompare, PieChart } from 'lucide-react';

export default function Header({
  simpleMode,
  setSimpleMode,
  onOpenTrace,
  traceCount,
  onOpenHistory,
  historyCount,
  hasAnalysis,
  onReset,
  page,
  onOpenAllocator,
}) {
  return (
    <header className="header no-print">
      <div className="header-inner">
        <div className="brand" onClick={onReset} role="button" tabIndex={0}>
          <div className="brand-mark">
            <ShieldCheck size={20} />
          </div>
          <div>
            <span className="brand-name">KaiPo</span>
            <span className="brand-sub">US &amp; India Earnings Forensics · Gemini API</span>
          </div>
        </div>

        <div className="header-actions">
          <div className="mode-toggle" title="Switch between plain English and institutional analyst language">
            <button
              className={`mode-btn ${simpleMode ? 'active' : ''}`}
              onClick={() => setSimpleMode(true)}
            >
              Simple (ELI15)
            </button>
            <button
              className={`mode-btn ${!simpleMode ? 'active' : ''}`}
              onClick={() => setSimpleMode(false)}
            >
              Analyst Mode
            </button>
          </div>

          <button
            className={`btn btn-sm ${page === 'allocator' ? 'btn-primary' : ''}`}
            onClick={onOpenAllocator}
          >
            <PieChart size={14} color={page === 'allocator' ? '#ffffff' : '#10b981'} />
            Allocator
          </button>

          <button className="btn btn-sm" onClick={onOpenHistory}>
            <GitCompare size={14} color="#a5b4fc" />
            Compare
            {historyCount > 0 && (
              <span className="tag tag-neutral" style={{ padding: '1px 6px' }}>{historyCount}</span>
            )}
          </button>

          <button className="btn btn-sm" onClick={onOpenTrace}>
            <Activity size={14} color="#22d3ee" />
            Gemini Trace
            {traceCount > 0 && <span className="tag tag-indigo" style={{ padding: '1px 6px' }}>{traceCount}</span>}
          </button>

          {hasAnalysis && (
            <button className="btn btn-sm btn-ghost" onClick={onReset}>
              <RotateCcw size={14} />
              New Filing
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
