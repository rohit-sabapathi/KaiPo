import { Activity, GitCompare, PieChart, RotateCcw } from 'lucide-react';
import KaiPoLogo from './ui/KaiPoLogo.jsx';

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
    <header className="site-header no-print">
      <div className="header-inner">
        <button type="button" className="brand" onClick={onReset}>
          <KaiPoLogo size={30} />
          <span>
            <span className="brand-name">Kai Po</span>
            <span className="brand-sub">Earnings Forensics</span>
          </span>
        </button>

        <div className="header-actions">
          <div className="segmented" role="group" aria-label="Explanation mode">
            <button
              type="button"
              className={`seg-btn ${simpleMode ? 'active' : ''}`}
              onClick={() => setSimpleMode(true)}
            >
              Simple
            </button>
            <button
              type="button"
              className={`seg-btn ${!simpleMode ? 'active' : ''}`}
              onClick={() => setSimpleMode(false)}
            >
              Analyst
            </button>
          </div>

          <button
            type="button"
            className={`btn btn-sm ${page === 'allocator' ? 'btn-primary' : ''}`}
            onClick={onOpenAllocator}
          >
            <PieChart size={13} />
            Allocator
          </button>

          <button type="button" className="btn btn-sm" onClick={onOpenHistory}>
            <GitCompare size={13} />
            Compare{historyCount > 0 ? ` (${historyCount})` : ''}
          </button>

          <button type="button" className="btn btn-sm" onClick={onOpenTrace}>
            <Activity size={13} />
            Trace{traceCount > 0 ? ` (${traceCount})` : ''}
          </button>

          {(hasAnalysis || page === 'allocator') && (
            <button type="button" className="btn btn-sm btn-ghost" onClick={onReset}>
              <RotateCcw size={13} />
              New
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
