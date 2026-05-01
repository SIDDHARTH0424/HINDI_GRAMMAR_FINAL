import { useEffect, useRef } from 'react';

const TYPE_CONFIG = {
  grammar: { label: 'GRAMMAR', color: '#dc2626', badgeBg: '#fef2f2', badgeText: '#dc2626', border: '#dc2626' },
  spelling: { label: 'SPELLING', color: '#ea580c', badgeBg: '#fff7ed', badgeText: '#ea580c', border: '#ea580c' },
  style: { label: 'STYLE', color: '#2563eb', badgeBg: '#eff6ff', badgeText: '#2563eb', border: '#2563eb' },
};

function Tooltip({ error, position, onApply, onClose, onIgnore, onAddToIgnoreList }) {
  const ref = useRef(null);

  useEffect(() => {
    const handlePointerDown = (e) => {
      if (!ref.current?.contains(e.target)) onClose();
    };
    document.addEventListener('mousedown', handlePointerDown);
    return () => document.removeEventListener('mousedown', handlePointerDown);
  }, [onClose]);

  if (!error || !position) return null;

  const cfg = TYPE_CONFIG[error.type] ?? TYPE_CONFIG.style;

  return (
    <div
      ref={ref}
      className="tooltip-fixed fixed z-30 rounded-2xl border border-stone-200 bg-white/97 shadow-2xl backdrop-blur dark:border-stone-700 dark:bg-stone-900/97"
      style={{
        top: Math.min(position.top + 12, window.innerHeight - 260),
        left: Math.min(position.left, window.innerWidth - 340),
        width: 320,
        borderLeft: `4px solid ${cfg.border}`,
        animation: 'tooltip-in 150ms ease',
      }}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 pt-4 pb-2">
        <span
          className="rounded-full px-2 py-0.5 text-xs font-bold tracking-wider"
          style={{ background: cfg.badgeBg, color: cfg.badgeText }}
        >
          {cfg.label}
        </span>
        <button onClick={onClose} className="text-stone-400 hover:text-stone-700 dark:hover:text-stone-200 transition text-lg leading-none">
          ✕
        </button>
      </div>

      {/* Error word */}
      <div className="px-4 pb-1">
        <p className="text-base font-bold text-stone-800 dark:text-stone-100" style={{ color: cfg.color }}>
          {error.original}
        </p>
        <p className="mt-1 text-[13px] leading-5 text-stone-600 dark:text-stone-300">{error.message}</p>
      </div>

      {/* Suggestions */}
      <div className="px-4 pb-2 space-y-1.5">
        {error.suggestions?.filter(Boolean).map((suggestion, index) => (
          <div key={`${error.id}-${index}`} className="flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 px-3 py-2 dark:bg-emerald-900/20 dark:border-emerald-700">
            <span className="flex-1 text-sm font-semibold text-emerald-700 dark:text-emerald-300">{suggestion}</span>
            <button
              className="rounded-lg bg-emerald-500 px-3 py-1 text-xs font-bold text-white transition hover:bg-emerald-600"
              onClick={() => onApply(error.id, suggestion)}
            >
              Fix
            </button>
          </div>
        ))}
      </div>

      {/* Ignore actions */}
      <div className="px-4 pb-4 flex items-center gap-3 flex-wrap">
        <button
          onClick={() => { onIgnore?.(error.id); onClose(); }}
          className="text-xs text-stone-400 hover:text-stone-600 dark:hover:text-stone-300 transition"
        >
          Ignore once
        </button>
        {error.original && (
          <button
            onClick={() => { onAddToIgnoreList?.(error.original); onIgnore?.(error.id); onClose(); }}
            className="flex items-center gap-1 rounded-full bg-amber-50 border border-amber-300 px-2.5 py-0.5 text-xs font-medium text-amber-700 hover:bg-amber-100 dark:bg-amber-900/20 dark:border-amber-600 dark:text-amber-300 transition"
            title="Permanently ignore — useful for proper nouns like names"
          >
            📌 Always ignore "{error.original}"
          </button>
        )}
      </div>
    </div>
  );
}

export default Tooltip;
