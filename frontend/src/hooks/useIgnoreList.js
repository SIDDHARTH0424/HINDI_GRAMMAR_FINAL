import { useCallback, useEffect, useState } from 'react';

const STORAGE_KEY = 'hegc_ignore_list';

export function useIgnoreList() {
  const [ignoreList, setIgnoreList] = useState(() => {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      return stored ? JSON.parse(stored) : [];
    } catch {
      return [];
    }
  });

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(ignoreList));
  }, [ignoreList]);

  const addWord = useCallback((word) => {
    const w = word?.trim();
    if (!w) return;
    setIgnoreList(prev => prev.includes(w) ? prev : [...prev, w]);
  }, []);

  const removeWord = useCallback((word) => {
    setIgnoreList(prev => prev.filter(w => w !== word));
  }, []);

  const clearList = useCallback(() => setIgnoreList([]), []);

  const isIgnored = useCallback((word) => ignoreList.includes(word?.trim()), [ignoreList]);

  return { ignoreList, addWord, removeWord, clearList, isIgnored };
}
