import { cn } from '../../lib/cn.js';

export default function CommandDock({ className, children, glow = true }) {
  return (
    <div
      className={cn(
        'relative rounded-xl border border-white/10 bg-[#121215] p-2 transition-all duration-150',
        glow &&
          'focus-within:border-cyan-400/60 focus-within:shadow-[0_0_0_1px_rgba(6,182,212,0.25),0_0_28px_-10px_rgba(6,182,212,0.45)]',
        className
      )}
    >
      {children}
    </div>
  );
}
