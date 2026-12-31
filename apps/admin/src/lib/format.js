export const BOOK_STATUS_LABELS = {
  draft: 'Draft',
  published: 'Published',
  unpublished: 'Unpublished',
  blocked: 'Blocked',
};

export const ORDER_STATUS_LABELS = {
  pending: 'Pending',
  placed: 'Placed',
  fulfilled: 'Fulfilled',
  cancelled: 'Cancelled',
};

export const REVIEW_STATUS_LABELS = {
  pending: 'Pending',
  published: 'Published',
  rejected: 'Rejected',
};

export const BOOK_FORMAT_LABELS = {
  paperback: 'Paperback',
  hardcover: 'Hardcover',
  ebook: 'Ebook',
  audiobook: 'Audio book',
};

export const STATUS_LABELS = {
  ...BOOK_STATUS_LABELS,
  ...ORDER_STATUS_LABELS,
  ...REVIEW_STATUS_LABELS,
};

export function formatMoney(value) {
  if (value === null || value === undefined || value === '') return '—';
  const amount = Number(value);
  if (Number.isNaN(amount)) return String(value);
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(amount);
}

export function formatDate(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  }).format(date);
}

export function formatDateTime(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: 'UTC',
  }).format(date) + ' UTC';
}

export function stockLevel(stock) {
  if (stock === 0) return 'out';
  if (stock <= 5) return 'low';
  return 'ok';
}

export function stockLabel(stock) {
  if (stock === 0) return 'Out (0)';
  if (stock <= 5) return `Low (${stock})`;
  return String(stock);
}

export function slugify(text) {
  return String(text || '')
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export function pluralize(count, singular, plural = `${singular}s`) {
  return `${count} ${count === 1 ? singular : plural}`;
}

export function errorMessage(error) {
  if (!error) return '';
  return error.message || 'Something went wrong.';
}
