import { ErrorBanner } from './ui.jsx';

export default function DataTable({
  columns,
  rows = [],
  rowKey = (row) => row.id,
  loading = false,
  error = null,
  onRetry,
  emptyMessage = 'No results.',
  selectable = false,
  selectedIds,
  onToggleRow,
  onToggleAll,
  sort = '',
  onSort,
}) {
  const selected = selectedIds instanceof Set ? selectedIds : new Set(selectedIds || []);
  const allSelected = rows.length > 0 && rows.every((row) => selected.has(rowKey(row)));
  const columnCount = columns.length + (selectable ? 1 : 0);

  const handleSort = (sortKey) => {
    if (!onSort || !sortKey) return;
    onSort(sort === sortKey ? `-${sortKey}` : sortKey);
  };

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-line bg-paper/70 text-[11px] uppercase tracking-[0.06em] text-ink-soft">
            {selectable && (
              <th className="w-10 px-3 py-2.5">
                <input
                  type="checkbox"
                  aria-label="Select all rows on this page"
                  checked={allSelected}
                  onChange={(event) => onToggleAll?.(event.target.checked)}
                />
              </th>
            )}
            {columns.map((column) => {
              const active = column.sortKey && sort === column.sortKey;
              const descending = column.sortKey && sort === `-${column.sortKey}`;
              const direction = active ? ' ▲' : descending ? ' ▼' : '';
              return (
                <th
                  key={column.key}
                  className={`px-3 py-2.5 font-semibold ${column.headerClassName || ''}`}
                >
                  {column.sortKey && onSort ? (
                    <button
                      type="button"
                      onClick={() => handleSort(column.sortKey)}
                      className="inline-flex items-center gap-1 uppercase tracking-[0.06em] hover:text-forest"
                      aria-label={`Sort by ${column.label}`}
                    >
                      {column.label}
                      <span className="text-[9px]" aria-hidden="true">
                        {direction}
                      </span>
                    </button>
                  ) : (
                    column.label
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {error ? (
            <tr>
              <td colSpan={columnCount} className="px-3 py-4">
                <ErrorBanner error={error} onRetry={onRetry} />
              </td>
            </tr>
          ) : null}
          {!error && loading
            ? Array.from({ length: 4 }).map((_, rowIndex) => (
                <tr key={`skeleton-${rowIndex}`} className="border-b border-line/70">
                  {Array.from({ length: columnCount }).map((__, cellIndex) => (
                    <td key={cellIndex} className="px-3 py-3">
                      <div className="h-3.5 w-full max-w-[140px] animate-pulse rounded bg-paper-deep" />
                    </td>
                  ))}
                </tr>
              ))
            : null}
          {!error && !loading && rows.length === 0 ? (
            <tr>
              <td colSpan={columnCount}>
                <div className="px-4 py-10 text-center text-sm italic text-ink-mute">
                  {emptyMessage}
                </div>
              </td>
            </tr>
          ) : null}
          {!error && !loading
            ? rows.map((row) => {
                const key = rowKey(row);
                const isSelected = selected.has(key);
                return (
                  <tr
                    key={key}
                    className={`border-b border-line/70 last:border-b-0 ${
                      isSelected ? 'bg-[#F1F5EE]' : 'hover:bg-paper/60'
                    }`}
                  >
                    {selectable && (
                      <td className="px-3 py-3 align-top">
                        <input
                          type="checkbox"
                          aria-label={`Select row ${key}`}
                          checked={isSelected}
                          onChange={(event) => onToggleRow?.(row, event.target.checked)}
                        />
                      </td>
                    )}
                    {columns.map((column) => (
                      <td
                        key={column.key}
                        className={`px-3 py-3 align-top ${column.className || ''}`}
                      >
                        {column.render ? column.render(row) : row[column.key]}
                      </td>
                    ))}
                  </tr>
                );
              })
            : null}
        </tbody>
      </table>
    </div>
  );
}
