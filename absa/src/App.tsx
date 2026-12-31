import { useState, useEffect } from 'react';
import { Menu, X } from 'lucide-react';
import { Sidebar } from '@/components/Sidebar';
import { Dashboard } from '@/components/views/Dashboard';
import { DatasetDetail } from '@/components/views/DatasetDetail';
import { Comparison } from '@/components/views/Comparison';
import { Improvement } from '@/components/views/Improvement';
import { Analyzer } from '@/components/views/Analyzer';

export type ViewId = 'dashboard' | 'dataset' | 'comparison' | 'improvement' | 'analyzer';

function App() {
  const [view, setView] = useState<ViewId>('dashboard');
  const [datasetId, setDatasetId] = useState<string>('');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [theme, setTheme] = useState<'light' | 'dark'>(() =>
    (localStorage.getItem('sentimind-theme') as 'light' | 'dark' | null) === 'dark' ? 'dark' : 'light',
  );

  useEffect(() => {
    if (window.innerWidth < 768) {
      setSidebarCollapsed(true);
    }
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    document.documentElement.classList.toggle('light', theme === 'light');
    localStorage.setItem('sentimind-theme', theme);
  }, [theme]);

  function navigate(v: ViewId, dsId?: string) {
    if (v === 'dataset' && dsId) {
      setDatasetId(dsId);
    } else if (v === 'dataset' && !dsId && !datasetId) {
      setDatasetId('d1');
    }
    setView(v);
    setMobileOpen(false);
    window.scrollTo(0, 0);
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      {/* Mobile overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 bg-black/30 z-20 md:hidden" onClick={() => setMobileOpen(false)} />
      )}

      {/* Sidebar - hidden on mobile unless toggled */}
      <div className={`${mobileOpen ? 'block' : 'hidden'} md:block fixed inset-y-0 left-0 z-30`}>
        <Sidebar
          current={view}
          onNavigate={navigate}
          collapsed={sidebarCollapsed}
          onToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
          theme={theme}
          onThemeChange={setTheme}
        />
      </div>

      {/* Main content */}
      <div className={`transition-all duration-300 ${sidebarCollapsed ? 'md:ml-16' : 'md:ml-60'}`}>
        {/* Mobile header */}
        <div className="md:hidden flex items-center justify-between px-4 h-16 bg-white border-b border-slate-200 sticky top-0 z-10">
          <button onClick={() => setMobileOpen(true)} className="p-2 -ml-2 text-slate-600">
            <Menu size={22} />
          </button>
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-600 to-violet-600 flex items-center justify-center">
              <span className="text-white text-xs font-bold">S</span>
            </div>
            <span className="text-sm font-bold text-slate-800">SENTIMIND</span>
          </div>
          <div className="w-8" />
        </div>

        {/* Desktop toggle */}
        <button
          onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
          className="hidden md:flex fixed top-4 z-10 w-6 h-6 items-center justify-center rounded-md bg-white border border-slate-200 text-slate-400 hover:text-slate-600 shadow-sm"
          style={{ left: sidebarCollapsed ? '3rem' : '14.5rem' }}
        >
          {sidebarCollapsed ? <Menu size={14} /> : <X size={14} />}
        </button>

        {/* Content */}
        <main className="p-4 md:p-8 max-w-7xl mx-auto">
          {view === 'dashboard' && <Dashboard onNavigate={navigate} />}
          {view === 'dataset' && <DatasetDetail datasetId={datasetId} onNavigate={navigate} />}
          {view === 'comparison' && <Comparison onNavigate={navigate} />}
          {view === 'improvement' && <Improvement onNavigate={navigate} />}
          {view === 'analyzer' && <Analyzer onNavigate={navigate} />}
        </main>
      </div>
    </div>
  );
}

export default App;
