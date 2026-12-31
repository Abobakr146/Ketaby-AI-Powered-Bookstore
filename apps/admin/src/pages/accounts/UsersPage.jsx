import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Search, X } from 'lucide-react';
import { api, buildQuery } from '../../lib/api.js';
import { useResource } from '../../lib/hooks.js';
import DataTable from '../../components/DataTable.jsx';
import {
  Card,
  PageHeader,
  Pagination,
  inputClass,
  selectClass,
} from '../../components/ui.jsx';
import { formatDate } from '../../lib/format.js';

function Flag({ on, children, tone = 'green' }) {
  const styles =
    tone === 'green'
      ? 'bg-[#E3EEE6] text-[#1F4630]'
      : tone === 'gold'
        ? 'bg-[#F5E8C8] text-[#6B4A10]'
        : 'bg-[#F6E3DC] text-[#7B3E34]';
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded px-2 py-0.5 text-[11px] font-semibold ${
        on ? styles : 'bg-paper-deep text-ink-mute'
      }`}
    >
      {children}
    </span>
  );
}

export default function UsersPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const q = searchParams.get('q') || '';
  const isStaff = searchParams.get('is_staff') || '';
  const isActive = searchParams.get('is_active') || '';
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

  const apiQuery = buildQuery({
    search: q || undefined,
    is_staff: isStaff || undefined,
    is_active: isActive || undefined,
    page,
    page_size: 25,
  });
  const list = useResource(() => api.get(`/users/${apiQuery}`), [apiQuery]);

  const hasFilters = q || isStaff || isActive;

  const columns = [
    {
      key: 'username',
      label: 'Username',
      render: (user) => (
        <Link to={`/users/${user.id}`} className="font-medium text-forest hover:underline">
          {user.username}
        </Link>
      ),
    },
    {
      key: 'email',
      label: 'Email',
      render: (user) => user.email || <span className="text-ink-mute">—</span>,
    },
    {
      key: 'name',
      label: 'Name',
      render: (user) =>
        `${user.firstName || ''} ${user.lastName || ''}`.trim() || (
          <span className="text-ink-mute">—</span>
        ),
    },
    {
      key: 'flags',
      label: 'Access',
      render: (user) => (
        <div className="flex flex-wrap gap-1">
          <Flag on={user.isStaff}>Staff</Flag>
          <Flag on={user.isActive} tone="gold">
            Active
          </Flag>
          {user.isSuperuser && <Flag on tone="gold">Superuser</Flag>}
        </div>
      ),
    },
    {
      key: 'groups',
      label: 'Groups',
      render: (user) =>
        user.groups?.length ? (
          <span className="text-xs text-ink-soft">
            {user.groups.map((group) => group.name).join(', ')}
          </span>
        ) : (
          <span className="text-ink-mute">—</span>
        ),
    },
    {
      key: 'dateJoined',
      label: 'Joined',
      render: (user) => (
        <span className="whitespace-nowrap text-xs text-ink-soft">
          {formatDate(user.dateJoined)}
        </span>
      ),
    },
    {
      key: 'actions',
      label: '',
      render: (user) => (
        <Link to={`/users/${user.id}`} className="text-xs font-medium text-forest hover:underline">
          Manage
        </Link>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Community · Superuser"
        title="Users"
        description="Search reader and staff accounts. Contact details and access flags are visible to superusers only."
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
              placeholder="Search username, email, or name…"
              aria-label="Search users"
              className={`${inputClass} pl-9`}
            />
          </div>
          <div className="grid grid-cols-2 gap-2 sm:max-w-md">
            <select
              aria-label="Filter by staff access"
              value={isStaff}
              onChange={(event) =>
                updateParams({ is_staff: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">Staff: any</option>
              <option value="true">Staff only</option>
              <option value="false">Customers only</option>
            </select>
            <select
              aria-label="Filter by active status"
              value={isActive}
              onChange={(event) =>
                updateParams({ is_active: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">Active: any</option>
              <option value="true">Active</option>
              <option value="false">Inactive</option>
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

      <Card className="overflow-hidden p-0">
        <DataTable
          columns={columns}
          rows={list.data?.results || []}
          loading={list.loading}
          error={list.error}
          onRetry={list.reload}
          emptyMessage="No users match these filters."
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
