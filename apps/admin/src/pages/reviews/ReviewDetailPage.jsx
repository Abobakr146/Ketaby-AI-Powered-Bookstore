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
  LoadingBlock,
  PageHeader,
  Stars,
  StatusPill,
} from '../../components/ui.jsx';
import { formatDateTime, formatDate, pluralize } from '../../lib/format.js';

const ACTIONS = [
  { action: 'publish', label: 'Publish', danger: false },
  { action: 'pending', label: 'Move to pending', danger: false },
  { action: 'reject', label: 'Reject', danger: true },
];

export default function ReviewDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { can, refreshNavCounts } = useAuth();
  const toast = useToast();
  const { data, loading, error, reload, setData } = useResource(
    () => api.get(`/reviews/${id}/`),
    [id]
  );

  const [moderation, setModeration] = useState(null);
  const [busy, setBusy] = useState(false);
  const [dialogError, setDialogError] = useState('');
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  if (loading && !data) {
    return (
      <div>
        <PageHeader eyebrow="Reviews" title={`Review #${id}`} />
        <LoadingBlock label="Loading review…" />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div>
        <PageHeader eyebrow="Reviews" title={`Review #${id}`} />
        <ErrorBanner error={error} onRetry={reload} />
      </div>
    );
  }
  if (!data) return null;

  const review = data.review;

  const openModeration = (entry) => {
    setDialogError('');
    setModeration(entry);
  };

  const handleModeration = async () => {
    if (!moderation) return;
    setBusy(true);
    setDialogError('');
    try {
      const result = await api.post(`/reviews/${review.id}/moderate/`, {
        action: moderation.action,
      });
      setData({ review: result.review });
      toast.success(`${moderation.label}: review #${review.id} updated.`);
      await refreshNavCounts();
      setModeration(null);
    } catch (err) {
      setDialogError(err.message || 'Could not update the review.');
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await api.del(`/reviews/${review.id}/`);
      toast.success(`Review #${review.id} deleted.`);
      await refreshNavCounts();
      navigate('/reviews');
    } catch (err) {
      setDeleteOpen(false);
      toast.error(err.message || 'Could not delete the review.');
    } finally {
      setDeleting(false);
    }
  };

  const votes = review.helpfulVotes || [];

  return (
    <div>
      <PageHeader
        eyebrow="Reviews"
        title={`Review #${review.id}`}
        description={`Submitted ${formatDateTime(review.createdAt)}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill status={review.status} />
            <Link
              to="/reviews"
              className="inline-flex items-center gap-1.5 rounded-[4px] border border-ink/20 bg-surface px-3.5 py-2 text-sm font-medium text-ink hover:border-forest hover:text-forest"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              All reviews
            </Link>
          </div>
        }
      />

      <Card className="mb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg">Moderation</h2>
            <p className="mt-0.5 text-sm text-ink-soft">
              Status changes are audited and update storefront rating aggregates
              immediately.
            </p>
          </div>
          {can('reviews', 'change') && (
            <div className="flex flex-wrap items-center gap-2">
              {ACTIONS.map((entry) => (
                <Button
                  key={entry.action}
                  variant={entry.danger ? 'danger' : 'primary'}
                  onClick={() => openModeration(entry)}
                  disabled={review.status === (entry.action === 'pending' ? 'pending' : `${entry.action}ed`) && entry.action !== 'pending'}
                >
                  {entry.label}
                </Button>
              ))}
            </div>
          )}
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3 border-b border-line pb-3">
            <div>
              <div className="text-xs uppercase tracking-[0.06em] text-ink-mute">Book</div>
              {can('books', 'view') ? (
                <Link
                  to={`/books/${review.book.id}`}
                  className="font-serif text-xl font-semibold text-forest hover:underline"
                >
                  {review.book.title}
                </Link>
              ) : (
                <div className="font-serif text-xl font-semibold">{review.book.title}</div>
              )}
            </div>
            <div className="text-right">
              <div className="text-xs uppercase tracking-[0.06em] text-ink-mute">Rating</div>
              <Stars rating={review.rating} />
            </div>
          </div>

          <h3 className="text-lg">{review.title || 'Untitled review'}</h3>
          <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-relaxed text-ink">
            {review.body || 'No review body.'}
          </p>

          <dl className="mt-5 grid gap-3 border-t border-line pt-4 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs uppercase tracking-[0.06em] text-ink-mute">Reviewer</dt>
              <dd className="mt-0.5">{review.user.username}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-[0.06em] text-ink-mute">Purchase</dt>
              <dd className="mt-0.5">
                {review.verifiedPurchase ? 'Verified purchase' : 'Not verified'}
              </dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-[0.06em] text-ink-mute">Updated</dt>
              <dd className="mt-0.5">{formatDateTime(review.updatedAt)}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase tracking-[0.06em] text-ink-mute">Helpful votes</dt>
              <dd className="mt-0.5">{pluralize(review.helpfulCount, 'vote')}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs uppercase tracking-[0.06em] text-ink-mute">
                Moderation note
              </dt>
              <dd className="mt-0.5 break-words text-ink-soft">
                {review.moderationReason || '—'}
              </dd>
            </div>
          </dl>
        </Card>

        <div className="space-y-4">
          <Card>
            <h2 className="mb-3 border-b border-line pb-2 text-lg">Helpful votes</h2>
            {votes.length === 0 ? (
              <p className="text-sm italic text-ink-mute">No helpful votes yet.</p>
            ) : (
              <ul className="divide-y divide-line/70">
                {votes.map((vote) => (
                  <li key={vote.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                    <span>{vote.user.username}</span>
                    <span className="text-xs text-ink-soft">{formatDate(vote.createdAt)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {can('reviews', 'delete') && (
            <Card>
              <h2 className="mb-2 text-lg">Danger zone</h2>
              <p className="mb-3 text-xs text-ink-mute">
                Superuser only. Deleting a review cannot be undone.
              </p>
              <Button variant="danger" size="sm" onClick={() => setDeleteOpen(true)}>
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                Delete review
              </Button>
            </Card>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(moderation)}
        title={moderation?.label || ''}
        description={`Review #${review.id}`}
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
              'Pending reviews are hidden from the storefront and placed first in the moderation queue.'}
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

      <ConfirmDialog
        open={deleteOpen}
        title="Delete this review?"
        description="This permanently removes the review and its helpful votes. The book rating aggregate updates immediately."
        confirmLabel="Delete review"
        danger
        busy={deleting}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
