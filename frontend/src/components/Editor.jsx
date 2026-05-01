import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { buildHighlightedHtml } from './Highlight';

const getSelectionOffset = (container) => {
  const selection = window.getSelection();
  if (!selection || selection.rangeCount === 0 || !container.contains(selection.anchorNode)) return null;
  const range = selection.getRangeAt(0).cloneRange();
  range.selectNodeContents(container);
  range.setEnd(selection.anchorNode, selection.anchorOffset);
  return range.toString().length;
};

const restoreSelectionOffset = (container, targetOffset) => {
  if (targetOffset == null) return;
  const selection = window.getSelection();
  if (!selection) return;
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  let currentOffset = 0;
  let node = walker.nextNode();
  while (node) {
    const nextOffset = currentOffset + node.textContent.length;
    if (targetOffset <= nextOffset) {
      const range = document.createRange();
      range.setStart(node, Math.max(0, targetOffset - currentOffset));
      range.collapse(true);
      selection.removeAllRanges();
      selection.addRange(range);
      return;
    }
    currentOffset = nextOffset;
    node = walker.nextNode();
  }
};

const countWords = (t) => t.trim() ? t.trim().split(/\s+/).length : 0;
const countSentences = (t) => t.trim() ? t.split(/[।.!?]+/).filter(s => s.trim()).length : 0;

const Editor = forwardRef(function Editor(
  { text, errors, loading, activeErrorId, onTextChange, onHoverError, onSelectError,
    onUndo, onRedo, onClear, onRecheck, canUndo, canRedo, activeFilter },
  ref
) {
  const editorRef = useRef(null);
  const [progress, setProgress] = useState(0);

  useImperativeHandle(ref, () => ({
    focus() { editorRef.current?.focus(); },
    scrollToError(errorId) {
      const element = editorRef.current?.querySelector(`[data-error-id="${errorId}"]`);
      element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      if (!element) return null;
      const rect = element.getBoundingClientRect();
      return { top: rect.bottom + window.scrollY, left: rect.left + window.scrollX };
    },
  }));

  // Loading progress bar animation
  useEffect(() => {
    if (loading) {
      setProgress(0);
      const interval = setInterval(() => setProgress(p => Math.min(p + 8, 90)), 80);
      return () => clearInterval(interval);
    } else {
      setProgress(100);
      const t = setTimeout(() => setProgress(0), 600);
      return () => clearTimeout(t);
    }
  }, [loading]);

  useEffect(() => {
    const editor = editorRef.current;
    if (!editor) return;
    const selectionOffset = getSelectionOffset(editor);
    const visibleErrors = activeFilter
      ? errors.filter(e => e.type === activeFilter)
      : errors;
    const nextHtml = buildHighlightedHtml(text, visibleErrors, activeErrorId);
    if (editor.innerHTML !== nextHtml) {
      editor.innerHTML = nextHtml;
      restoreSelectionOffset(editor, selectionOffset);
    }
  }, [text, errors, activeErrorId, activeFilter]);

  const handleInput = () => {
    const editor = editorRef.current;
    if (!editor) return;
    onTextChange(editor.innerText.replace(/\u00a0/g, ''));
  };

  const emitErrorFromTarget = (target, callback) => {
    const mark = target?.closest?.('[data-error-id]');
    if (!mark) { callback?.(null, null); return; }
    const errorId = mark.getAttribute('data-error-id');
    const rect = mark.getBoundingClientRect();
    callback?.(errorId, { top: rect.bottom + window.scrollY, left: rect.left + window.scrollX });
  };

  // Keyboard shortcuts
  useEffect(() => {
    const handler = (e) => {
      if (e.ctrlKey && e.key === 'z') { e.preventDefault(); onUndo?.(); }
      if (e.ctrlKey && e.key === 'y') { e.preventDefault(); onRedo?.(); }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onUndo, onRedo]);

  const wordCount = countWords(text);
  const sentCount = countSentences(text);

  const copyText = () => {
    navigator.clipboard.writeText(text);
  };

  const downloadTxt = () => {
    const blob = new Blob([text], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'hindi_corrected.txt'; a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className={`relative flex flex-col rounded-[2rem] border bg-white/85 shadow-2xl backdrop-blur transition dark:bg-stone-900/80 ${loading ? 'pulse-border border-blue-400' : 'border-stone-200/80 dark:border-stone-700'}`}>
      {/* Loading progress bar */}
      <div
        className="absolute top-0 left-0 h-[3px] rounded-t-[2rem] bg-teal-500 transition-all duration-300"
        style={{ width: `${progress}%`, opacity: progress > 0 && progress < 100 ? 1 : 0 }}
      />

      {/* Header */}
      <div className="px-5 pt-5 pb-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold">Editor</h2>
          </div>
          {/* Toolbar */}
          <div className="flex items-center gap-2">
            {/* Undo / Redo */}
            <button onClick={onUndo} disabled={!canUndo} title="Undo (Ctrl+Z)"
              className="rounded-lg p-1.5 text-stone-500 transition hover:bg-stone-100 disabled:opacity-30 dark:hover:bg-stone-800">
              ↩
            </button>
            <button onClick={onRedo} disabled={!canRedo} title="Redo (Ctrl+Y)"
              className="rounded-lg p-1.5 text-stone-500 transition hover:bg-stone-100 disabled:opacity-30 dark:hover:bg-stone-800">
              ↪
            </button>
            <div className="w-px h-5 bg-stone-200 dark:bg-stone-700" />
            {/* Recheck */}
            <button onClick={onRecheck} title="Re-check now"
              className="rounded-lg p-1.5 text-stone-500 transition hover:bg-stone-100 dark:hover:bg-stone-800">
              🔄
            </button>
            {/* Export dropdown */}
            <div className="relative group">
              <button className="rounded-lg px-2 py-1 text-xs font-medium text-stone-600 transition hover:bg-stone-100 dark:text-stone-400 dark:hover:bg-stone-800">
                Export ▾
              </button>
              <div className="absolute right-0 top-full mt-1 hidden w-48 rounded-xl border border-stone-200 bg-white py-1 shadow-xl group-hover:block dark:border-stone-700 dark:bg-stone-900 z-20">
                <button onClick={copyText} className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-stone-50 dark:hover:bg-stone-800">
                  📋 Copy corrected text
                </button>
                <button onClick={downloadTxt} className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-stone-50 dark:hover:bg-stone-800">
                  📄 Download as .txt
                </button>
              </div>
            </div>
            {/* Clear */}
            <button onClick={onClear} title="Clear all text"
              className="rounded-lg p-1.5 text-stone-500 transition hover:bg-red-100 hover:text-red-600 dark:hover:bg-red-900/30">
              🗑
            </button>
          </div>
        </div>

        {/* Stats toolbar */}
        <div className="mt-2 flex items-center gap-4 border-t border-stone-100 pt-2 text-xs text-stone-500 dark:border-stone-800 dark:text-stone-400">
          <span><b className="text-stone-700 dark:text-stone-200">{wordCount}</b> words</span>
          <span><b className="text-stone-700 dark:text-stone-200">{sentCount}</b> sentences</span>
          <span className="ml-auto flex items-center gap-1">🇮🇳 <b>Hindi — Devanagari</b></span>
        </div>
      </div>

      {/* Editing area */}
      <div
        ref={editorRef}
        contentEditable
        suppressContentEditableWarning
        spellCheck={false}
        onInput={handleInput}
        onMouseMove={(e) => emitErrorFromTarget(e.target, onHoverError)}
        onMouseLeave={() => onHoverError(null, null)}
        onClick={(e) => emitErrorFromTarget(e.target, onSelectError)}
        className="min-h-[300px] flex-1 rounded-b-[2rem] p-5 text-[17px] leading-[2.2] outline-none dark:bg-stone-950/40"
        style={{ whiteSpace: 'pre-wrap' }}
        data-placeholder="यहाँ हिंदी टेक्स्ट टाइप करें… / Type or paste Hindi text here"
      />
    </div>
  );
});

export default Editor;
