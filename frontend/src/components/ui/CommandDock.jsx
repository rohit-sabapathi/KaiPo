import { cn } from '../../lib/cn.js';

export default function CommandDock({ className, children }) {
  return <div className={cn('surface-tight', className)}>{children}</div>;
}
