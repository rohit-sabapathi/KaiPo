import { cn } from '../../lib/cn.js';

export default function SpotlightCard({ className, children, onClick, role, tabIndex }) {
  return (
    <div
      role={role}
      tabIndex={tabIndex}
      onClick={onClick}
      onKeyDown={(e) => {
        if (onClick && (e.key === 'Enter' || e.key === ' ')) {
          e.preventDefault();
          onClick();
        }
      }}
      className={cn('surface-tight', className)}
    >
      {children}
    </div>
  );
}
