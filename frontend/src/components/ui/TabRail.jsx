import { cn } from '../../lib/cn.js';

export default function TabRail({ tabs, activeTab, onChange }) {
  return (
    <nav className={cn('tab-rail no-print')}>
      {tabs.map(({ id, label, Icon }) => (
        <button
          key={id}
          type="button"
          onClick={() => onChange(id)}
          className={cn('tab-btn', activeTab === id && 'active')}
        >
          {Icon && <Icon size={13} />}
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}
