type TableLayout = 'table' | 'records' | 'compare';

function setLayout(frame: HTMLElement, layout: TableLayout): void {
  if (frame.dataset.layout === layout) return;
  frame.dataset.layout = layout;
  const scrollable = layout === 'compare' || (layout === 'table' && frame.hasAttribute('data-long'));
  frame.querySelector<HTMLElement>('.table-scroll')!.tabIndex = scrollable ? 0 : -1;
}

/** Switch on the article column's width. Keep one DOM table for links, selection, find and print. */
export function initReadingTables(): void {
  const frames = document.querySelectorAll<HTMLElement>('.doc-table[data-record-width]');
  if (!frames.length || !('ResizeObserver' in window)) return;

  const zh = document.documentElement.lang === 'zh-CN';
  const observer = new ResizeObserver((entries) => {
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
    for (const entry of entries) {
      const frame = entry.target as HTMLElement;
      const compact = entry.contentRect.width < Number(frame.dataset.recordWidth) * rem;
      const compare = frame.querySelector<HTMLInputElement>('.table-tools input')!;
      setLayout(frame, compact ? (compare.checked ? 'compare' : 'records') : 'table');
    }
  });

  frames.forEach((frame, index) => {
    const scroller = frame.querySelector<HTMLElement>('.table-scroll')!;
    const table = scroller.querySelector('table')!;
    const rows = Array.from(table.tBodies).reduce((sum, body) => sum + body.rows.length, 0);
    const columns = table.tHead!.rows[0].cells.length;
    const tools = document.createElement('div');
    tools.className = 'table-tools';
    const count = document.createElement('span');
    count.textContent = zh ? `${rows} 行 · ${columns} 列` : `${rows} rows · ${columns} columns`;
    const label = document.createElement('label');
    const compare = document.createElement('input');
    compare.type = 'checkbox';
    scroller.id = `doc-table-${index + 1}`;
    compare.setAttribute('aria-controls', scroller.id);
    compare.addEventListener('change', () => {
      setLayout(frame, compare.checked ? 'compare' : 'records');
    });
    label.append(compare, zh ? '横向对照' : 'Compare columns');
    tools.append(count, label);
    frame.prepend(tools);
    scroller.style.setProperty('--comparison-width', `${frame.dataset.recordWidth}rem`);
    observer.observe(frame);
  });
}
