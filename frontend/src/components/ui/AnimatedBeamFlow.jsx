import { motion } from 'framer-motion';
import {
  FileText,
  Mic,
  Database,
  Calculator,
  Scale,
  PieChart,
  Cpu,
} from 'lucide-react';
import KaiPoLogo from './KaiPoLogo.jsx';

const INPUTS = [
  { id: 'sec', label: 'SEC 10-Q / 10-K', sub: 'US GAAP · EDGAR', Icon: FileText },
  { id: 'nse', label: 'NSE / BSE PDF', sub: 'Ind-AS · INR Cr', Icon: Database },
  { id: 'aud', label: 'Earnings Call Audio', sub: 'Intra-Speaker Base', Icon: Mic },
];

const OUTPUTS = [
  { id: 'scr', label: 'Health & Honesty', sub: 'Zero-Math Python', Icon: Calculator, tone: 'text-emerald-400' },
  { id: 'dbt', label: 'Bull vs. Bear Voice', sub: 'Multi-Speaker TTS', Icon: Scale, tone: 'text-cyan-400' },
  { id: 'alc', label: 'Portfolio Allocator', sub: 'Capped Weights', Icon: PieChart, tone: 'text-zinc-200' },
];

export default function AnimatedBeamFlow() {
  return (
    <div className="relative rounded-2xl border border-white/10 bg-[#121215] p-5 md:p-6 overflow-hidden">
      <div className="flex items-center justify-between gap-2 pb-4 mb-4 border-b border-white/[0.08]">
        <div className="flex items-center gap-2 text-xs font-mono text-zinc-400">
          <span className="inline-block h-2 w-2 rounded-full bg-emerald-400" />
          AGENT COMMAND PREVIEW · DETERMINISTIC PIPELINE
        </div>
        <div className="flex items-center gap-2 text-[11px] font-mono tabular-nums text-cyan-400">
          <span>rulebook v2026.12.v1</span>
          <span className="text-zinc-600">|</span>
          <span className="text-zinc-400">0 LLM math</span>
        </div>
      </div>

      <div className="relative grid grid-cols-1 md:grid-cols-[1fr_auto_1fr] items-center gap-4 md:gap-6">
        {/* Left: Input Signals */}
        <div className="grid gap-2.5">
          {INPUTS.map(({ id, label, sub, Icon }, idx) => (
            <div
              key={id}
              className="relative flex items-center gap-3 rounded-xl border border-white/[0.08] bg-zinc-950/80 px-3.5 py-2.5"
            >
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-zinc-900 text-zinc-300">
                <Icon size={15} />
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold text-zinc-100 truncate">{label}</div>
                <div className="text-[11px] font-mono text-zinc-500">{sub}</div>
              </div>
              <motion.span
                aria-hidden="true"
                className="hidden md:block absolute -right-6 top-1/2 h-[2px] w-6 -translate-y-1/2 bg-gradient-to-r from-cyan-500/15 via-cyan-400 to-cyan-500/20"
                animate={{ opacity: [0.35, 1, 0.35] }}
                transition={{ duration: 1.9, repeat: Infinity, delay: idx * 0.32, ease: 'easeInOut' }}
              />
            </div>
          ))}
        </div>

        {/* Center: KaiPo Agent Core */}
        <div className="relative flex flex-col items-center justify-center">
          <motion.div
            initial={{ scale: 0.98 }}
            animate={{ scale: 1 }}
            className="relative flex flex-col items-center rounded-2xl border border-cyan-500/40 bg-[#0d1115] px-5 py-4 text-center shadow-[0_0_0_1px_rgba(6,182,212,0.12),0_0_32px_-8px_rgba(6,182,212,0.32)]"
          >
            <div className="mb-2">
              <KaiPoLogo size={42} />
            </div>
            <div className="text-sm font-bold tracking-tight text-white">KaiPo Engine</div>
            <div className="mt-0.5 text-[11px] font-mono text-cyan-400">Gemini + Python</div>
            <div className="mt-2.5 flex items-center gap-1.5 rounded-full border border-white/10 bg-zinc-950 px-2.5 py-0.5 text-[10px] font-mono tabular-nums text-zinc-400">
              <Cpu size={10} className="text-cyan-400" />
              3-key pool · anti-bias
            </div>
          </motion.div>
        </div>

        {/* Right: Verified Outputs */}
        <div className="grid gap-2.5">
          {OUTPUTS.map(({ id, label, sub, Icon, tone }, idx) => (
            <div
              key={id}
              className="relative flex items-center gap-3 rounded-xl border border-white/[0.08] bg-zinc-950/80 px-3.5 py-2.5"
            >
              <motion.span
                aria-hidden="true"
                className="hidden md:block absolute -left-6 top-1/2 h-[2px] w-6 -translate-y-1/2 bg-gradient-to-r from-cyan-500/20 via-emerald-400 to-emerald-500/20"
                animate={{ opacity: [0.35, 1, 0.35] }}
                transition={{ duration: 1.9, repeat: Infinity, delay: 0.45 + idx * 0.32, ease: 'easeInOut' }}
              />
              <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-zinc-900 ${tone}`}>
                <Icon size={15} />
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold text-zinc-100 truncate">{label}</div>
                <div className="text-[11px] font-mono text-zinc-500">{sub}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Bottom slim telemetry strip */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-white/[0.06] text-[11px] font-mono tabular-nums text-zinc-500">
        <span>SPAN-LEVEL VERBATIM GROUNDING</span>
        <span className="flex items-center gap-3">
          <span className="text-emerald-400">US GAAP</span>
          <span>·</span>
          <span className="text-cyan-400">INDIA IND-AS</span>
          <span>·</span>
          <span className="text-zinc-300">DUAL-LENS FALSIFIERS</span>
        </span>
      </div>
    </div>
  );
}
