import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Plus, Search, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { api, buildQuery } from '../../lib/api.js';
import { useResource } from '../../lib/hooks.js';
import DataTable from '../../components/DataTable.jsx';
import BookThumb from '../../components/BookThumb.jsx';
import {
  Button,
  Card,
  PageHeader,
  Pagination,
  StatusPill,
  StockBadge,
  inputClass,
  selectClass,
} from '../../components/ui.jsx';
import {
  BOOK_FORMAT_LABELS,
  formatDate,
  formatMoney,
  pluralize,
} from '../../lib/format.js';
import BulkConfirmDialog, { BULK_ACTIONS } from './BulkConfirmDialog.jsx';

const DEFAULT_SORT = '-updated_at';

export default function BooksListPage() {
  const { can } = useAuth();
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const q = searchParams.get('q') || '';
  const status = searchParams.get('status') || '';
  const format = searchParams.get('format') || '';
  const language = searchParams.get('language') || '';
  const subscription = searchParams.get('subscription_eligible') || '';
  const stockLevel = searchParams.get('stock_level') || '';
  const priceState = searchParams.get('price_state') || '';
  const sort = searchParams.get('sort') || DEFAULT_SORT;
  const page = Math.max(1, Number(searchParams.get('page') || 1));

  const [searchInput, setSearchInput] = useState(q);
  const [selected, setSelected] = useState(() => new Map());
  const [bulkAction, setBulkAction] = useState(null);

  const updateParams = useCallback(
    (patch) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        Object.entries(patch).forEach(([key, value]) => {
          if (value === undefined || value === null || value === '') next.delete(key);
          else next.set(key, String(value));
        });
        return next;
      });
    },
    [setSearchParams]
  );

  useEffect(() => {
    setSearchInput(q);
  }, [q]);

  useEffect(() => {
    if (searchInput === q) return undefined;
    const timer = window.setTimeout(() => {
      updateParams({ q: searchInput || undefined, page: undefined });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput, q, updateParams]);

  const apiQuery = buildQuery({
    search: q || undefined,
    status: status || undefined,
    format: format || undefined,
    language: language || undefined,
    subscription_eligible: subscription || undefined,
    stock_level: stockLevel || undefined,
    price_state: priceState || undefined,
    sort,
    page,
    page_size: 25,
  });

  const list = useResource(() => api.get(`/books/${apiQuery}`), [apiQuery]);
  const meta = useResource(() => api.get('/books/meta/'), []);

  useEffect(() => {
    setSelected(new Map());
  }, [apiQuery]);

  const rows = list.data?.results || [];
  const selectedIds = useMemo(() => new Set(selected.keys()), [selected]);

  const toggleRow = (row, checked) => {
    setSelected((prev) => {
      const next = new Map(prev);
      if (checked) next.set(row.id, row);
      else next.delete(row.id);
      return next;
    });
  };

  const toggleAll = (checked) => {
    setSelected((prev) => {
      const next = new Map(prev);
      rows.forEach((row) => {
        if (checked) next.set(row.id, row);
        else next.delete(row.id);
      });
      return next;
    });
  };

  const clearFilters = () => {
    setSearchInput('');
    setSearchParams(new URLSearchParams());
  };

  const hasFilters =
    q || status || format || language || subscription || stockLevel || priceState;

  const columns = [
    {
      key: 'cover',
      label: 'Cover',
      render: (book) => <BookThumb src={book.coverUrl} title={book.title} />,
    },
    {
      key: 'title',
      label: 'Title',
      sortKey: 'title',
      render: (book) => (
        <div className="max-w-[280px]">
          <Link
            to={`/books/${book.id}`}
            className="font-medium text-forest hover:underline"
          >
            {book.title}
          </Link>
          <div className="mt-0.5 truncate text-xs text-ink-mute">{book.slug}</div>
        </div>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      sortKey: 'status',
      render: (book) => <StatusPill status={book.status} />,
    },
    {
      key: 'format',
      label: 'Format',
      render: (book) => BOOK_FORMAT_LABELS[book.format] || book.format,
    },
    {
      key: 'price',
      label: 'Price',
      sortKey: 'price',
      render: (book) => (
        <span className="whitespace-nowrap">{formatMoney(book.price)}</span>
      ),
    },
    {
      key: 'stock',
      label: 'Stock',
      sortKey: 'stock',
      render: (book) => <StockBadge stock={book.stock} />,
    },
    {
      key: 'categories',
      label: 'Categories',
      render: (book) => {
        const names = (book.categories || []).map((category) => category.name);
        if (!names.length) return <span className="text-ink-mute">—</span>;
        const shown = names.slice(0, 2).join(', ');
        return (
          <span className="text-xs text-ink-soft">
            {shown}
            {names.length > 2 ? ` +${names.length - 2}` : ''}
          </span>
        );
      },
    },
    {
      key: 'updatedAt',
      label: 'Updated',
      sortKey: 'updated_at',
      render: (book) => (
        <span className="whitespace-nowrap text-xs text-ink-soft">
          {formatDate(book.updatedAt)}
        </span>
      ),
    },
  ];

  const handleBulkDone = (result) => {
    const actionLabel = bulkAction?.label || 'Bulk action';
    toast.success(`${actionLabel}: ${pluralize(result.updated, 'book')} updated.`);
    (result.warnings || []).forEach((warning) => toast.warning(warning));
    setBulkAction(null);
    setSelected(new Map());
    list.reload();
  };

  return (
    <div>
      <PageHeader
        eyebrow="Catalog"
        title="Books"
        description="Search the catalogue, filter inventory gaps, and run bulk stock, price, or status updates."
        actions={
          can('books', 'add') ? (
            <Link
              to="/books/new"
              className="inline-flex items-center gap-1.5 rounded-[4px] bg-forest px-3.5 py-2 text-sm font-medium text-paper hover:bg-forest-deep"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              New book
            </Link>
          ) : null
        }
      />

      <Card className="mb-4 p-4">
        <div className="flex flex-col gap-3">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-mute"
              aria-hidden="true"
            />
            <input
              type="search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search title, ISBN, slug, author, or publisher…"
              className={`${inputClass} pl-9`}
              aria-label="Search books"
            />
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
            <select
              aria-label="Filter by status"
              value={status}
              onChange={(event) =>
                updateParams({ status: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">All statuses</option>
              {(meta.data?.statuses || []).map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by format"
              value={format}
              onChange={(event) =>
                updateParams({ format: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">All formats</option>
              {(meta.data?.formats || []).map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by language"
              value={language}
              onChange={(event) =>
                updateParams({ language: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">All languages</option>
              {(meta.data?.languages || []).map((item) => (
                <option key={item.code} value={item.code}>
                  {item.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by stock level"
              value={stockLevel}
              onChange={(event) =>
                updateParams({ stock_level: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">Any stock</option>
              <option value="all_low">Low or out (≤5)</option>
              <option value="out">Out of stock (0)</option>
              <option value="low">Low stock (1–5)</option>
              <option value="in">In stock (6+)</option>
            </select>
            <select
              aria-label="Filter by price"
              value={priceState}
              onChange={(event) =>
                updateParams({ price_state: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">Any price</option>
              <option value="missing">Missing price</option>
              <option value="priced">Has price</option>
            </select>
            <select
              aria-label="Filter by subscription eligibility"
              value={subscription}
              onChange={(event) =>
                updateParams({
                  subscription_eligible: event.target.value || undefined,
                  page: undefined,
                })
              }
              className={selectClass}
            >
              <option value="">Subscription: any</option>
              <option value="true">Eligible</option>
              <option value="false">Not eligible</option>
            </select>
          </div>
          {hasFilters && (
            <div>
              <button
                type="button"
                onClick={clearFilters}
                className="inline-flex items-center gap-1 text-xs font-medium text-forest hover:underline"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Clear filters
              </button>
            </div>
          )}
        </div>
      </Card>

      {selected.size > 0 && (
        <div className="mb-4 flex flex-col gap-2 rounded-md border border-forest/30 bg-[#EEF3EC] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <span className="text-sm font-medium text-forest">
            {pluralize(selected.size, 'book')} selected
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {BULK_ACTIONS.map((item) => (
              <Button
                key={item.action}
                variant="secondary"
                size="sm"
                onClick={() => setBulkAction(item)}
              >
                {item.label}
              </Button>
            ))}
            <Button variant="ghost" size="sm" onClick={() => setSelected(new Map())}>
              Clear
            </Button>
          </div>
        </div>
      )}

      <Card className="overflow-hidden p-0">
        <DataTable
          columns={columns}
          rows={rows}
          loading={list.loading}
          error={list.error}
          onRetry={list.reload}
          emptyMessage="No books match these filters."
          selectable={can('books', 'change')}
          selectedIds={selectedIds}
          onToggleRow={toggleRow}
          onToggleAll={toggleAll}
          sort={sort}
          onSort={(nextSort) => updateParams({ sort: nextSort, page: undefined })}
        />
        {list.data && (
          <Pagination
            page={list.data.page}
            totalPages={list.data.totalPages}
            count={list.data.count}
            pageSize={list.data.pageSize}
            onChange={(nextPage) =>
              updateParams({ page: nextPage > 1 ? nextPage : undefined })
            }
          />
        )}
      </Card>

      <BulkConfirmDialog
        action={bulkAction}
        ids={[...selected.keys()]}
        onClose={() => setBulkAction(null)}
        onDone={handleBulkDone}
      />
    </div>
  );
}
