import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Search } from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';
import { api, buildQuery } from '../lib/api.js';
import { useResource } from '../lib/hooks.js';
import DataTable from '../components/DataTable.jsx';
import {
  Card,
  PageHeader,
  Pagination,
  StatusPill,
  inputClass,
} from '../components/ui.jsx';
import { formatDate } from '../lib/format.js';

export default function HelpfulVotesPage() {
  const { can } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const q = searchParams.get('q') || '';
  const page = Math.max(1, Number(searchParams.get('page') || 1));
  const [searchInput, setSearchInput] = useState(q);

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

  const apiQuery = buildQuery({ search: q || undefined, page, page_size: 25 });
  const list = useResource(() => api.get(`/helpful-votes/${apiQuery}`), [apiQuery]);

  const columns = [
    {
      key: 'id',
      label: 'ID',
      render: (row) => `#${row.id}`,
    },
    {
      key: 'review',
      label: 'Review',
      render: (row) => (
        <div>
          {can('reviews', 'view') ? (
            <Link
              to={`/reviews/${row.review.id}`}
              className="font-medium text-forest hover:underline"
            >
              Review #{row.review.id}
            </Link>
          ) : (
            <span className="font-medium">Review #{row.review.id}</span>
          )}
          <div className="text-xs text-ink-soft">{row.review.title || 'Untitled review'}</div>
        </div>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusPill status={row.review.status} />,
    },
    {
      key: 'user',
      label: 'Voter',
      render: (row) => row.user.username,
    },
    {
      key: 'createdAt',
      label: 'Voted',
      render: (row) => (
        <span className="whitespace-nowrap text-xs text-ink-soft">
          {formatDate(row.createdAt)}
        </span>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Community"
        title="Helpful votes"
        description="Read-only list of reader helpful votes on reviews."
      />

      <Card className="mb-4 p-4">
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-mute"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search by username or review #…"
            aria-label="Search helpful votes"
            className={`${inputClass} pl-9`}
          />
        </div>
      </Card>

      <Card className="overflow-hidden p-0">
        <DataTable
          columns={columns}
          rows={list.data?.results || []}
          loading={list.loading}
          error={list.error}
          onRetry={list.reload}
          emptyMessage="No helpful votes found."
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
    </div>
  );
}
