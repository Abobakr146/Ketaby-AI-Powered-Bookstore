import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Trash2 } from 'lucide-react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { api } from '../../lib/api.js';
import { useResource } from '../../lib/hooks.js';
import { ConfirmDialog } from '../../components/Modal.jsx';
import {
  Button,
  Card,
  ErrorBanner,
  Field,
  LoadingBlock,
  PageHeader,
  StatusPill,
  textareaClass,
} from '../../components/ui.jsx';
import { formatDateTime, formatMoney } from '../../lib/format.js';

const TRANSITION_LABELS = {
  placed: { label: 'Mark placed', danger: false },
  fulfilled: { label: 'Mark fulfilled', danger: false },
  cancelled: { label: 'Cancel & restock', danger: true },
};

const DEFAULT_CANCEL_REASON = 'Cancelled from admin; stock restored.';

function DetailRow({ label, children }) {
  return (
    <div className="flex flex-col gap-0.5 py-1.5 sm:flex-row sm:gap-3">
      <dt className="w-36 shrink-0 text-xs font-medium uppercase tracking-[0.04em] text-ink-mute">
        {label}
      </dt>
      <dd className="min-w-0 break-words text-sm text-ink">{children}</dd>
    </div>
  );
}

export default function OrderDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { can } = useAuth();
  const toast = useToast();
  const { data, loading, error, reload, setData } = useResource(
    () => api.get(`/orders/${id}/`),
    [id]
  );

  const [transition, setTransition] = useState(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [dialogError, setDialogError] = useState('');
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  if (loading && !data) {
    return (
      <div>
        <PageHeader eyebrow="Orders" title={`Order #${id}`} />
        <LoadingBlock label="Loading order…" />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div>
        <PageHeader eyebrow="Orders" title={`Order #${id}`} />
        <ErrorBanner error={error} onRetry={reload} />
      </div>
    );
  }
  if (!data) return null;

  const order = data.order;
  const canChange = can('orders', 'change');

  const openTransition = (status) => {
    setReason(status === 'cancelled' ? DEFAULT_CANCEL_REASON : '');
    setDialogError('');
    setTransition(status);
  };

  const handleTransition = async () => {
    if (!transition) return;
    setBusy(true);
    setDialogError('');
    try {
      const body = { status: transition };
      if (transition === 'cancelled' && reason.trim()) body.reason = reason.trim();
      const result = await api.post(`/orders/${order.id}/transition/`, body);
      setData({ order: result.order });
      toast.success(
        `Order #${order.id} moved to ${result.order.status}.`
      );
      (result.warnings || []).forEach((message) => toast.warning(message));
      setTransition(null);
    } catch (err) {
      setDialogError(err.message || 'Could not update the order.');
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await api.del(`/orders/${order.id}/`);
      toast.success(`Order #${order.id} deleted.`);
      navigate('/orders');
    } catch (err) {
      setDeleteOpen(false);
      toast.error(err.message || 'Could not delete the order.');
    } finally {
      setDeleting(false);
    }
  };

  const fullName = `${order.firstName || ''} ${order.lastName || ''}`.trim();
  const transitionInfo = transition ? TRANSITION_LABELS[transition] : null;

  return (
    <div>
      <PageHeader
        eyebrow="Orders"
        title={`Order #${order.id}`}
        description={`Placed ${formatDateTime(order.createdAt)}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill status={order.status} />
            <Link
              to="/orders"
              className="inline-flex items-center gap-1.5 rounded-[4px] border border-ink/20 bg-surface px-3.5 py-2 text-sm font-medium text-ink hover:border-forest hover:text-forest"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              All orders
            </Link>
          </div>
        }
      />

      <Card className="mb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg">Fulfillment</h2>
            <p className="mt-0.5 text-sm text-ink-soft">
              {order.allowedTransitions?.length
                ? 'Checkout details are read-only. Only the order status can change.'
                : `This order is ${order.status} and cannot change further.`}
            </p>
          </div>
          {canChange && order.allowedTransitions?.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              {order.allowedTransitions.map((status) => {
                const info = TRANSITION_LABELS[status] || { label: status, danger: false };
                return (
                  <Button
                    key={status}
                    variant={info.danger ? 'danger' : 'primary'}
                    onClick={() => openTransition(status)}
                  >
                    {info.label}
                  </Button>
                );
              })}
            </div>
          )}
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <h2 className="mb-3 border-b border-line pb-2 text-lg">Customer</h2>
          <dl className="divide-y divide-line/60">
            <DetailRow label="User">
              {order.user ? (
                <span>
                  {order.user.username}{' '}
                  <span className="text-ink-mute">({order.user.email})</span>
                </span>
              ) : (
                <span className="italic text-ink-mute">Guest order</span>
              )}
            </DetailRow>
            <DetailRow label="Name">{fullName || '—'}</DetailRow>
            <DetailRow label="Email">{order.email}</DetailRow>
            <DetailRow label="Phone">{order.phone || '—'}</DetailRow>
          </dl>
        </Card>

        <Card>
          <h2 className="mb-3 border-b border-line pb-2 text-lg">Delivery address</h2>
          <dl className="divide-y divide-line/60">
            <DetailRow label="Street">{order.street}</DetailRow>
            <DetailRow label="City">{order.city}</DetailRow>
            <DetailRow label="State">{order.state || '—'}</DetailRow>
            <DetailRow label="Postal code">{order.postalCode}</DetailRow>
            <DetailRow label="Country">{order.country}</DetailRow>
          </dl>
        </Card>

        <Card>
          <h2 className="mb-3 border-b border-line pb-2 text-lg">Amounts</h2>
          <dl className="divide-y divide-line/60">
            <DetailRow label="Payment">{order.paymentMethod}</DetailRow>
            <DetailRow label="Subtotal">{formatMoney(order.subtotal)}</DetailRow>
            <DetailRow label="Discount">−{formatMoney(order.discountTotal)}</DetailRow>
            <DetailRow label="Tax">{formatMoney(order.taxTotal)}</DetailRow>
            <DetailRow label="Total">
              <span className="font-semibold">{formatMoney(order.totalPrice)}</span>
            </DetailRow>
          </dl>
        </Card>
      </div>

      <Card className="mt-4 overflow-hidden p-0">
        <div className="flex items-center justify-between border-b border-line px-5 py-3">
          <h2 className="text-lg">Items</h2>
          <span className="text-xs text-ink-mute">Checkout snapshot — prices are fixed</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-line bg-paper/70 text-[11px] uppercase tracking-[0.06em] text-ink-soft">
                <th className="px-4 py-2.5 font-semibold">Book</th>
                <th className="px-4 py-2.5 font-semibold">Quantity</th>
                <th className="px-4 py-2.5 font-semibold">Unit price</th>
                <th className="px-4 py-2.5 text-right font-semibold">Line total</th>
              </tr>
            </thead>
            <tbody>
              {(order.items || []).map((item) => {
                const lineTotal =
                  item.unitPrice !== null && item.unitPrice !== undefined
                    ? Number(item.unitPrice) * item.quantity
                    : null;
                return (
                  <tr key={item.id} className="border-b border-line/70 last:border-b-0">
                    <td className="px-4 py-3">
                      {item.book ? (
                        can('books', 'view') ? (
                          <Link
                            to={`/books/${item.book.id}`}
                            className="font-medium text-forest hover:underline"
                          >
                            {item.book.title}
                          </Link>
                        ) : (
                          <span className="font-medium">{item.book.title}</span>
                        )
                      ) : (
                        <span className="italic text-ink-mute">Deleted book</span>
                      )}
                    </td>
                    <td className="px-4 py-3">{item.quantity}</td>
                    <td className="px-4 py-3">{formatMoney(item.unitPrice)}</td>
                    <td className="px-4 py-3 text-right">
                      {lineTotal !== null ? formatMoney(lineTotal) : '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="mt-4">
        <h2 className="mb-3 border-b border-line pb-2 text-lg">Record</h2>
        <dl className="grid gap-x-8 divide-y divide-line/60 sm:grid-cols-2 sm:divide-y-0">
          <DetailRow label="Created">{formatDateTime(order.createdAt)}</DetailRow>
          <DetailRow label="Updated">{formatDateTime(order.updatedAt)}</DetailRow>
        </dl>
        {can('orders', 'delete') && (
          <div className="mt-4 border-t border-line pt-4">
            <Button variant="danger" size="sm" onClick={() => setDeleteOpen(true)}>
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              Delete order
            </Button>
            <p className="mt-1.5 text-xs text-ink-mute">
              Superuser only. Cancelling is the normal path because it restores stock.
            </p>
          </div>
        )}
      </Card>

      <ConfirmDialog
        open={Boolean(transition)}
        title={transitionInfo?.label || ''}
        description={`Order #${order.id}`}
        confirmLabel={transitionInfo?.label || 'Confirm'}
        danger={Boolean(transitionInfo?.danger)}
        busy={busy}
        onCancel={() => setTransition(null)}
        onConfirm={handleTransition}
      >
        <div className="space-y-3">
          {transition === 'cancelled' ? (
            <>
              <p className="text-sm text-ink-soft">
                Cancelling restores every line item’s quantity to its book’s stock.
                This cannot be undone and fulfilled orders cannot be cancelled.
              </p>
              <Field label="Reason">
                <textarea
                  rows={2}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  className={textareaClass}
                />
              </Field>
            </>
          ) : (
            <p className="text-sm text-ink-soft">
              Only valid status transitions are allowed. This action is recorded in the
              admin audit log.
            </p>
          )}
          {dialogError && (
            <p role="alert" className="text-sm text-oxblood">
              {dialogError}
            </p>
          )}
        </div>
      </ConfirmDialog>

      <ConfirmDialog
        open={deleteOpen}
        title="Delete this order?"
        description="This permanently removes the order record. Stock is not restored by deletion."
        confirmLabel="Delete order"
        danger
        busy={deleting}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
