import { cn } from '../../lib/cn.js';

const TONE_MAP = {
  green: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400',
  emerald: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400',
  red: 'border-red-500/30 bg-red-500/10 text-red-400',
  crimson: 'border-red-500/30 bg-red-500/10 text-red-400',
  amber: 'border-amber-500/30 bg-amber-500/10 text-amber-400',
  cyan: 'border-cyan-500/30 bg-cyan-500/10 text-cyan-400',
  neutral: 'border-white/10 bg-zinc-900 text-zinc-400',
};

export default function StatusBadge({ tone = 'neutral', className, children, mono = true }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-semibold tracking-wide',
        mono && 'font-mono tabular-nums',
        TONE_MAP[tone] || TONE_MAP.neutral,
        className
      )}
    >
      {children}
    </span>
  );
}
