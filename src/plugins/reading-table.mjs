const elements = (node, tag) => node.children?.filter((child) => child.tagName === tag) ?? [];
const textOf = (node) => node.value ?? (node.children ?? []).map(textOf).join('');
const cellsOf = (row) => row.children.filter((child) => child.type === 'element');
const unmerged = (cell) => !cell.properties.colSpan && !cell.properties.rowSpan;
const div = (className, properties, child) => ({
  type: 'element', tagName: 'div', properties: { className: [className], ...properties }, children: [child],
});

/** Only reflow tables whose individual values have an unambiguous field name. */
function recordColumns(table, headers, rows) {
  if (headers.length !== 1 || !rows.length || elements(table, 'tfoot').length) return [];
  const columns = cellsOf(headers[0]);
  if (!columns.every((cell) => cell.tagName === 'th' && unmerged(cell) && textOf(cell).trim())) return [];

  const rectangular = rows.every((row) => {
    const cells = cellsOf(row);
    return cells.length === columns.length && cells.every((cell) => cell.tagName === 'td' && unmerged(cell));
  });
  return rectangular ? columns : [];
}

/** Estimate reading space in rem. Short numbers, names and descriptive text need different widths. */
function columnWidth(length) {
  if (length <= 8) return 4.5;
  return length <= 20 ? 7 : 12;
}

export function wrapReadingTable(table) {
  const heads = elements(table, 'thead');
  const bodies = elements(table, 'tbody');
  const headers = heads.flatMap((head) => elements(head, 'tr'));
  const rows = bodies.flatMap((body) => elements(body, 'tr'));
  const columns = recordColumns(table, headers, rows);
  const labels = columns.map((cell) => textOf(cell).trim());
  const properties = {};
  if (rows.length > 12) properties['data-long'] = '';
  if (columns.length) {
    const lengths = labels.map((label) => label.length);
    // Keep table semantics on engines that infer accessibility roles from CSS display.
    table.properties.role = 'table';
    for (const group of [...heads, ...bodies]) group.properties.role = 'rowgroup';
    headers[0].properties.role = 'row';
    for (const cell of columns) Object.assign(cell.properties, { scope: 'col', role: 'columnheader' });
    for (const row of rows) {
      row.properties.role = 'row';
      cellsOf(row).forEach((cell, i) => {
        const length = textOf(cell).length;
        lengths[i] = Math.max(lengths[i], length);
        Object.assign(cell.properties, { role: 'cell', 'data-label': labels[i] });
        if (length > 64) cell.properties['data-long-field'] = '';
      });
    }
    properties['data-record-width'] = lengths.reduce((sum, length) => sum + columnWidth(length), 0);
  }

  const region = { tabIndex: 0 };
  if (labels.length) Object.assign(region, { role: 'region', ariaLabel: labels.join(' · ') });
  return div('doc-table', properties, div('table-scroll', region, table));
}
