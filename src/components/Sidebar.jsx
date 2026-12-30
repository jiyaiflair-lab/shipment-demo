import React from 'react';
import {
  LayoutDashboard,
  Truck,
  ShieldAlert,
  Boxes,
  BellRing,
  Receipt,
  Sparkles,
  CheckCircle2,
  LogOut,
  RotateCcw,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'overview', label: 'Control Tower', icon: LayoutDashboard },
  { id: 'shipments', label: 'Shipments', icon: Truck },
  { id: 'risk', label: 'Risk Intelligence', icon: ShieldAlert },
  { id: 'inventory', label: 'Inventory & Forecast', icon: Boxes },
  { id: 'procurement', label: 'Procurement & Invoices', icon: Receipt },
  { id: 'exceptions', label: 'Exceptions', icon: BellRing },
];

export default function Sidebar({
  activeTab,
  onSelectTab,
  atRiskCount,
  openExceptionCount,
  stockoutCount,
  overdueInvoiceCount = 0,
  backendConnected = false,
  user,
  onLogout,
  onResetDemo,
}) {
  const getBadge = (id) => {
    if (id === 'risk' && atRiskCount > 0) {
      return {
        count: atRiskCount,
        tone: 'bg-amber-100 text-amber-800 dark:bg-amber-950/80 dark:text-amber-300',
      };
    }
    if (id === 'exceptions' && openExceptionCount > 0) {
      return {
        count: openExceptionCount,
        tone: 'bg-rose-100 text-rose-700 dark:bg-rose-950/80 dark:text-rose-300',
      };
    }
    if (id === 'inventory' && stockoutCount > 0) {
      return {
        count: stockoutCount,
        tone: 'bg-rose-100 text-rose-700 dark:bg-rose-950/80 dark:text-rose-300',
      };
    }
    if (id === 'procurement' && overdueInvoiceCount > 0) {
      return {
        count: overdueInvoiceCount,
        tone: 'bg-rose-100 text-rose-700 dark:bg-rose-950/80 dark:text-rose-300',
      };
    }
    return null;
  };

  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white transition-colors dark:border-slate-800 dark:bg-slate-900">
      {/* Brand Header */}
      <div className="flex items-center gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-800">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white shadow-sm dark:bg-indigo-600">
          <svg
            viewBox="0 0 24 24"
            className="h-5 w-5"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <path d="M12 2L2 7l10 5 10-5-10-5z" />
            <path d="M2 17l10 5 10-5" />
            <path d="M2 12l10 5 10-5" />
          </svg>
        </div>
        <div>
          <div className="flex items-center gap-1.5">
            <span className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">
              Meridian Tower
            </span>
          </div>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Supply Chain Operations
          </p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 px-3 py-4">
        <p className="px-3 pb-1.5 text-[11px] font-medium uppercase tracking-wider text-slate-400 dark:text-slate-500">
          Workspace
        </p>
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          const badge = getBadge(item.id);

          return (
            <button
              key={item.id}
              onClick={() => onSelectTab(item.id)}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
                active
                  ? 'bg-slate-900 text-white dark:bg-slate-800 dark:text-slate-50'
                  : 'text-slate-600 hover:bg-slate-100/80 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon
                  className={`h-4 w-4 ${
                    active
                      ? 'text-indigo-300 dark:text-indigo-400'
                      : 'text-slate-400 dark:text-slate-500'
                  }`}
                />
                {item.label}
              </span>
              {badge && (
                <span
                  className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-semibold tabular-nums ${
                    active
                      ? 'bg-white/20 text-white dark:bg-indigo-500/25 dark:text-indigo-200'
                      : badge.tone
                  }`}
                >
                  {badge.count}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Modest AI Engine & Human-in-the-loop Status Card */}
      <div className="border-t border-slate-100 p-3 dark:border-slate-800">
        <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-3 dark:border-indigo-900/60 dark:bg-indigo-950/30">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-xs font-semibold text-indigo-900 dark:text-indigo-200">
              <Sparkles className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
              {backendConnected ? 'FastAPI + AI Ready' : 'UI Preview Mode'}
            </span>
            <span
              className={`inline-flex items-center gap-1 text-[11px] font-medium ${
                backendConnected
                  ? 'text-emerald-700 dark:text-emerald-400'
                  : 'text-amber-700 dark:text-amber-400'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  backendConnected ? 'bg-emerald-500' : 'bg-amber-500'
                }`}
              />
              {backendConnected ? 'Synced' : 'Local'}
            </span>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-600 dark:text-slate-400">
            XGBoost risk scorer, demand forecast &amp; pgvector RAG active. Human approval
            required for escalations.
          </p>
          <div className="mt-2.5 flex items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-indigo-500 dark:text-indigo-400" />
              Slack escalation linked
            </span>
            {backendConnected && onResetDemo && (
              <button
                onClick={onResetDemo}
                title="Reset database back to clean 12-shipment demo dataset"
                className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-medium text-slate-500 hover:bg-slate-200/70 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
              >
                <RotateCcw className="h-2.5 w-2.5" />
                Reset Demo
              </button>
            )}
          </div>
        </div>

        {/* Operator Profile + Sign Out */}
        <div className="mt-3 flex items-center justify-between gap-2 px-2 py-1">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
              {user?.initials || 'US'}
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-medium text-slate-900 dark:text-slate-100">
                {user?.fullName || 'US Operator'}
              </p>
              <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                {user?.role || 'Supply Planner'}
              </p>
            </div>
          </div>
          {onLogout && (
            <button
              onClick={onLogout}
              title="Sign out"
              className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-rose-600 dark:hover:bg-slate-800 dark:hover:text-rose-400"
            >
              <LogOut className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
