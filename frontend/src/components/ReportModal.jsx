import { useEffect } from 'react';

function ReportModal({ errors, stats, onClose }) {
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  if (!errors) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-stone-900/40 backdrop-blur-sm dark:bg-stone-950/60">
      <div className="flex max-h-full w-full max-w-4xl flex-col overflow-hidden rounded-[2rem] bg-white shadow-2xl dark:bg-stone-900">
        <div className="flex items-center justify-between border-b border-stone-200 p-6 dark:border-stone-800">
          <div>
            <h2 className="text-2xl font-bold text-stone-800 dark:text-stone-100">Error Report</h2>
            <p className="mt-1 text-sm text-stone-500 dark:text-stone-400">Detailed list of all errors and suggestions</p>
          </div>
          <button
            onClick={onClose}
            className="rounded-full bg-stone-100 p-2 text-stone-500 hover:bg-stone-200 hover:text-stone-800 dark:bg-stone-800 dark:text-stone-400 dark:hover:bg-stone-700 dark:hover:text-stone-100 transition"
          >
            <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
        
        <div className="flex-1 overflow-y-auto p-6">
          <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="rounded-2xl border border-stone-100 bg-stone-50 p-4 text-center dark:border-stone-800 dark:bg-stone-800/50">
              <div className="text-sm text-stone-500">Score</div>
              <div className="mt-1 text-2xl font-bold text-teal-600 dark:text-teal-400">{stats.score}</div>
            </div>
            <div className="rounded-2xl border border-stone-100 bg-stone-50 p-4 text-center dark:border-stone-800 dark:bg-stone-800/50">
              <div className="text-sm text-stone-500">Total Errors</div>
              <div className="mt-1 text-2xl font-bold text-rose-600 dark:text-rose-400">{stats.total_errors}</div>
            </div>
            <div className="rounded-2xl border border-stone-100 bg-stone-50 p-4 text-center dark:border-stone-800 dark:bg-stone-800/50">
              <div className="text-sm text-stone-500">Words</div>
              <div className="mt-1 text-2xl font-bold text-stone-800 dark:text-stone-200">{stats.word_count}</div>
            </div>
            <div className="rounded-2xl border border-stone-100 bg-stone-50 p-4 text-center dark:border-stone-800 dark:bg-stone-800/50">
              <div className="text-sm text-stone-500">Sentences</div>
              <div className="mt-1 text-2xl font-bold text-stone-800 dark:text-stone-200">{stats.sentence_count}</div>
            </div>
          </div>

          {errors.length === 0 ? (
            <div className="flex h-32 items-center justify-center rounded-2xl border border-dashed border-stone-200 bg-stone-50 text-stone-500 dark:border-stone-800 dark:bg-stone-900/50">
              No errors found. Your text is perfect!
            </div>
          ) : (
            <div className="overflow-hidden rounded-2xl border border-stone-200 dark:border-stone-800">
              <table className="min-w-full divide-y divide-stone-200 text-left text-sm dark:divide-stone-800">
                <thead className="bg-stone-50 dark:bg-stone-800/50">
                  <tr>
                    <th className="px-4 py-3 font-semibold text-stone-600 dark:text-stone-300">Type</th>
                    <th className="px-4 py-3 font-semibold text-stone-600 dark:text-stone-300">Error</th>
                    <th className="px-4 py-3 font-semibold text-stone-600 dark:text-stone-300">Suggestions</th>
                    <th className="px-4 py-3 font-semibold text-stone-600 dark:text-stone-300">Message</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200 bg-white dark:divide-stone-800 dark:bg-stone-900">
                  {errors.map((error) => (
                    <tr key={error.id} className="transition hover:bg-stone-50 dark:hover:bg-stone-800/30">
                      <td className="whitespace-nowrap px-4 py-3">
                        <span className={`inline-flex rounded-full px-2 py-1 text-xs font-medium ${
                          error.type === 'grammar' ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300' :
                          error.type === 'spelling' ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300' :
                          'bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-300'
                        }`}>
                          {error.type === 'grammar' ? 'Grammar' : error.type === 'spelling' ? 'Spelling' : 'Style'}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-medium text-rose-600 dark:text-rose-400">
                        {error.original}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1">
                          {error.suggestions && error.suggestions.length > 0 ? (
                            error.suggestions.map((s, i) => (
                              <span key={i} className="rounded-md bg-teal-50 px-2 py-1 text-xs font-semibold text-teal-700 dark:bg-teal-500/20 dark:text-teal-300">
                                {s || 'Remove'}
                              </span>
                            ))
                          ) : (
                            <span className="text-stone-400">-</span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-stone-600 dark:text-stone-300">
                        {error.message}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
        
        <div className="border-t border-stone-200 bg-stone-50 p-6 text-right dark:border-stone-800 dark:bg-stone-800/20">
          <button
            onClick={onClose}
            className="rounded-full bg-stone-900 px-6 py-2 text-sm font-medium text-white transition hover:bg-stone-800 dark:bg-stone-100 dark:text-stone-900 dark:hover:bg-stone-200"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

export default ReportModal;
