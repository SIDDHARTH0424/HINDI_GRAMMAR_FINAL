import { useCallback, useEffect, useRef, useState } from 'react';
import axios from 'axios';

const api = axios.create({ baseURL: 'http://localhost:8000' });

const defaultStats = { word_count: 0, sentence_count: 0, total_errors: 0, score: 100 };

export function useGrammarCheck(initialText = '') {
  const [text, setText] = useState(initialText);
  const [errors, setErrors] = useState([]);
  const [loading, setLoading] = useState(false);
  const [score, setScore] = useState(100);
  const [stats, setStats] = useState(defaultStats);
  const [history, setHistory] = useState([initialText]);
  const [historyIndex, setHistoryIndex] = useState(0);
  const [toast, setToast] = useState(null);
  const debounceRef = useRef(null);

  useEffect(() => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    debounceRef.current = window.setTimeout(async () => {
      try {
        setLoading(true);
        const response = await api.post('/check', { text });
        setErrors(response.data.errors ?? []);
        setStats(response.data.stats ?? defaultStats);
        setScore(response.data.stats?.score ?? 100);
        if (response.data.text && response.data.text !== text) setText(response.data.text);
      } catch {
        setErrors([]);
      } finally {
        setLoading(false);
      }
    }, 400);
    return () => { if (debounceRef.current) window.clearTimeout(debounceRef.current); };
  }, [text]);

  const pushHistory = useCallback((newText) => {
    setHistory(prev => {
      const sliced = prev.slice(0, historyIndex + 1);
      return [...sliced, newText];
    });
    setHistoryIndex(prev => prev + 1);
  }, [historyIndex]);

  const applyFix = async (errorId, suggestion) => {
    const response = await api.post('/fix', { text, error_id: errorId, suggestion });
    const fixedText = response.data.fixed_text ?? text;
    pushHistory(fixedText);
    setText(fixedText);
    setToast({ message: 'Fix applied', undoText: 'Undo?' });
    setTimeout(() => setToast(null), 4000);
    return fixedText;
  };

  const applyFixAll = async () => {
    if (!errors?.length) return text;
    setLoading(true);
    try {
      const sorted = [...errors].sort((a, b) => (b.start ?? 0) - (a.start ?? 0));
      let currentText = text;
      for (const error of sorted) {
        if (!error.suggestions?.length) continue;
        const response = await api.post('/fix', { text: currentText, error_id: error.id, suggestion: error.suggestions[0] });
        currentText = response.data.fixed_text ?? currentText;
      }
      pushHistory(currentText);
      setText(currentText);
      setToast({ message: 'All fixes applied', undoText: 'Undo?' });
      setTimeout(() => setToast(null), 4000);
      return currentText;
    } finally {
      setLoading(false);
    }
  };

  const undo = useCallback(() => {
    if (historyIndex <= 0) return;
    const newIndex = historyIndex - 1;
    setHistoryIndex(newIndex);
    setText(history[newIndex]);
  }, [history, historyIndex]);

  const redo = useCallback(() => {
    if (historyIndex >= history.length - 1) return;
    const newIndex = historyIndex + 1;
    setHistoryIndex(newIndex);
    setText(history[newIndex]);
  }, [history, historyIndex]);

  const clearAll = useCallback(() => {
    setText('');
    setErrors([]);
    setStats(defaultStats);
    setScore(100);
    pushHistory('');
  }, [pushHistory]);

  const recheckNow = useCallback(() => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    const t = text;
    (async () => {
      try {
        setLoading(true);
        const response = await api.post('/check', { text: t });
        setErrors(response.data.errors ?? []);
        setStats(response.data.stats ?? defaultStats);
        setScore(response.data.stats?.score ?? 100);
      } catch { setErrors([]); } finally { setLoading(false); }
    })();
  }, [text]);

  return {
    text, setText, errors, setErrors, loading, score, stats,
    applyFix, applyFixAll, undo, redo, clearAll, recheckNow,
    canUndo: historyIndex > 0, canRedo: historyIndex < history.length - 1,
    toast, dismissToast: () => setToast(null),
  };
}

export default useGrammarCheck;
