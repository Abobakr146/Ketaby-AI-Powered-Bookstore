// Mapping between the Django GraphQL catalog shape (apps/api) and the UI
// book shape used by the pages (originally the hard-coded BOOKS in App.jsx).
// Demo-fallback books already use the UI shape; API books are normalized here.

const PALETTES = [
  { cardBg: '#EBE3FC', coverBg: '#FF7349' },
  { cardBg: '#EDE9DF', coverBg: '#C6B7FA' },
  { cardBg: '#E3DDFB', coverBg: '#D6FC51' },
  { cardBg: '#F4E1D6', coverBg: '#E6C9FF' },
  { cardBg: '#C8BAFA', coverBg: '#D6FC51' },
  { cardBg: '#D6FC51', coverBg: '#FF8B6A' },
];

const FORMAT_LABELS = {
  paperback: 'Paperback',
  hardcover: 'Hardcover',
  ebook: 'Ebook',
  audiobook: 'Audio book',
};

const MOOD_GENRES = {
  'little-escape': ['literary fiction', 'fiction'],
  'fresh-perspective': ['personal growth', 'memoir'],
  'true-story': ['memoir', 'biography', 'history'],
  'slower-moment': ['philosophy', 'personal growth'],
};

export function isUuid(value) {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(
    value || ''
  );
}

export function formatLabel(value) {
  if (!value) return 'Paperback';
  return FORMAT_LABELS[String(value).toLowerCase()] || String(value);
}

export function formatPrice(price) {
  if (price === null || price === undefined) return '—';
  return `$${Number(price).toFixed(2)}`;
}

function hashString(text) {
  let hash = 0;
  for (let i = 0; i < text.length; i += 1) {
    hash = (hash * 31 + text.charCodeAt(i)) | 0;
  }
  return Math.abs(hash);
}

export function paletteFor(seed) {
  return PALETTES[hashString(seed || 'book') % PALETTES.length];
}

export function coverTitleFor(title) {
  const words = String(title || '').split(/\s+/).filter(Boolean);
  if (words.length === 0) return ['Book'];
  const lines = [];
  let current = '';
  for (const word of words) {
    if (!current) {
      current = word;
    } else if ((current + ' ' + word).length <= 14) {
      current += ' ' + word;
    } else if (lines.length < 2) {
      lines.push(current);
      current = word;
    } else {
      // Third line: fold any remaining words in.
      current += ' ' + word;
    }
  }
  if (current) lines.push(current);
  return lines.slice(0, 3);
}

function parseMeta(metaData) {
  if (!metaData) return {};
  if (typeof metaData === 'object') return metaData;
  try {
    return JSON.parse(metaData);
  } catch {
    return {};
  }
}

function deriveMoodId(genre) {
  const g = String(genre || '').toLowerCase();
  for (const [moodId, genres] of Object.entries(MOOD_GENRES)) {
    if (genres.some((candidate) => g.includes(candidate))) return moodId;
  }
  return '';
}

export function moodMatches(book, moodId) {
  if (!moodId) return true;
  if (book.moodId === moodId) return true;
  const genres = MOOD_GENRES[moodId] || [];
  const genre = String(book.genre || '').toLowerCase();
  return genres.some((candidate) => genre.includes(candidate));
}

export function moodIdFromGenre(genre) {
  return deriveMoodId(genre);
}

export function normalizeBook(apiBook) {
  const meta = parseMeta(apiBook.metaData);
  const authors = (apiBook.author || []).map((a) => a.name).filter(Boolean);
  const genre =
    (apiBook.category && apiBook.category[0] && apiBook.category[0].name) ||
    'General';
  const publisherName = apiBook.publisher ? apiBook.publisher.name : '';
  const publisherYear = meta.publisher_year || '';
  const palette = paletteFor(apiBook.id || apiBook.title);
  const authorWithBio = (apiBook.author || []).find((a) => a.about);

  return {
    id: apiBook.id,
    slug: apiBook.slug || '',
    title: apiBook.title,
    coverTitle: coverTitleFor(apiBook.title),
    author: authors[0] || 'Unknown author',
    authors,
    price: apiBook.price === null || apiBook.price === undefined ? null : Number(apiBook.price),
    category: (meta.shelf_label || genre).toUpperCase(),
    genre,
    language: (apiBook.language && apiBook.language.name) || 'English',
    format: formatLabel(apiBook.format),
    pages: apiBook.pageCount || null,
    rating: apiBook.averageRating ?? null,
    reviewCount: apiBook.totalReviews ?? 0,
    moodId: meta.mood_id || deriveMoodId(genre),
    cardBg: meta.card_bg || palette.cardBg,
    coverBg: meta.cover_bg || palette.coverBg,
    description: apiBook.description || '',
    closerLook: meta.closer_look || apiBook.description || '',
    publisher: publisherName
      ? `Published by ${publisherName}${publisherYear ? ` · ${publisherYear}` : ''}`
      : '',
    isbn: apiBook.isbn ? `ISBN ${apiBook.isbn}` : '',
    authorBio: (authorWithBio && authorWithBio.about) || '',
    finishedDate: meta.finished_date || '',
    coverUrl: apiBook.coverUrl || '',
  };
}

export function normalizeReview(apiReview) {
  const user = apiReview.user || {};
  const author =
    `${user.firstName || ''} ${user.lastName || ''}`.trim() ||
    user.username ||
    'Reader';
  return {
    id: apiReview.id,
    author,
    badge: 'Verified reader',
    rating: apiReview.rating || 5,
    title: apiReview.title || '',
    quote: apiReview.body || '',
  };
}

export function bagTotals(booksById, bag, promoApplied) {
  const count = bag.reduce((sum, item) => sum + item.qty, 0);
  const subtotal = bag.reduce((sum, item) => {
    const book = booksById[item.id];
    const price = book && book.price !== null && book.price !== undefined ? Number(book.price) : 0;
    return sum + price * item.qty;
  }, 0);
  const discount = promoApplied ? subtotal * 0.1 : 0;
  const estimatedTax = subtotal > 0 ? +(subtotal * 0.08).toFixed(2) : 0;
  return {
    count,
    subtotal,
    discount,
    estimatedTax,
    grandTotal: Math.max(0, subtotal - discount + estimatedTax),
  };
}
