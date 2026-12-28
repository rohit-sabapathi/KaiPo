import { cn } from '../../lib/cn.js';

export default function DotGrid({ className }) {
  return (
    <div
      aria-hidden="true"
      className={cn('pointer-events-none absolute inset-0 overflow-hidden', className)}
    >
      <div
        className="absolute inset-0 opacity-60"
        style={{
          backgroundImage:
            'radial-gradient(rgba(255,255,255,0.11) 1px, transparent 1px)',
          backgroundSize: '24px 24px',
          maskImage:
            'radial-gradient(ellipse 80% 70% at 50% 25%, #000 35%, transparent 100%)',
          WebkitMaskImage:
            'radial-gradient(ellipse 80% 70% at 50% 25%, #000 35%, transparent 100%)',
        }}
      />
      <div
        className="absolute inset-x-0 -top-24 h-72"
        style={{
          background:
            'radial-gradient(ellipse 60% 55% at 50% 35%, rgba(6,182,212,0.11), transparent 75%)',
        }}
      />
    </div>
  );
}
