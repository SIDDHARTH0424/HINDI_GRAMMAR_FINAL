import { useEffect, useRef, useState } from 'react';

const CONFIDENCE = { grammar: 3, spelling: 2, style: 1 };
const TYPE_CONFIG = {
  grammar: { label: 'Grammar', color: 'text-red-600', badge: 'bg-red-100 text-red-700', border: 'border-l-red-500', pill: 'bg-red-100 text-red-700' },
  spelling: { label: 'Spelling', color: 'text-orange-600', badge: 'bg-orange-100 text-orange-700', border: 'border-l-orange-500', pill: 'bg-orange-100 text-orange-700' },
  style: { label: 'Style', color: 'text-blue-600', badge: 'bg-blue-100 text-blue-700', border: 'border-l-blue-500', pill: 'bg-blue-100 text-blue-700' },
};

const SCORE_VERDICT = (s) => {
  if (s >= 81) return 'Excellent writing ✨';
  if (s >= 61) return 'Good, minor corrections needed';
  if (s >= 41) return 'Several issues found';
  return 'Needs significant work';
};

function ScoreRing({ score }) {
  const [displayed, setDisplayed] = useState(0);
  const r = 44;
  const circ = 2 * Math.PI * r;
  const color = score >= 81 ? '#1D9E75' : score >= 61 ? '#EF9F27' : '#E24B4A';

  useEffect(() => {
    let start = null;
    const duration = 600;
    const step = (ts) => {
      if (!start) start = ts;
      const progress = Math.min((ts - start) / duration, 1);
      setDisplayed(Math.round(score * progress));
      if (progress < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }, [score]);

  const offset = circ - (displayed / 100) * circ;

  return (
    <div className="flex flex-col items-center">
      <div className="relative">
        <svg width="100" height="100" className="-rotate-90">
          <circle cx="50" cy="50" r={r} fill="none" stroke="#e5e7eb" strokeWidth="10" />
          <circle
            cx="50" cy="50" r={r}
            fill="none" stroke={color} strokeWidth="10"
            strokeDasharray={circ}
            strokeDashoffset={offset}
            strokeLinecap="round"
            style={{ transition: 'stroke-dashoffset 0.05s linear' }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold" style={{ color }}>{displayed}</span>
          <span className="text-xs text-stone-500">score</span>
        </div>
      </div>
      <p className="mt-2 text-sm text-stone-600 dark:text-stone-300 text-center">{SCORE_VERDICT(score)}</p>
    </div>
  );
}

function ConfidenceDots({ type }) {
  const level = CONFIDENCE[type] ?? 1;
  return (
    <div className="flex gap-0.5" title={['Low', 'Medium', 'High'][level - 1] + ' confidence'}>
      {[1, 2, 3].map(i => (
        <div key={i} className={`w-2 h-2 rounded-full ${i <= level ? (level === 3 ? 'bg-emerald-500' : level === 2 ? 'bg-amber-400' : 'bg-slate-300') : 'bg-stone-200 dark:bg-stone-700'}`} />
      ))}
    </div>
  );
}

function ErrorCard({ error, onSelect, onFix, onIgnore }) {
  const cfg = TYPE_CONFIG[error.type] ?? TYPE_CONFIG.style;
  const [dismissed, setDismissed] = useState(false);

  if (dismissed) return null;

  return (
    <button
      type="button"
      onClick={() => onSelect(error.id)}
      className={`w-full rounded-2xl border border-l-4 border-stone-200 ${cfg.border} bg-white px-3 py-3 text-left shadow-sm transition duration-200 hover:shadow-md hover:border-teal-400 dark:border-stone-700 dark:bg-stone-800/60 dark:hover:bg-stone-800`}
      style={{ minHeight: 80 }}
    >
      <div className="flex items-start justify-between mb-1">
        <span className="text-[15px] font-bold text-stone-800 dark:text-stone-100">{error.original || '—'}</span>
        <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold tracking-wide ${cfg.badge}`}>
          {error.subtype?.toUpperCase() ?? cfg.label.toUpperCase()}
        </span>
      </div>
      <p className="text-xs leading-5 text-stone-500 dark:text-stone-400">{error.message}</p>
      <div className="flex items-center justify-between mt-2">
        <ConfidenceDots type={error.type} />
        <div className="flex gap-1.5">
          {error.suggestions?.[0] && (
            <button
              onClick={(e) => { e.stopPropagation(); setDismissed(true); onFix(error.id, error.suggestions[0]); }}
              className="rounded-lg bg-emerald-500 px-2.5 py-1 text-xs font-bold text-white transition hover:bg-emerald-600"
              style={{ height: 28 }}
            >
              Fix
            </button>
          )}
          <button
            onClick={(e) => { e.stopPropagation(); setDismissed(true); onIgnore?.(error.id); }}
            className="rounded-lg bg-stone-100 px-2.5 py-1 text-xs font-medium text-stone-500 transition hover:bg-stone-200 dark:bg-stone-700 dark:hover:bg-stone-600"
            style={{ height: 28 }}
          >
            Ignore
          </button>
        </div>
      </div>
    </button>
  );
}

const FILTER_CHIPS = ['grammar', 'spelling', 'style'];
const avgSentLen = (stats) => stats.sentence_count > 0 ? Math.round(stats.word_count / stats.sentence_count) : 0;
const readability = (avg) => avg <= 12 ? 'Simple' : avg <= 20 ? 'Moderate' : 'Complex';

function IgnoreListInput({ onAdd }) {
  const [value, setValue] = useState('');
  const handleSubmit = (e) => {
    e.preventDefault();
    if (value.trim()) { onAdd?.(value.trim()); setValue(''); }
  };
  return (
    <form onSubmit={handleSubmit} className="flex gap-2">
      <input
        value={value}
        onChange={e => setValue(e.target.value)}
        placeholder="Add word to ignore…"
        className="flex-1 rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm outline-none focus:border-teal-400 dark:border-stone-700 dark:bg-stone-800 dark:text-stone-100"
        style={{ fontFamily: 'Noto Sans Devanagari, sans-serif' }}
      />
      <button type="submit" disabled={!value.trim()}
        className="rounded-xl bg-amber-500 px-3 py-2 text-sm font-bold text-white transition hover:bg-amber-600 disabled:opacity-40">
        Add
      </button>
    </form>
  );
}

function Sidebar({ errors, stats, score, onSelectError, onFix, onIgnore, onViewAll, ignoreList = [], onRemoveFromIgnoreList, onClearIgnoreList, onAddWordManually }) {
  const [activeTab, setActiveTab] = useState('errors');
  const [filter, setFilter] = useState(null);
  const [navIndex, setNavIndex] = useState(0);

  const visibleErrors = filter ? errors.filter(e => e.type === filter) : errors;

  const grouped = { grammar: [], spelling: [], style: [] };
  visibleErrors.forEach(e => { grouped[e.type] ??= []; grouped[e.type].push(e); });

  const avgLen = avgSentLen(stats);

  return (
    <aside className="flex flex-col rounded-[2rem] border border-stone-200/80 bg-white/80 p-5 shadow-xl backdrop-blur dark:border-stone-700 dark:bg-stone-900/70 gap-4">

      {/* Score Ring */}
      <div className="rounded-[1.5rem] bg-stone-50/80 p-4 dark:bg-stone-800/80">
        <ScoreRing score={score} />
        {/* Mini pills */}
        <div className="flex justify-center gap-2 mt-3">
          {[
            { label: `${grouped.grammar?.length ?? 0} Grammar`, cls: 'bg-red-100 text-red-700' },
            { label: `${grouped.spelling?.length ?? 0} Spelling`, cls: 'bg-orange-100 text-orange-700' },
            { label: `${grouped.style?.length ?? 0} Style`, cls: 'bg-blue-100 text-blue-700' },
          ].map(p => (
            <span key={p.label} className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${p.cls} transition-all duration-300`}>
              {p.label}
            </span>
          ))}
        </div>
      </div>



      {/* Tabs */}
      <div className="flex rounded-xl border border-stone-200 dark:border-stone-700 overflow-hidden">
        {['errors', 'suggestions', 'ignored'].map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`flex-1 py-2 text-xs font-semibold capitalize transition ${activeTab === tab ? 'bg-teal-600 text-white' : 'text-stone-500 hover:bg-stone-50 dark:hover:bg-stone-800'}`}
          >
            {tab === 'ignored' ? `📌 List${ignoreList.length ? ` (${ignoreList.length})` : ''}` : tab}
          </button>
        ))}
      </div>

      {activeTab === 'errors' && (
        <>
          {/* Filter chips */}
          <div className="flex gap-2">
            {FILTER_CHIPS.map(type => (
              <button
                key={type}
                onClick={() => setFilter(filter === type ? null : type)}
                className={`rounded-full px-3 py-1 text-xs font-semibold transition border capitalize ${filter === type
                  ? 'bg-teal-600 text-white border-teal-600'
                  : 'border-stone-300 text-stone-600 dark:border-stone-600 dark:text-stone-400 hover:border-teal-400'}`}
              >
                {type}
              </button>
            ))}
          </div>

          {/* Error cards */}
          <div className="flex-1 space-y-3 overflow-y-auto">
            {/* View all button */}
            {errors.length > 0 && (
              <button onClick={onViewAll} className="w-full text-xs text-teal-600 dark:text-teal-400 hover:underline text-right">
                View full report →
              </button>
            )}
            {['grammar', 'spelling', 'style'].map(type => (
              grouped[type]?.length > 0 && (
                <div key={type}>
                  <div className="mb-1 flex items-center gap-2">
                    <h3 className={`text-xs font-bold uppercase tracking-wider ${TYPE_CONFIG[type]?.color}`}>
                      {TYPE_CONFIG[type]?.label}
                    </h3>
                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${TYPE_CONFIG[type]?.pill} transition-all duration-300 animate-pulse-badge`}>
                      {grouped[type].length}
                    </span>
                  </div>
                  <div className="space-y-2">
                    {grouped[type].map(error => (
                      <ErrorCard key={error.id} error={error} onSelect={onSelectError} onFix={onFix} onIgnore={onIgnore} />
                    ))}
                  </div>
                </div>
              )
            ))}
            {visibleErrors.length === 0 && (
              <div className="py-8 text-center text-stone-400 dark:text-stone-600">
                <div className="text-3xl mb-2">✅</div>
                <p className="text-sm">No {filter ?? ''} errors found</p>
              </div>
            )}
          </div>

          {/* Error Navigation */}
          {errors.length > 1 && (
            <div className="flex items-center justify-center gap-3 border-t border-stone-100 pt-3 dark:border-stone-800">
              <button
                onClick={() => { const i = Math.max(0, navIndex - 1); setNavIndex(i); onSelectError(errors[i]?.id); }}
                disabled={navIndex === 0}
                className="rounded-full px-3 py-1 text-sm disabled:opacity-30 hover:bg-stone-100 dark:hover:bg-stone-800 transition"
              >◀</button>
              <span className="text-xs text-stone-500">Error {navIndex + 1} of {errors.length}</span>
              <button
                onClick={() => { const i = Math.min(errors.length - 1, navIndex + 1); setNavIndex(i); onSelectError(errors[i]?.id); }}
                disabled={navIndex === errors.length - 1}
                className="rounded-full px-3 py-1 text-sm disabled:opacity-30 hover:bg-stone-100 dark:hover:bg-stone-800 transition"
              >▶</button>
            </div>
          )}
        </>
      )}

      {activeTab === 'suggestions' && (
        <div className="flex-1 space-y-3 overflow-y-auto">
          {errors.filter(e => e.type === 'style' && e.suggestions?.length).length === 0
            ? <div className="py-8 text-center text-stone-400 text-sm">No style suggestions yet</div>
            : errors.filter(e => e.type === 'style' && e.suggestions?.length).map(error => (
              <div key={error.id} className="rounded-xl border border-blue-200 bg-blue-50 p-3 dark:bg-blue-900/20 dark:border-blue-700">
                <p className="text-sm text-stone-700 dark:text-stone-300 line-through">{error.original}</p>
                <p className="text-sm font-medium text-blue-700 dark:text-blue-300 mt-1">→ {error.suggestions[0]}</p>
                <button
                  onClick={() => onFix(error.id, error.suggestions[0])}
                  className="mt-2 rounded-lg bg-blue-500 px-3 py-1 text-xs font-bold text-white hover:bg-blue-600 transition"
                >Apply</button>
              </div>
            ))
          }
        </div>
      )}

      {activeTab === 'ignored' && (
        <div className="flex-1 space-y-3 overflow-y-auto">
          <IgnoreListInput onAdd={onAddWordManually} />
          {ignoreList.length === 0 ? (
            <div className="py-8 text-center">
              <div className="text-3xl mb-2">📌</div>
              <p className="text-sm font-medium text-stone-500">No ignored words yet</p>
              <p className="text-xs mt-1 text-stone-400">Click "Always ignore" on any error tooltip to add proper nouns like names here.</p>
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between">
                <p className="text-xs text-stone-500">{ignoreList.length} word{ignoreList.length !== 1 ? 's' : ''} ignored</p>
                <button onClick={onClearIgnoreList} className="text-xs text-red-400 hover:text-red-600 transition">Clear all</button>
              </div>
              <div className="flex flex-wrap gap-2">
                {ignoreList.map(word => (
                  <div key={word} className="flex items-center gap-1.5 rounded-full bg-amber-50 border border-amber-200 pl-3 pr-1.5 py-1 text-sm font-medium text-amber-800 dark:bg-amber-900/20 dark:border-amber-700 dark:text-amber-300">
                    <span>{word}</span>
                    <button
                      onClick={() => onRemoveFromIgnoreList(word)}
                      className="flex h-4 w-4 items-center justify-center rounded-full bg-amber-200 text-amber-700 hover:bg-red-200 hover:text-red-700 text-xs transition"
                      title={`Remove "${word}" from ignore list`}
                    >✕</button>
                  </div>
                ))}
              </div>
              <p className="text-xs text-stone-400 pt-1">These words won't be flagged as errors. Ideal for proper nouns — names like राहुल, रीना, etc.</p>
            </>
          )}
        </div>
      )}

      {/* Stats Footer */}

      <div className="rounded-[1.25rem] border border-stone-200 bg-stone-50/80 p-4 text-xs text-stone-600 dark:border-stone-700 dark:bg-stone-800/60 dark:text-stone-300">
        <div className="grid grid-cols-2 gap-x-4 gap-y-1.5">
          {[
            ['Words', stats.word_count],
            ['Sentences', stats.sentence_count],
            ['Total Errors', stats.total_errors],
            ['Avg Sent Len', `${avgLen} words`],
            ['Readability', readability(avgLen)],
          ].map(([label, value]) => (
            <div key={label} className="flex items-center justify-between">
              <span>{label}</span>
              <span className="font-semibold">{value}</span>
            </div>
          ))}
        </div>
      </div>
    </aside>
  );
}

export default Sidebar;
