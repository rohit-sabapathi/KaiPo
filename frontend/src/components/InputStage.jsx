import { useState } from 'react';
import { motion } from 'framer-motion';
import {
  Upload,
  Sparkles,
  Mic,
  FileText,
  History,
  Search,
  ExternalLink,
  ArrowRight,
  ShieldCheck,
  Calculator,
  Scale,
} from 'lucide-react';
import { lookupTicker } from '../api.js';
import DotGrid from './ui/DotGrid.jsx';
import AnimatedBeamFlow from './ui/AnimatedBeamFlow.jsx';
import SpotlightCard from './ui/SpotlightCard.jsx';
import CommandDock from './ui/CommandDock.jsx';
import TickerMarquee from './ui/TickerMarquee.jsx';
import Sparkline from './ui/Sparkline.jsx';
import StatusBadge from './ui/StatusBadge.jsx';
import { FADE_UP } from './ui/motion.js';

export default function InputStage({
  samples,
  enableSearch,
  onRunSample,
  onRunUpload,
  onRunSecUrl,
  health,
}) {
  const [filingFile, setFilingFile] = useState(null);
  const [priorFile, setPriorFile] = useState(null);
  const [audioFile, setAudioFile] = useState(null);
  const [market, setMarket] = useState('');
  const [ticker, setTicker] = useState('');

  const [lookupInput, setLookupInput] = useState('MSFT');
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupResult, setLookupResult] = useState(null);
  const [lookupErr, setLookupErr] = useState('');

  const handleSubmitUpload = (e) => {
    e.preventDefault();
    if (!filingFile) return;
    const fd = new FormData();
    fd.append('filing', filingFile);
    if (priorFile) fd.append('prior_filing', priorFile);
    if (audioFile) fd.append('audio', audioFile);
    fd.append('market', market);
    fd.append('ticker', ticker);
    fd.append('enable_search', String(enableSearch));
    onRunUpload(fd);
  };

  const handleLookup = async (e) => {
    e.preventDefault();
    if (!lookupInput.trim()) return;
    setLookupLoading(true);
    setLookupErr('');
    setLookupResult(null);
    try {
      const data = await lookupTicker(lookupInput.trim());
      setLookupResult(data);
    } catch (err) {
      setLookupErr(err.message);
    } finally {
      setLookupLoading(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* HERO with subtle dot-matrix grid + live-feeling AnimatedBeamFlow */}
      <section className="relative overflow-hidden rounded-2xl border border-white/[0.08] bg-[#09090B] px-5 pt-10 pb-6 md:px-10 md:pt-12">
        <DotGrid />
        <div className="relative z-10 mx-auto max-w-3xl text-center">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 font-mono text-[11px] text-cyan-300">
            <span className="inline-block h-1.5 w-1.5 rounded-full bg-cyan-400" />
            ANTI-BIAS FORENSIC ENGINE · ZERO-MENTAL-MATH PYTHON VERIFIER
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white md:text-5xl md:leading-[1.05]">
            Catch when a company&apos;s <span className="text-cyan-400">talk</span>{' '}
            doesn&apos;t match its <span className="text-emerald-400">math</span>.
          </h1>
          <p className="mx-auto mt-3.5 max-w-2xl text-sm leading-relaxed text-zinc-400 md:text-[15px]">
            Institutional-grade earnings forensics for US SEC (10-Q/10-K) and Indian NSE/BSE
            filings. Verbatim extraction via Gemini, deterministic verification in Python,
            accent-neutral audio baselines, and multi-speaker Bull vs. Bear cross-examination.
          </p>
        </div>

        <motion.div {...FADE_UP} className="relative z-10 mx-auto mt-7 max-w-4xl">
          <AnimatedBeamFlow />
        </motion.div>
      </section>

      <TickerMarquee />

      {health && !health.gemini_key_configured && (
        <div className="banner banner-warn">
          <span>
            <strong>Setup reminder:</strong> Add your real <code>GEMINI_API_KEY</code> inside{' '}
            <code>.env</code> and restart the backend before running live analyses.
          </span>
        </div>
      )}

      {/* Glowing AI Command Dock — Live SEC EDGAR / Ticker Lookup */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="section-title m-0">
            <Search size={15} className="text-cyan-400" />
            Live Filing Command Dock (SEC EDGAR + NSE/BSE)
          </h2>
          <div className="flex flex-wrap items-center gap-1.5">
            {['MSFT', 'AAPL', 'NVDA', 'TSLA', 'TCS.NS', 'INFY.NS'].map((sym) => (
              <button
                key={sym}
                type="button"
                onClick={() => setLookupInput(sym)}
                className="rounded-md border border-white/10 bg-zinc-900 px-2 py-0.5 font-mono text-[11px] text-zinc-300 transition-colors hover:border-cyan-500/40 hover:text-cyan-300 cursor-pointer"
              >
                {sym}
              </button>
            ))}
          </div>
        </div>

        <CommandDock>
          <form onSubmit={handleLookup} className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="flex flex-1 items-center gap-2.5 px-2">
              <Search size={15} className="shrink-0 text-cyan-400" />
              <input
                value={lookupInput}
                onChange={(e) => setLookupInput(e.target.value)}
                placeholder="Enter US ticker (MSFT, AAPL, NVDA) or Indian ticker (TCS.NS, INFY.NS)..."
                className="w-full bg-transparent py-1.5 font-mono text-sm text-white placeholder:text-zinc-500 outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={lookupLoading}
              className="btn btn-primary shrink-0 justify-center px-4 py-2"
            >
              {lookupLoading ? 'Querying...' : 'Lookup Filings'}
              <ArrowRight size={13} />
            </button>
          </form>
        </CommandDock>

        {lookupErr && <div className="banner banner-error m-0">{lookupErr}</div>}

        {lookupResult && (
          <div className="rounded-xl border border-white/10 bg-[#121215] p-4">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <strong className="text-sm text-white">
                  {lookupResult.company_name || lookupResult.ticker}
                </strong>
                <StatusBadge tone={lookupResult.market === 'IN' ? 'amber' : 'cyan'}>
                  {lookupResult.market}
                </StatusBadge>
              </div>
              <span className="font-mono text-[11px] text-zinc-400">{lookupResult.note}</span>
            </div>

            {lookupResult.latest_filings?.length > 0 && (
              <div className="mt-3 overflow-x-auto rounded-lg border border-white/[0.08] bg-zinc-950">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-white/[0.08] font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                      <th className="px-3 py-2">Form</th>
                      <th className="px-3 py-2">Filed</th>
                      <th className="px-3 py-2">Type</th>
                      <th className="px-3 py-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {lookupResult.latest_filings.map((f) => (
                      <tr
                        key={f.accession}
                        className="border-b border-white/[0.05] last:border-0 transition-colors duration-100 hover:bg-white/[0.03]"
                      >
                        <td className="px-3 py-2 font-mono font-bold text-zinc-100">
                          <a
                            href={f.url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1.5 text-zinc-100 hover:text-cyan-400"
                          >
                            {f.form}
                            <ExternalLink size={11} className="text-zinc-500" />
                          </a>
                        </td>
                        <td className="px-3 py-2 font-mono tabular-nums text-zinc-400">
                          {f.filing_date}
                        </td>
                        <td className="px-3 py-2">
                          <StatusBadge tone={f.has_financials ? 'emerald' : 'neutral'}>
                            {f.label || (f.has_financials ? 'Full Financials' : 'Event Notice')}
                          </StatusBadge>
                        </td>
                        <td className="px-3 py-2 text-right">
                          {onRunSecUrl && (
                            <button
                              type="button"
                              onClick={() =>
                                onRunSecUrl({
                                  url: f.url,
                                  ticker: lookupResult.ticker,
                                  enable_search: enableSearch,
                                })
                              }
                              className="inline-flex items-center gap-1 rounded-md border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-semibold text-cyan-300 transition-colors hover:bg-cyan-500/20 cursor-pointer"
                            >
                              <Sparkles size={11} /> Analyze Direct
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Bento Grid: Benchmark Demos */}
      <section className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="section-title m-0">
            <Sparkles size={15} className="text-cyan-400" />
            One-Click Benchmark Filings (US &amp; India)
          </h2>
          <span className="font-mono text-[11px] text-zinc-500">
            {samples.length} datasets ready
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-4">
          {samples.map((s) => (
            <SpotlightCard
              key={s.sample_id}
              role="button"
              tabIndex={0}
              onClick={() => onRunSample(s.sample_id)}
              className="flex flex-col p-4"
            >
              <div className="flex h-full flex-col">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <StatusBadge tone={s.market === 'IN' ? 'amber' : 'neutral'}>
                    {s.market === 'IN' ? 'IN · NSE' : 'US · SEC'}
                  </StatusBadge>
                  <span className="font-mono text-[10px] text-zinc-500">{s.currency}</span>
                </div>
                <div className="text-sm font-bold text-white group-hover:text-cyan-300 transition-colors">
                  {s.title}
                </div>
                <div className="mt-0.5 font-mono text-[11px] tabular-nums text-zinc-500">
                  {s.ticker} · {s.period}
                </div>
                <p className="mt-2.5 flex-1 text-xs leading-relaxed text-zinc-400">
                  {s.description}
                </p>
                <div className="mt-3 flex items-center justify-between border-t border-white/[0.06] pt-2.5">
                  <span className="font-mono text-[10px] text-zinc-500">{s.badge}</span>
                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-cyan-400">
                    Run <ArrowRight size={12} />
                  </span>
                </div>
              </div>
            </SpotlightCard>
          ))}
        </div>
      </section>

      {/* Bento Capabilities + Upload Split */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-5">
        {/* Upload Card */}
        <form className="card lg:col-span-3" onSubmit={handleSubmitUpload}>
          <h3 className="section-title">
            <Upload size={15} className="text-cyan-400" />
            Upload Custom Filing (PDF / TXT + Optional Audio)
          </h3>

          <div className="file-slot">
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-zinc-100">
                <FileText size={13} className="text-cyan-400" /> Current Quarter Filing *
              </div>
              <div className="text-[11px] text-zinc-500">PDF or TXT — US 10-Q/10-K or Indian NSE/BSE</div>
            </div>
            <input
              type="file"
              accept=".pdf,.txt,.md"
              onChange={(e) => setFilingFile(e.target.files?.[0] || null)}
            />
          </div>

          <div className="file-slot">
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-zinc-100">
                <History size={13} className="text-amber-400" /> Prior Quarter Filing (Optional)
              </div>
              <div className="text-[11px] text-zinc-500">Unlocks cross-quarter Promise Tracker audit</div>
            </div>
            <input
              type="file"
              accept=".pdf,.txt,.md"
              onChange={(e) => setPriorFile(e.target.files?.[0] || null)}
            />
          </div>

          <div className="file-slot">
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-zinc-100">
                <Mic size={13} className="text-emerald-400" /> Earnings Call Audio (Optional)
              </div>
              <div className="text-[11px] text-zinc-500">Accent-neutral intra-speaker baseline analysis</div>
            </div>
            <input
              type="file"
              accept="audio/*"
              onChange={(e) => setAudioFile(e.target.files?.[0] || null)}
            />
          </div>

          <div className="mt-3 mb-3.5 grid grid-cols-1 gap-2 sm:grid-cols-[1fr_150px]">
            <input
              className="input mono"
              placeholder="Ticker (optional, e.g. NVDA, TCS.NS)"
              value={ticker}
              onChange={(e) => setTicker(e.target.value)}
            />
            <select
              className="input"
              value={market}
              onChange={(e) => setMarket(e.target.value)}
            >
              <option value="">Auto Market</option>
              <option value="US">US (USD)</option>
              <option value="IN">India (INR)</option>
            </select>
          </div>

          <button
            type="submit"
            disabled={!filingFile}
            className="btn btn-primary w-full justify-center py-2.5"
          >
            <Sparkles size={14} />
            Analyze Uploaded Filing
          </button>
        </form>

        {/* Capability Bento Stack with Sparklines */}
        <div className="grid grid-cols-1 gap-3 lg:col-span-2">
          <SpotlightCard className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-white">
                <Calculator size={14} className="text-emerald-400" />
                Zero-Math Python Verifier
              </div>
              <StatusBadge tone="emerald">11 Checks</StatusBadge>
            </div>
            <p className="mt-1.5 text-xs text-zinc-400">
              Every delta, margin, cash conversion, and FCF runway figure is recomputed in Python
              from verbatim source rows.
            </p>
            <div className="mt-2">
              <Sparkline points={[42, 48, 45, 58, 54, 68, 72, 84]} color="#10B981" height={30} />
            </div>
          </SpotlightCard>

          <SpotlightCard className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-white">
                <Scale size={14} className="text-cyan-400" />
                Anti-Bias &amp; Dual-Lens Debate
              </div>
              <StatusBadge tone="cyan">TTS v1beta</StatusBadge>
            </div>
            <p className="mt-1.5 text-xs text-zinc-400">
              Separates non-cash note revaluations from cash burn, enforces falsifiers, and lets
              you interrupt live audio to ask verified questions.
            </p>
            <div className="mt-2">
              <Sparkline points={[62, 55, 64, 52, 68, 58, 70, 66]} color="#22D3EE" height={30} />
            </div>
          </SpotlightCard>

          <SpotlightCard className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-white">
                <ShieldCheck size={14} className="text-amber-400" />
                Market &amp; Audio Neutrality
              </div>
              <StatusBadge tone="amber">INR / USD</StatusBadge>
            </div>
            <p className="mt-1.5 text-xs text-zinc-400">
              Unit-locked Ind-AS crore/lakh vs. US GAAP, plus intra-speaker Q&amp;A baselines that
              never penalize accents or speaking pace.
            </p>
          </SpotlightCard>
        </div>
      </section>
    </div>
  );
}
