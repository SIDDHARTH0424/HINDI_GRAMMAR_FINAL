import { useEffect, useRef, useState } from 'react';
import Editor from './components/Editor';
import Sidebar from './components/Sidebar';
import Tooltip from './components/Tooltip';
import ReportModal from './components/ReportModal';
import { useGrammarCheck } from './hooks/useGrammarCheck';
import { useIgnoreList } from './hooks/useIgnoreList';

const INITIAL_TEXT = 'वे जाता है. अच्छा लड़की घर में जाना चाहती है';

function App() {
  const editorRef = useRef(null);
  const [darkMode, setDarkMode] = useState(false);
  const [isReportOpen, setIsReportOpen] = useState(false);
  const [activeErrorId, setActiveErrorId] = useState(null);
  const [tooltipPosition, setTooltipPosition] = useState(null);
  const [ignoredIds, setIgnoredIds] = useState(new Set());
  const [activeFilter, setActiveFilter] = useState(null);

  const {
    text, setText, errors: allErrors, loading, score, stats,
    applyFix, applyFixAll, undo, redo, clearAll, recheckNow,
    canUndo, canRedo, toast, dismissToast,
  } = useGrammarCheck(INITIAL_TEXT);

  const { ignoreList, addWord, removeWord, clearList, isIgnored } = useIgnoreList();

  // Filter out both session-ignored and permanently-ignored words
  const errors = allErrors.filter(e => !ignoredIds.has(e.id) && !isIgnored(e.original));
  const activeError = errors.find(e => e.id === activeErrorId) ?? null;

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
  }, [darkMode]);

  const handleHoverError = (errorId, position) => {
    if (!errorId) { if (!activeErrorId) setTooltipPosition(null); return; }
    setActiveErrorId(errorId);
    setTooltipPosition(position);
  };

  const handleSelectError = (errorId, position) => {
    setActiveErrorId(errorId);
    setTooltipPosition(position);
  };

  const handleApplyFix = async (errorId, suggestion) => {
    await applyFix(errorId, suggestion);
    setTooltipPosition(null);
    setActiveErrorId(null);
    editorRef.current?.focus();
  };

  const handleSidebarSelect = (errorId) => {
    setActiveErrorId(errorId);
    const position = editorRef.current?.scrollToError(errorId) ?? null;
    setTooltipPosition(position);
  };

  const handleIgnore = (errorId) => {
    setIgnoredIds(prev => new Set([...prev, errorId]));
    if (activeErrorId === errorId) { setActiveErrorId(null); setTooltipPosition(null); }
  };

  const handleApplyAllSafe = async () => {
    await applyFixAll();
    setTooltipPosition(null);
    setActiveErrorId(null);
    editorRef.current?.focus();
  };

  const scoreColor = score >= 81 ? '#1D9E75' : score >= 61 ? '#EF9F27' : '#E24B4A';
  const statusPulse = loading ? 'animate-pulse text-blue-500' : 'text-emerald-500';

  return (
    <div>
      <div className="min-h-screen px-4 py-6 text-stone-900 transition dark:text-stone-100 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl">

          {/* Header */}
          <header className="mb-6 rounded-[2rem] border border-stone-200/80 bg-white/75 p-5 shadow-xl backdrop-blur dark:border-stone-700 dark:bg-stone-900/70">
            <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              {/* Title */}
              <div>
                <p className="text-xs uppercase tracking-[0.3em] text-teal-700 dark:text-teal-300 font-semibold">
                  Offline Hindi Writing Assistant
                </p>
                <h1 className="mt-1 text-3xl font-bold sm:text-4xl">Hindi Grammar Checker</h1>
              </div>

              {/* Right controls */}
              <div className="flex flex-wrap items-center gap-3">
                {/* Score pill */}
                <div
                  className="rounded-full px-4 py-2 text-sm font-bold border-2 transition-all"
                  style={{ color: scoreColor, borderColor: scoreColor, background: scoreColor + '18' }}
                >
                  Score {score}
                </div>

                {/* Status indicator */}
                <div className="flex items-center gap-2 rounded-full bg-stone-100 px-4 py-2 text-sm dark:bg-stone-800">
                  <span className={`inline-block w-2 h-2 rounded-full ${statusPulse}`} />
                  {loading ? 'Processing…' : 'Ready'}
                </div>

                {/* Dark mode toggle */}
                <button
                  type="button"
                  onClick={() => setDarkMode(v => !v)}
                  className="rounded-full border border-stone-300 px-4 py-2 text-sm font-medium transition hover:border-teal-500 hover:text-teal-700 dark:border-stone-600 dark:hover:text-teal-300"
                >
                  {darkMode ? '☀️ Light' : '🌙 Dark'}
                </button>
              </div>
            </div>
          </header>

          {/* Main layout */}
          <main className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,7fr)_minmax(320px,3fr)]">
            <Editor
              ref={editorRef}
              text={text}
              errors={errors}
              loading={loading}
              activeErrorId={activeErrorId}
              activeFilter={activeFilter}
              onTextChange={setText}
              onHoverError={handleHoverError}
              onSelectError={handleSelectError}
              onUndo={undo}
              onRedo={redo}
              onClear={clearAll}
              onRecheck={recheckNow}
              canUndo={canUndo}
              canRedo={canRedo}
            />
            <Sidebar
              errors={errors}
              stats={stats}
              score={score}
              onSelectError={handleSidebarSelect}
              onFix={handleApplyFix}
              onIgnore={handleIgnore}
              onApplyAllSafe={handleApplyAllSafe}
              onViewAll={() => setIsReportOpen(true)}
              ignoreList={ignoreList}
              onRemoveFromIgnoreList={removeWord}
              onClearIgnoreList={clearList}
              onAddWordManually={addWord}
            />
          </main>
        </div>
      </div>

      {/* Tooltip */}
      <Tooltip
        error={activeError}
        position={tooltipPosition}
        onApply={handleApplyFix}
        onClose={() => { setActiveErrorId(null); setTooltipPosition(null); }}
        onIgnore={handleIgnore}
        onAddToIgnoreList={addWord}
      />

      {/* Report Modal */}
      {isReportOpen && (
        <ReportModal errors={errors} stats={stats} onClose={() => setIsReportOpen(false)} />
      )}

      {/* Toast */}
      {toast && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 flex items-center gap-3 rounded-2xl bg-stone-900 text-white px-5 py-3 shadow-2xl text-sm font-medium"
          style={{ animation: 'tooltip-in 200ms ease' }}>
          ✅ {toast.message}
          <button onClick={() => { undo(); dismissToast(); }} className="underline text-teal-300 hover:text-teal-200">
            {toast.undoText}
          </button>
          <button onClick={dismissToast} className="text-stone-400 hover:text-white ml-1">✕</button>
        </div>
      )}
    </div>
  );
}

export default App;
