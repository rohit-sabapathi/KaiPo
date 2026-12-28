import { motion } from 'framer-motion';
import { SPRING_SNAPPY } from './motion.js';
import { cn } from '../../lib/cn.js';

export default function TabRail({ tabs, activeTab, onChange }) {
  return (
    <nav className="no-print mb-5 flex items-center gap-1 overflow-x-auto border-b border-white/10 pb-px">
      {tabs.map(({ id, label, Icon }) => {
        const active = activeTab === id;
        return (
          <button
            key={id}
            type="button"
            onClick={() => onChange(id)}
            className={cn(
              'relative flex shrink-0 items-center gap-2 px-3.5 py-2.5 text-xs font-semibold transition-colors duration-100 cursor-pointer whitespace-nowrap',
              active ? 'text-white' : 'text-zinc-400 hover:text-zinc-200'
            )}
          >
            {Icon && <Icon size={14} className={active ? 'text-cyan-400' : 'text-zinc-500'} />}
            <span>{label}</span>
            {active && (
              <motion.span
                layoutId="kaipo-tab-indicator"
                transition={SPRING_SNAPPY}
                className="absolute inset-x-0 bottom-0 h-[2px] bg-cyan-400"
              />
            )}
          </button>
        );
      })}
    </nav>
  );
}
