const TICKERS = [
  { sym: 'ANTH', meta: 'S-1 · DUAL-LENS', tone: 'text-cyan-400' },
  { sym: 'APEX', meta: 'NASDAQ · SPIN ALERT', tone: 'text-red-400' },
  { sym: 'NVCL', meta: 'SAAS · CLEAN FCF', tone: 'text-emerald-400' },
  { sym: 'VAYUMOT.NS', meta: 'NSE · INR CR', tone: 'text-amber-400' },
  { sym: 'MSFT', meta: 'SEC 10-Q · LIVE', tone: 'text-emerald-400' },
  { sym: 'AAPL', meta: 'SEC 10-K · LIVE', tone: 'text-zinc-300' },
  { sym: 'NVDA', meta: 'SEC 10-Q · LIVE', tone: 'text-emerald-400' },
  { sym: 'TCS.NS', meta: 'IND-AS · IT', tone: 'text-cyan-400' },
];

export default function TickerMarquee() {
  const row = [...TICKERS, ...TICKERS];
  return (
    <div className="relative overflow-hidden border-y border-white/[0.08] bg-zinc-950/70 py-2.5">
      <div className="pointer-events-none absolute inset-y-0 left-0 z-10 w-16 bg-gradient-to-r from-[#09090B] to-transparent" />
      <div className="pointer-events-none absolute inset-y-0 right-0 z-10 w-16 bg-gradient-to-l from-[#09090B] to-transparent" />
      <div className="ticker-track flex w-max items-center gap-6">
        {row.map((t, i) => (
          <div key={`${t.sym}-${i}`} className="flex items-center gap-2 font-mono text-[11px] tabular-nums whitespace-nowrap">
            <span className="font-semibold text-zinc-100">{t.sym}</span>
            <span className={t.tone}>{t.meta}</span>
            <span className="text-zinc-700 ml-3">/</span>
          </div>
        ))}
      </div>
    </div>
  );
}
