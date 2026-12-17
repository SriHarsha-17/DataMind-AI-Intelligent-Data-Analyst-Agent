import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Database,
  Bot,
  BarChart3,
  Sparkles,
  FileText,
  Settings,
  ChevronLeft,
  ChevronRight,
  Sun,
  Moon,
  BrainCircuit,
} from 'lucide-react';
import { useTheme } from '../hooks/useTheme';
import { useActiveDataset } from '../hooks/useActiveDataset';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/datasets', label: 'Datasets', icon: Database },
  { to: '/analyst', label: 'AI Analyst', icon: Bot },
  { to: '/analysis', label: 'Data Analysis', icon: BarChart3 },
  { to: '/cleaning', label: 'Data Cleaning', icon: Sparkles },
  { to: '/reports', label: 'Reports', icon: FileText },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export default function Sidebar({ collapsed, setCollapsed }) {
  const { theme, toggleTheme } = useTheme();
  const { activeDataset } = useActiveDataset();

  return (
    <aside
      className={`flex flex-col border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 transition-all duration-200 ${
        collapsed ? 'w-16' : 'w-60'
      } shrink-0`}
    >
      {/* Brand header */}
      <div className="h-14 flex items-center justify-between px-3 border-b border-slate-200 dark:border-slate-800">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 text-white flex items-center justify-center shrink-0">
            <BrainCircuit className="w-5 h-5" />
          </div>
          {!collapsed && (
            <div className="truncate">
              <div className="text-sm font-semibold tracking-tight text-slate-900 dark:text-white">
                DataMind AI
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                Local Analyst Agent
              </div>
            </div>
          )}
        </div>
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="p-1.5 rounded-md text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Navigation links */}
      <nav className="flex-1 py-3 px-2 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-2.5 py-2 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100'
              }`
            }
            title={collapsed ? label : undefined}
          >
            <Icon className="w-4 h-4 shrink-0" />
            {!collapsed && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Active dataset + Theme toggle footer */}
      <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-2.5">
        {!collapsed && (
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/70 px-2.5 py-2 border border-slate-200 dark:border-slate-700/60">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 dark:text-slate-500 font-medium">
              Active Dataset
            </div>
            <div className="text-xs font-medium text-slate-800 dark:text-slate-200 truncate mt-0.5">
              {activeDataset ? activeDataset.name : 'None selected'}
            </div>
            {activeDataset && (
              <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                {activeDataset.row_count.toLocaleString()} rows · v{activeDataset.active_version}
              </div>
            )}
          </div>
        )}

        <button
          onClick={toggleTheme}
          className="w-full flex items-center justify-center gap-2 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          title="Toggle color theme"
        >
          {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          {!collapsed && <span>{theme === 'dark' ? 'Light Mode' : 'Dark Mode'}</span>}
        </button>
      </div>
    </aside>
  );
}
