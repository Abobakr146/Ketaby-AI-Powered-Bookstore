import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Search, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { api, buildQuery } from '../../lib/api.js';
import { useResource } from '../../lib/hooks.js';
import DataTable from '../../components/DataTable.jsx';
import { ConfirmDialog } from '../../components/Modal.jsx';
import {
  Button,
  Card,
  PageHeader,
  Pagination,
  Stars,
  StatusPill,
  inputClass,
  selectClass,
} from '../../components/ui.jsx';
import { formatDate, pluralize } from '../../lib/format.js';

const MODERATION_ACTIONS = [
  { action: 'publish', label: 'Publish', danger: false },
  { action: 'pending', label: 'Move to pending', danger: false },
  { action: 'reject', label: 'Reject', danger: true },
];

export default function ReviewsListPage() {
  const { can, refreshNavCounts } = useAuth();
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const q = searchParams.get('q') || '';
  const status = searchParams.get('status') || '';
  const verified = searchParams.get('verified_purchase') || '';
  const rating = searchParams.get('rating') || '';
  const createdAfter = searchParams.get('created_after') || '';
  const sort = searchParams.get('sort') || '';
  const page = Math.max(1, Number(searchParams.get('page') || 1));

  const [searchInput, setSearchInput] = useState(q);
  const [selected, setSelected] = useState(() => new Map());
  const [moderation, setModeration] = useState(null);
  const [busy, setBusy] = useState(false);
  const [dialogError, setDialogError] = useState('');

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
    verified_purchase: verified || undefined,
    rating: rating || undefined,
    created_after: createdAfter || undefined,
    sort: sort || undefined,
    page,
    page_size: 25,
  });
  const list = useResource(() => api.get(`/reviews/${apiQuery}`), [apiQuery]);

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

  const openModeration = (entry) => {
    setDialogError('');
    setModeration(entry);
  };

  const handleModeration = async () => {
    if (!moderation) return;
    setBusy(true);
    setDialogError('');
    try {
      const ids = [...selected.keys()];
      const result = await api.post('/reviews/bulk/', {
        action: moderation.action,
        ids,
      });
      toast.success(
        `${moderation.label}: ${pluralize(result.updated, 'review')} updated.`
      );
      setModeration(null);
      setSelected(new Map());
      await refreshNavCounts();
      list.reload();
    } catch (err) {
      setDialogError(err.message || 'Could not moderate the selected reviews.');
    } finally {
      setBusy(false);
    }
  };

  const hasFilters = q || status || verified || rating || createdAfter;

  const statusTabs = [
    { value: '', label: 'All' },
    { value: 'pending', label: 'Pending' },
    { value: 'published', label: 'Published' },
    { value: 'rejected', label: 'Rejected' },
  ];

  const columns = [
    {
      key: 'id',
      label: 'ID',
      render: (review) => (
        <Link to={`/reviews/${review.id}`} className="font-medium text-forest hover:underline">
          #{review.id}
        </Link>
      ),
    },
    {
      key: 'book',
      label: 'Book',
      render: (review) => (
        <div className="max-w-[200px]">
          <div className="font-medium">{review.book.title}</div>
          <div className="text-xs text-ink-mute">by {review.user.username}</div>
        </div>
      ),
    },
    {
      key: 'rating',
      label: 'Rating',
      sortKey: 'rating',
      render: (review) => <Stars rating={review.rating} />,
    },
    {
      key: 'content',
      label: 'Review',
      render: (review) => (
        <div className="max-w-[260px]">
          <Link
            to={`/reviews/${review.id}`}
            className="font-medium text-forest hover:underline"
          >
            {review.title || 'Untitled review'}
          </Link>
          <p className="mt-0.5 line-clamp-2 text-xs text-ink-soft">{review.body}</p>
        </div>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      render: (review) => <StatusPill status={review.status} />,
    },
    {
      key: 'flags',
      label: 'Flags',
      render: (review) => (
        <div className="flex flex-col gap-1 text-xs">
          <span className="whitespace-nowrap rounded bg-paper-deep px-1.5 py-0.5 text-ink-soft">
            {review.helpfulCount} helpful
          </span>
          {review.verifiedPurchase && (
            <span className="whitespace-nowrap rounded bg-[#E3EEE6] px-1.5 py-0.5 text-[#1F4630]">
              Verified
            </span>
          )}
        </div>
      ),
    },
    {
      key: 'moderation',
      label: 'Moderation note',
      render: (review) => (
        <span
          className="block max-w-[220px] truncate text-xs text-ink-soft"
          title={review.moderationReason || ''}
        >
          {review.moderationReason || '—'}
        </span>
      ),
    },
    {
      key: 'createdAt',
      label: 'Submitted',
      sortKey: 'created_at',
      render: (review) => (
        <span className="whitespace-nowrap text-xs text-ink-soft">
          {formatDate(review.createdAt)}
        </span>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Operations"
        title="Reviews"
        description="Pending reviews appear first. Publish, return to pending, or reject reviews to update storefront ratings immediately."
      />

      <div className="mb-4 flex flex-wrap gap-1.5" role="tablist" aria-label="Review status">
        {statusTabs.map((tab) => (
          <button
            key={tab.value || 'all'}
            type="button"
            role="tab"
            aria-selected={status === tab.value}
            onClick={() => updateParams({ status: tab.value || undefined, page: undefined })}
            className={`rounded-[4px] border px-3 py-1.5 text-xs font-medium transition-colors ${
              status === tab.value
                ? 'border-forest bg-forest text-paper'
                : 'border-line bg-surface text-ink-soft hover:border-forest hover:text-forest'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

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
              placeholder="Search review text, reviewer, or book title…"
              aria-label="Search reviews"
              className={`${inputClass} pl-9`}
            />
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <select
              aria-label="Filter by rating"
              value={rating}
              onChange={(event) =>
                updateParams({ rating: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">Any rating</option>
              {[5, 4, 3, 2, 1].map((value) => (
                <option key={value} value={value}>
                  {value} star{value === 1 ? '' : 's'}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by verified purchase"
              value={verified}
              onChange={(event) =>
                updateParams({
                  verified_purchase: event.target.value || undefined,
                  page: undefined,
                })
              }
              className={selectClass}
            >
              <option value="">Verified: any</option>
              <option value="true">Verified purchase</option>
              <option value="false">Not verified</option>
            </select>
            <input
              type="date"
              aria-label="Submitted after"
              value={createdAfter}
              onChange={(event) =>
                updateParams({ created_after: event.target.value || undefined, page: undefined })
              }
              className={inputClass}
              title="Submitted after"
            />
            <select
              aria-label="Sort reviews"
              value={sort}
              onChange={(event) =>
                updateParams({ sort: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">Queue order (pending first)</option>
              <option value="-created_at">Newest first</option>
              <option value="created_at">Oldest first</option>
              <option value="-rating">Highest rating</option>
              <option value="rating">Lowest rating</option>
              <option value="helpful">Most helpful</option>
            </select>
          </div>
          {hasFilters && (
            <div>
              <button
                type="button"
                onClick={() => setSearchParams(new URLSearchParams())}
                className="inline-flex items-center gap-1 text-xs font-medium text-forest hover:underline"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Clear filters
              </button>
            </div>
          )}
        </div>
      </Card>

      {selected.size > 0 && can('reviews', 'change') && (
        <div className="mb-4 flex flex-col gap-2 rounded-md border border-forest/30 bg-[#EEF3EC] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <span className="text-sm font-medium text-forest">
            {pluralize(selected.size, 'review')} selected
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {MODERATION_ACTIONS.map((entry) => (
              <Button
                key={entry.action}
                variant="secondary"
                size="sm"
                onClick={() => openModeration(entry)}
              >
                {entry.label}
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
          emptyMessage="No reviews match these filters."
          selectable={can('reviews', 'change')}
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

      <ConfirmDialog
        open={Boolean(moderation)}
        title={moderation?.label || ''}
        description={`Apply to ${pluralize(selected.size, 'selected review')}?`}
        confirmLabel={moderation?.label || 'Confirm'}
        danger={Boolean(moderation?.danger)}
        busy={busy}
        onCancel={() => setModeration(null)}
        onConfirm={handleModeration}
      >
        <div className="space-y-2">
          <p className="text-sm text-ink-soft">
            {moderation?.action === 'publish' &&
              'Published reviews appear on the storefront immediately and count toward book ratings.'}
            {moderation?.action === 'pending' &&
              'Pending reviews are hidden from the storefront and placed first in this queue.'}
            {moderation?.action === 'reject' &&
              'Rejected reviews stay hidden from the storefront; the reader can edit and resubmit.'}
          </p>
          {dialogError && (
            <p role="alert" className="text-sm text-oxblood">
              {dialogError}
            </p>
          )}
        </div>
      </ConfirmDialog>
    </div>
  );
}
