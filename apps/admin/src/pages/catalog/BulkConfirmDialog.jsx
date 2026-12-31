import { useEffect, useState } from 'react';
import { api, buildQuery } from '../../lib/api.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { ConfirmDialog } from '../../components/Modal.jsx';
import { Field, inputClass } from '../../components/ui.jsx';
import { formatMoney, pluralize } from '../../lib/format.js';

export const BULK_ACTIONS = [
  { action: 'publish', label: 'Publish', kind: 'status' },
  { action: 'unpublish', label: 'Unpublish', kind: 'status' },
  { action: 'block', label: 'Block', kind: 'status' },
  { action: 'draft', label: 'Mark draft', kind: 'status' },
  {
    action: 'set_stock',
    label: 'Set stock to',
    kind: 'value',
    inputLabel: 'Stock level',
    hint: 'Whole number, 0 or more.',
  },
  {
    action: 'restock',
    label: 'Restock by',
    kind: 'value',
    inputLabel: 'Units to add',
    hint: 'Whole number, 0 or more.',
  },
  {
    action: 'set_price',
    label: 'Set price',
    kind: 'value',
    inputLabel: 'New price (USD)',
    decimal: true,
    hint: 'Non-negative amount, e.g. 24.99.',
  },
];

export default function BulkConfirmDialog({ action, ids, onClose, onDone }) {
  const open = Boolean(action);
  const { refreshNavCounts } = useAuth();
  const [value, setValue] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState(null);
  const [previewError, setPreviewError] = useState(null);
  const idsKey = ids.join(',');

  useEffect(() => {
    if (!open) return undefined;
    setValue('');
    setError('');
    setPreview(null);
    setPreviewError(null);
    let cancelled = false;
    const query = buildQuery({ ids: idsKey });
    api
      .get(`/books/bulk-preview/${query}`)
      .then((data) => {
        if (!cancelled) setPreview(data);
      })
      .catch((err) => {
        if (!cancelled) setPreviewError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [open, action?.action, idsKey]);

  if (!open) return null;

  const numeric = action.kind === 'value';

  const handleConfirm = async () => {
    let payloadValue;
    if (numeric) {
      const raw = value.trim();
      if (raw === '') {
        setError('Enter a value.');
        return;
      }
      if (action.decimal) {
        if (!/^\d+(\.\d{1,2})?$/.test(raw)) {
          setError('Enter a non-negative price with up to 2 decimals.');
          return;
        }
        payloadValue = raw;
      } else {
        if (!/^\d+$/.test(raw)) {
          setError('Enter a non-negative whole number.');
          return;
        }
        payloadValue = Number(raw);
        if (!Number.isSafeInteger(payloadValue)) {
          setError('Enter a valid whole number.');
          return;
        }
      }
    }
    setBusy(true);
    setError('');
    try {
      const body = { action: action.action, ids };
      if (numeric) body.value = payloadValue;
      const result = await api.post('/books/bulk/', body);
      await refreshNavCounts();
      onDone?.(result);
    } catch (err) {
      const fieldMessages = err.fields
        ? Object.values(err.fields).flat().join(' ')
        : '';
      setError(fieldMessages ? `${err.message} ${fieldMessages}` : err.message || 'Bulk action failed.');
    } finally {
      setBusy(false);
    }
  };

  const total = preview ? preview.total : ids.length;

  return (
    <ConfirmDialog
      open={open}
      title={action.label}
      description={`This will affect ${pluralize(total, 'book')}.`}
      confirmLabel="Apply"
      onConfirm={handleConfirm}
      onCancel={onClose}
      busy={busy}
    >
      <div className="space-y-4">
        {preview ? (
          <div>
            <ul className="max-h-44 space-y-1 overflow-y-auto rounded-[4px] border border-line bg-paper/60 px-3 py-2 text-sm">
              {preview.books.map((book) => (
                <li key={book.id} className="flex items-baseline justify-between gap-3">
                  <span className="truncate">{book.title}</span>
                  <span className="shrink-0 text-xs text-ink-soft">
                    stock {book.stock} · {formatMoney(book.price)}
                  </span>
                </li>
              ))}
              {preview.remaining > 0 && (
                <li className="text-xs italic text-ink-mute">
                  …and {preview.remaining} more
                </li>
              )}
            </ul>
          </div>
        ) : previewError ? (
          <p className="text-xs text-ink-mute">
            Preview unavailable ({previewError}). The action still applies to the
            selected books.
          </p>
        ) : (
          <p className="text-xs text-ink-mute">Loading selected books…</p>
        )}

        {numeric && (
          <Field label={action.inputLabel} hint={action.hint}>
            <input
              type="number"
              min="0"
              step={action.decimal ? '0.01' : '1'}
              value={value}
              onChange={(event) => setValue(event.target.value)}
              className={inputClass}
              autoFocus
            />
          </Field>
        )}

        {error && (
          <p role="alert" className="text-sm text-oxblood">
            {error}
          </p>
        )}
      </div>
    </ConfirmDialog>
  );
}
