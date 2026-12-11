import React, { useEffect, useMemo, useState } from 'react';
import { Search, Sparkles, X, SlidersHorizontal, Sun, Moon } from 'lucide-react';
import { api } from '../api/client';

const SAMPLE_NL_QUERIES = [
  'delayed cold-chain',
  'Rotterdam port risk',
  'stockout Hamburg',
];

function parseNaturalLanguageFallback(query) {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  const tags = [];
  if (q.includes('delay') || q.includes('late') || q.includes('risk')) {
    tags.push('Intent: Delay / Risk');
  }
  if (q.includes('cold') || q.includes('biologic') || q.includes('pharma')) {
    tags.push('Cargo: Cold-Chain');
  }
  if (
    q.includes('rotterdam') ||
    q.includes('hamburg') ||
    q.includes('milan') ||
    q.includes('frankfurt') ||
    q.includes('antwerp') ||
    q.includes('lyon') ||
    q.includes('madrid') ||
    q.includes('gdansk')
  ) {
    const city = [
      'rotterdam',
      'hamburg',
      'milan',
      'frankfurt',
      'antwerp',
      'lyon',
      'madrid',
      'gdansk',
    ].find((c) => q.includes(c));
    tags.push(`Hub: ${city.charAt(0).toUpperCase() + city.slice(1)}`);
  }
  if (q.includes('stockout') || q.includes('sku') || q.includes('inventory')) {
    tags.push('Entity: Inventory');
  }
  if (q.includes('shp-') || q.includes('sku-') || q.includes('exc-')) {
    tags.push('Lookup: Exact ID');
  }
  return tags;
}

export default function TopBar({
  title,
  subtitle,
  searchQuery,
  onSearchChange,
  onNlpParsed,
  backendConnected,
  onOpenCopilot,
  copilotOpen,
  darkMode,
  onToggleDarkMode,
}) {
  const [liveNlp, setLiveNlp] = useState(null);

  const fallbackTags = useMemo(
    () => parseNaturalLanguageFallback(searchQuery),
    [searchQuery]
  );

  useEffect(() => {
    const clean = searchQuery.trim();
    if (!clean) {
      setLiveNlp(null);
      return;
    }
    if (!backendConnected) {
      setLiveNlp(null);
      return;
    }

    let cancelled = false;
    const timer = setTimeout(() => {
      api
        .parseNlpQuery(clean)
        .then((res) => {
          if (cancelled) return;
          setLiveNlp(res);
          if (onNlpParsed) onNlpParsed(res);
        })
        .catch(() => {
          if (!cancelled) setLiveNlp(null);
        });
    }, 160);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [searchQuery, backendConnected]);

  const parsedTags = liveNlp?.badges?.length ? liveNlp.badges : fallbackTags;
  const nlpLabel = liveNlp?.modelName
    ? `spaCy (${liveNlp.modelName}):`
    : 'spaCy parsed:';

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/90 px-6 py-3.5 backdrop-blur transition-colors dark:border-slate-800 dark:bg-slate-900/90">
      <div className="flex flex-wrap items-center justify-between gap-4">
        {/* View Title */}
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            {title}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>
        </div>

        {/* Natural-Language Command Bar + Theme Toggle + Copilot Toggle */}
        <div className="flex flex-1 items-center justify-end gap-2.5">
          <div className="relative w-full max-w-md">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search ID or ask naturally (e.g., delayed cold-chain)..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-20 text-xs text-slate-800 placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-100 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-100 dark:placeholder:text-slate-500 dark:focus:border-indigo-500 dark:focus:bg-slate-800 dark:focus:ring-indigo-900/50"
            />
            {searchQuery ? (
              <button
                onClick={() => onSearchChange('')}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700 dark:hover:bg-slate-700 dark:hover:text-slate-200"
                title="Clear search"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            ) : (
              <span className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rounded border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-500">
                spaCy
              </span>
            )}

            {/* Parsed spaCy tags */}
            {parsedTags.length > 0 && (
              <div className="absolute left-0 top-full mt-1.5 flex flex-wrap items-center gap-1.5 rounded-lg border border-indigo-100 bg-white px-2.5 py-1.5 shadow-sm dark:border-indigo-900/70 dark:bg-slate-900">
                <SlidersHorizontal className="h-3 w-3 text-indigo-500 dark:text-indigo-400" />
                <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  {nlpLabel}
                </span>
                {parsedTags.map((tag) => (
                  <span
                    key={tag}
                    className="rounded bg-indigo-50 px-1.5 py-0.5 text-[11px] font-medium text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            )}
          </div>

          {!searchQuery && (
            <div className="hidden items-center gap-1 xl:flex">
              {SAMPLE_NL_QUERIES.map((q) => (
                <button
                  key={q}
                  onClick={() => onSearchChange(q)}
                  className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] text-slate-600 transition hover:border-indigo-200 hover:bg-indigo-50/60 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-300 dark:hover:border-indigo-700 dark:hover:bg-indigo-950/60 dark:hover:text-indigo-300"
                >
                  “{q}”
                </button>
              ))}
            </div>
          )}

          {/* Modest Theme Toggle */}
          <button
            onClick={onToggleDarkMode}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700 dark:hover:text-slate-100"
            title={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
            aria-label={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
          >
            {darkMode ? (
              <Sun className="h-4 w-4 text-amber-400" />
            ) : (
              <Moon className="h-4 w-4" />
            )}
          </button>

          <button
            onClick={onOpenCopilot}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition ${
              copilotOpen
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'border border-indigo-200 bg-indigo-50/80 text-indigo-700 hover:bg-indigo-100/80 dark:border-indigo-800/80 dark:bg-indigo-950/60 dark:text-indigo-300 dark:hover:bg-indigo-900/60'
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            AI Copilot
          </button>
        </div>
      </div>
    </header>
  );
}
