import { Activity, RotateCcw, GitCompare, PieChart } from 'lucide-react';
import { cn } from '../lib/cn.js';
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
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#09090B]/90 backdrop-blur-md no-print">
      <div className="mx-auto flex max-w-[1280px] flex-wrap items-center justify-between gap-3 px-6 py-2.5">
        <div
          className="flex cursor-pointer items-center gap-2.5 select-none"
          onClick={onReset}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => e.key === 'Enter' && onReset()}
        >
          <KaiPoLogo size={34} className="shrink-0" />
          <div className="leading-tight">
            <div className="flex items-center gap-2">
              <span className="text-[15px] font-bold tracking-tight text-white">KaiPo</span>
              <span className="rounded border border-white/10 bg-zinc-900 px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                v2.0
              </span>
            </div>
            <span className="block font-mono text-[10px] text-zinc-500">
              US SEC &amp; INDIA IND-AS FORENSICS
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            className="inline-flex rounded-lg border border-white/10 bg-zinc-950 p-0.5"
            title="Switch between plain English and institutional analyst language"
          >
            <button
              type="button"
              onClick={() => setSimpleMode(true)}
              className={cn(
                'rounded-md px-2.5 py-1 text-[11px] font-semibold transition-colors duration-100 cursor-pointer',
                simpleMode ? 'bg-cyan-500/15 text-cyan-300' : 'text-zinc-400 hover:text-zinc-200'
              )}
            >
              Simple
            </button>
            <button
              type="button"
              onClick={() => setSimpleMode(false)}
              className={cn(
                'rounded-md px-2.5 py-1 text-[11px] font-semibold transition-colors duration-100 cursor-pointer',
                !simpleMode ? 'bg-cyan-500/15 text-cyan-300' : 'text-zinc-400 hover:text-zinc-200'
              )}
            >
              Analyst
            </button>
          </div>

          <button
            type="button"
            onClick={onOpenAllocator}
            className={cn(
              'btn btn-sm',
              page === 'allocator' && 'border-cyan-400/60 bg-cyan-500/15 text-cyan-300'
            )}
          >
            <PieChart size={13} className={page === 'allocator' ? 'text-cyan-300' : 'text-emerald-400'} />
            Allocator
          </button>

          <button type="button" className="btn btn-sm" onClick={onOpenHistory}>
            <GitCompare size={13} className="text-zinc-300" />
            Compare
            {historyCount > 0 && (
              <span className="rounded bg-zinc-800 px-1.5 font-mono text-[10px] tabular-nums text-zinc-300">
                {historyCount}
              </span>
            )}
          </button>

          <button type="button" className="btn btn-sm" onClick={onOpenTrace}>
            <Activity size={13} className="text-cyan-400" />
            Trace
            {traceCount > 0 && (
              <span className="rounded bg-cyan-500/15 px-1.5 font-mono text-[10px] tabular-nums text-cyan-300">
                {traceCount}
              </span>
            )}
          </button>

          {(hasAnalysis || page === 'allocator') && (
            <button type="button" className="btn btn-sm btn-ghost" onClick={onReset}>
              <RotateCcw size={13} />
              New Filing
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
