import { AlertCircle, ChevronLeft, ChevronRight, Loader2 } from 'lucide-react';
import { STATUS_LABELS, stockLabel, stockLevel } from '../lib/format.js';

export const inputClass =
  'w-full rounded-[4px] border border-ink/20 bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-mute/70 focus:border-forest focus:outline-none focus:ring-1 focus:ring-forest/30 disabled:cursor-not-allowed disabled:bg-paper-deep/60 disabled:text-ink-soft';

export const selectClass = `${inputClass} pr-8`;
export const textareaClass = `${inputClass} min-h-[96px]`;

export function Button({
  variant = 'primary',
  size = 'md',
  className = '',
  type = 'button',
  ...props
}) {
  const base =
    'inline-flex items-center justify-center gap-1.5 rounded-[4px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50';
  const sizes = {
    sm: 'px-2.5 py-1.5 text-xs',
    md: 'px-3.5 py-2 text-sm',
  };
  const variants = {
    primary: 'bg-forest text-paper hover:bg-forest-deep',
    secondary: 'border border-ink/20 bg-surface text-ink hover:border-forest hover:text-forest',
    danger: 'bg-oxblood text-paper hover:bg-[#63322a]',
    ghost: 'text-ink-soft hover:bg-paper-deep hover:text-ink',
    outline: 'border border-line bg-transparent text-ink-soft hover:border-forest hover:text-forest',
  };
  return (
    <button
      type={type}
      className={`${base} ${sizes[size] || sizes.md} ${variants[variant] || variants.primary} ${className}`}
      {...props}
    />
  );
}

export function Card({ className = '', children }) {
  return (
    <section className={`rounded-md border border-line bg-surface p-5 shadow-soft ${className}`}>
      {children}
    </section>
  );
}

export function PageHeader({ eyebrow, title, description, actions }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && <div className="eyebrow mb-1 text-forest">{eyebrow}</div>}
        <h1 className="text-2xl font-semibold tracking-[-0.02em] sm:text-3xl">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-ink-soft">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function LoadingBlock({ label = 'Loading…' }) {
  return (
    <div className="flex items-center justify-center gap-2 rounded-md border border-line bg-surface px-4 py-12 text-sm text-ink-soft">
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
      {label}
    </div>
  );
}

export function ErrorBanner({ error, onRetry }) {
  const message = typeof error === 'string' ? error : error?.message || 'Something went wrong.';
  return (
    <div
      role="alert"
      className="flex items-start gap-2 rounded-md border border-[#C98B7B]/60 bg-[#F6E3DC] px-4 py-3 text-sm text-[#7B3E34]"
    >
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span className="flex-1">{message}</span>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

export function Field({ label, error, hint, children, className = '', group = false }) {
  const labelBlock = (
    <div className="mb-1 text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-soft">
      {label}
    </div>
  );
  return (
    <div
      className={`block ${className}`}
      {...(group ? { role: 'group', 'aria-label': label } : {})}
    >
      {group ? (
        <>
          {labelBlock}
          {children}
        </>
      ) : (
        <label className="block">
          {labelBlock}
          {children}
        </label>
      )}
      {hint && <p className="mt-1 text-xs text-ink-mute">{hint}</p>}
      {error && (
        <p className="mt-1 text-xs text-oxblood" role="alert">
          {Array.isArray(error) ? error.join(' ') : error}
        </p>
      )}
    </div>
  );
}

const STATUS_STYLES = {
  draft: 'bg-[#EFE9DD] text-[#5A5347]',
  published: 'bg-[#E3EEE6] text-[#1F4630]',
  unpublished: 'bg-[#F5E8C8] text-[#6B4A10]',
  blocked: 'bg-[#F6E3DC] text-[#7B3E34]',
  pending: 'bg-[#F5E8C8] text-[#6B4A10]',
  placed: 'bg-[#E3EEE6] text-[#1F4630]',
  fulfilled: 'bg-[#DCE7F0] text-[#1F3B57]',
  cancelled: 'bg-[#F6E3DC] text-[#7B3E34]',
  rejected: 'bg-[#F6E3DC] text-[#7B3E34]',
};

export function StatusPill({ status, label }) {
  const text = label || STATUS_LABELS[status] || status;
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded px-2 py-0.5 text-[11px] font-semibold uppercase tracking-[0.04em] ${
        STATUS_STYLES[status] || 'bg-paper-deep text-ink-soft'
      }`}
    >
      {text}
    </span>
  );
}

const STOCK_STYLES = {
  ok: 'bg-[#E3EEE6] text-[#1F4630]',
  low: 'bg-[#F5E8C8] text-[#6B4A10]',
  out: 'bg-[#F6E3DC] text-[#7B3E34]',
};

export function StockBadge({ stock }) {
  const level = stockLevel(stock);
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded px-2 py-0.5 text-[11px] font-semibold ${STOCK_STYLES[level]}`}
    >
      {stockLabel(stock)}
    </span>
  );
}

export function Stars({ rating }) {
  const value = Math.max(0, Math.min(5, Number(rating) || 0));
  return (
    <span className="whitespace-nowrap text-sm" aria-label={`${value} out of 5 stars`}>
      <span className="text-[#B8914A]">{'★'.repeat(value)}</span>
      <span className="text-line">{'★'.repeat(5 - value)}</span>
    </span>
  );
}

export function Pagination({ page = 1, totalPages = 1, count = 0, pageSize = 25, onChange }) {
  if (!count) return null;
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(count, page * pageSize);
  return (
    <div className="flex flex-col items-center justify-between gap-2 border-t border-line px-4 py-3 text-xs text-ink-soft sm:flex-row">
      <span>
        Showing {start}–{end} of {count}
      </span>
      <div className="flex items-center gap-2">
        <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Previous
        </Button>
        <span>
          Page {page} of {totalPages}
        </span>
        <Button
          variant="secondary"
          size="sm"
          disabled={page >= totalPages}
          onClick={() => onChange(page + 1)}
        >
          Next
          <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </div>
    </div>
  );
}

export function FullPageMessage({ title, children }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-paper px-4 py-12">
      <div className="w-full max-w-md rounded-md border border-line bg-surface p-8 text-center shadow-soft">
        <div className="eyebrow mb-2 text-forest">Ketaby Admin</div>
        <h1 className="text-2xl font-semibold">{title}</h1>
        <div className="mt-3 text-sm text-ink-soft">{children}</div>
      </div>
    </div>
  );
}
