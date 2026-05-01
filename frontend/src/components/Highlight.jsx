const escapeHtml = (value = '') =>
  value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');

export const buildHighlightedHtml = (text, errors = [], activeErrorId = null) => {
  if (!text) {
    return '';
  }

  const orderedErrors = [...errors].sort((a, b) => a.start - b.start);
  let cursor = 0;
  let html = '';

  orderedErrors.forEach((error) => {
    const start = Math.max(0, Number(error.start ?? 0));
    const end = Math.max(start, Number(error.end ?? start));
    if (start < cursor || start > text.length) {
      return;
    }

    html += escapeHtml(text.slice(cursor, start));
    const fragment = text.slice(start, end) || text.slice(start, start + 1);
    html += `<mark class="error-mark" data-kind="${escapeHtml(error.type)}" data-error-id="${escapeHtml(
      error.id
    )}" data-active="${String(error.id === activeErrorId)}">${escapeHtml(fragment)}</mark>`;
    cursor = end;
  });

  html += escapeHtml(text.slice(cursor));
  return html.replace(/\n/g, '<br />');
};

export default buildHighlightedHtml;
