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
  Field,
  PageHeader,
  Pagination,
  StatusPill,
  inputClass,
  selectClass,
  textareaClass,
} from '../../components/ui.jsx';
import { formatDate, formatMoney, pluralize } from '../../lib/format.js';

const TRANSITION_ACTIONS = [
  { status: 'placed', label: 'Mark placed', confirm: 'Mark placed', danger: false },
  { status: 'fulfilled', label: 'Mark fulfilled', confirm: 'Mark fulfilled', danger: false },
  {
    status: 'cancelled',
    label: 'Cancel & restock',
    confirm: 'Cancel & restock',
    danger: true,
  },
];

export default function OrdersListPage() {
  const { can } = useAuth();
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const q = searchParams.get('q') || '';
  const status = searchParams.get('status') || '';
  const paymentMethod = searchParams.get('payment_method') || '';
  const createdAfter = searchParams.get('created_after') || '';
  const createdBefore = searchParams.get('created_before') || '';
  const sort = searchParams.get('sort') || '-created_at';
  const page = Math.max(1, Number(searchParams.get('page') || 1));

  const [searchInput, setSearchInput] = useState(q);
  const [selected, setSelected] = useState(() => new Map());
  const [transition, setTransition] = useState(null);
  const [reason, setReason] = useState('');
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
    payment_method: paymentMethod || undefined,
    created_after: createdAfter || undefined,
    created_before: createdBefore || undefined,
    sort,
    page,
    page_size: 25,
  });
  const list = useResource(() => api.get(`/orders/${apiQuery}`), [apiQuery]);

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

  const openTransition = (entry) => {
    setReason('');
    setDialogError('');
    setTransition(entry);
  };

  const handleTransition = async () => {
    if (!transition) return;
    setBusy(true);
    setDialogError('');
    try {
      const ids = [...selected.keys()];
      const body = { ids, status: transition.status };
      if (transition.status === 'cancelled' && reason.trim()) body.reason = reason.trim();
      const result = await api.post('/orders/bulk-transition/', body);
      if (result.updated > 0) {
        toast.success(
          `${pluralize(result.updated, 'order')} moved to ${transition.status}.`
        );
      }
      (result.errors || []).forEach((message) => toast.error(message));
      (result.warnings || []).forEach((message) => toast.warning(message));
      setTransition(null);
      setSelected(new Map());
      list.reload();
    } catch (err) {
      setDialogError(err.message || 'Could not update the selected orders.');
    } finally {
      setBusy(false);
    }
  };

  const hasFilters = q || status || paymentMethod || createdAfter || createdBefore;

  const columns = [
    {
      key: 'id',
      label: 'Order',
      sortKey: 'id',
      render: (order) => (
        <Link to={`/orders/${order.id}`} className="font-medium text-forest hover:underline">
          #{order.id}
        </Link>
      ),
    },
    {
      key: 'customer',
      label: 'Customer',
      render: (order) => (
        <div>
          <div className="break-all">{order.email}</div>
          <div className="text-xs text-ink-mute">
            {`${order.firstName || ''} ${order.lastName || ''}`.trim() || '—'}
          </div>
        </div>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      sortKey: 'status',
      render: (order) => <StatusPill status={order.status} />,
    },
    {
      key: 'items',
      label: 'Items',
      render: (order) => order.itemCount ?? '—',
    },
    {
      key: 'total',
      label: 'Total',
      sortKey: 'total_price',
      render: (order) => <span className="whitespace-nowrap">{formatMoney(order.totalPrice)}</span>,
    },
    {
      key: 'createdAt',
      label: 'Placed',
      sortKey: 'created_at',
      render: (order) => (
        <span className="whitespace-nowrap text-xs text-ink-soft">{formatDate(order.createdAt)}</span>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Operations"
        title="Orders"
        description="Review checkout history, mark fulfillment progress, and cancel orders to restore stock."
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
              placeholder="Search order #, email, name, street, city, or phone…"
              aria-label="Search orders"
              className={`${inputClass} pl-9`}
            />
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <select
              aria-label="Filter by status"
              value={status}
              onChange={(event) =>
                updateParams({ status: event.target.value || undefined, page: undefined })
              }
              className={selectClass}
            >
              <option value="">All statuses</option>
              <option value="pending">Pending</option>
              <option value="placed">Placed</option>
              <option value="fulfilled">Fulfilled</option>
              <option value="cancelled">Cancelled</option>
            </select>
            <select
              aria-label="Filter by payment method"
              value={paymentMethod}
              onChange={(event) =>
                updateParams({
                  payment_method: event.target.value || undefined,
                  page: undefined,
                })
              }
              className={selectClass}
            >
              <option value="">All payment methods</option>
              <option value="card">Card</option>
              <option value="paypal">PayPal</option>
            </select>
            <input
              type="date"
              aria-label="Created after"
              value={createdAfter}
              onChange={(event) =>
                updateParams({ created_after: event.target.value || undefined, page: undefined })
              }
              className={inputClass}
              title="Created after"
            />
            <input
              type="date"
              aria-label="Created before"
              value={createdBefore}
              onChange={(event) =>
                updateParams({ created_before: event.target.value || undefined, page: undefined })
              }
              className={inputClass}
              title="Created before"
            />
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

      {selected.size > 0 && can('orders', 'change') && (
        <div className="mb-4 flex flex-col gap-2 rounded-md border border-forest/30 bg-[#EEF3EC] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <span className="text-sm font-medium text-forest">
            {pluralize(selected.size, 'order')} selected
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {TRANSITION_ACTIONS.map((entry) => (
              <Button
                key={entry.status}
                variant="secondary"
                size="sm"
                onClick={() => openTransition(entry)}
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
          emptyMessage="No orders match these filters."
          selectable={can('orders', 'change')}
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
        open={Boolean(transition)}
        title={transition?.label || ''}
        description={`Apply this to ${pluralize(selected.size, 'selected order')}?`}
        confirmLabel={transition?.confirm || 'Confirm'}
        danger={Boolean(transition?.danger)}
        busy={busy}
        onCancel={() => setTransition(null)}
        onConfirm={handleTransition}
      >
        <div className="space-y-3">
          {transition?.status === 'cancelled' && (
            <>
              <p className="text-sm text-ink-soft">
                Cancelling restores each item’s quantity to its book’s stock exactly
                once. Orders that cannot transition (already fulfilled or cancelled)
                are reported without changing stock.
              </p>
              <Field label="Reason (optional)">
                <textarea
                  rows={2}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  placeholder="Cancelled from admin; stock restored."
                  className={textareaClass}
                />
              </Field>
            </>
          )}
          {transition?.status === 'placed' && (
            <p className="text-sm text-ink-soft">
              Pending orders move to placed. Orders in other states are reported as
              errors.
            </p>
          )}
          {transition?.status === 'fulfilled' && (
            <p className="text-sm text-ink-soft">
              Placed orders move to fulfilled. Fulfilled and cancelled orders are
              terminal.
            </p>
          )}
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
