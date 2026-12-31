import { LayoutDashboard, Database, GitCompare, AlertTriangle, Sparkles, Brain, Sun, Moon } from 'lucide-react';
import type { ViewId } from '@/App';

interface SidebarProps {
  current: ViewId;
  onNavigate: (view: ViewId) => void;
  collapsed: boolean;
  onToggle: () => void;
  theme: 'light' | 'dark';
  onThemeChange: (theme: 'light' | 'dark') => void;
}

const NAV_ITEMS: { id: ViewId; label: string; icon: React.ReactNode; desc: string }[] = [
  { id: 'dashboard', label: 'Research Dashboard', icon: <LayoutDashboard size={18} />, desc: 'Skenario dan analisis aspek' },
  { id: 'dataset', label: 'Dataset', icon: <Database size={18} />, desc: 'Sumber dan hasil analisis' },
  { id: 'comparison', label: 'Model Comparison', icon: <GitCompare size={18} />, desc: 'Model vs model' },
  { id: 'improvement', label: 'Aspect Improvement Analysis', icon: <AlertTriangle size={18} />, desc: 'Aspect priority' },
  { id: 'analyzer', label: 'Analyzer', icon: <Sparkles size={18} />, desc: 'Predict sentiment' },
];

export function Sidebar({ current, onNavigate, collapsed, theme, onThemeChange }: SidebarProps) {
  return (
    <aside className={`fixed inset-y-0 left-0 h-screen bg-white border-r border-slate-200 transition-all duration-300 z-30 ${collapsed ? 'w-16' : 'w-60'}`}>
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 h-16 border-b border-slate-200">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-violet-600 flex items-center justify-center flex-shrink-0">
          <Brain size={18} className="text-white" />
        </div>
        {!collapsed && (
          <div>
            <div className="text-sm font-bold text-slate-800">SENTIMIND</div>
            <div className="text-[10px] text-slate-400">Sentiment Research</div>
          </div>
        )}
      </div>

      {/* Nav */}
      <nav className="p-2 overflow-y-auto" style={{ maxHeight: 'calc(100vh - 11rem)' }}>
        {NAV_ITEMS.map(item => {
          const active = current === item.id || (item.id === 'dataset' && current === 'dataset');
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg mb-1 transition-all group ${active ? 'bg-blue-50 text-blue-700' : 'text-slate-500 hover:bg-slate-50'}`}
              title={collapsed ? item.label : undefined}
            >
              <span className={`flex-shrink-0 ${active ? 'text-blue-600' : 'text-slate-400 group-hover:text-slate-600'}`}>
                {item.icon}
              </span>
              {!collapsed && (
                <div className="text-left">
                  <div className="text-sm font-medium">{item.label}</div>
                  <div className="text-[10px] text-slate-400">{item.desc}</div>
                </div>
              )}
            </button>
          );
        })}
      </nav>

      <div className={`absolute bottom-4 flex rounded-lg border border-slate-200 bg-slate-50 p-1 ${collapsed ? 'left-2 right-2 justify-center' : 'right-4 gap-1'}`}>
        <button
          type="button"
          title="Light Mode"
          aria-label="Light Mode"
          aria-pressed={theme === 'light'}
          onClick={() => onThemeChange('light')}
          className={`flex h-8 w-8 items-center justify-center rounded-md transition ${theme === 'light' ? 'bg-amber-100 text-amber-600 shadow-sm' : 'text-slate-400 hover:text-slate-700'}`}
        >
          <Sun size={16} />
        </button>
        <button
          type="button"
          title="Dark Mode"
          aria-label="Dark Mode"
          aria-pressed={theme === 'dark'}
          onClick={() => onThemeChange('dark')}
          className={`flex h-8 w-8 items-center justify-center rounded-md transition ${theme === 'dark' ? 'bg-slate-700 text-white shadow-sm' : 'text-slate-400 hover:text-slate-700'}`}
        >
          <Moon size={16} />
        </button>
      </div>
    </aside>
  );
}
