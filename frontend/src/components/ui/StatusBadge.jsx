import { cn } from '../../lib/cn.js';

const TONE_MAP = {
  green: 'badge-good',
  emerald: 'badge-good',
  good: 'badge-good',
  red: 'badge-risk',
  crimson: 'badge-risk',
  risk: 'badge-risk',
  amber: 'badge-warn',
  warn: 'badge-warn',
  accent: 'badge-accent',
  neutral: '',
};

export default function StatusBadge({ tone = 'neutral', className, children }) {
  return <span className={cn('badge', TONE_MAP[tone] || '', className)}>{children}</span>;
}
