// Mapping between the Django GraphQL catalog shape (apps/api) and the UI
// book shape used by the pages (originally the hard-coded BOOKS in App.jsx).
// Demo-fallback books already use the UI shape; API books are normalized here.

import { SHELVES } from '../data/content.js';

const PALETTES = [
  { cardBg: '#E7E0D1', coverBg: '#B98375' },
  { cardBg: '#DCE3DA', coverBg: '#9FB3A4' },
  { cardBg: '#EADFCB', coverBg: '#D8BD8A' },
  { cardBg: '#E4D9CC', coverBg: '#C58F6B' },
  { cardBg: '#D5DED2', coverBg: '#C6B18B' },
  { cardBg: '#E9E1D4', coverBg: '#A9B9C4' },
];

const FORMAT_LABELS = {
  paperback: 'Paperback',
  hardcover: 'Hardcover',
  ebook: 'Ebook',
  audiobook: 'Audio book',
};

// Subject buckets grounded in the real open-access catalogue. Title signals
// weigh more than Springer category names (which are broad and often generic),
// which weigh more than description keywords.
const SUBJECT_RULES = [
  {
    label: 'Thermal & Machine Tools',
    keys: [
      'thermal issues',
      'thermal error',
      'thermal behavior',
      'thermal',
      'machine tools',
      'thermodynamics',
      'heat and mass transfer',
      'metrology',
    ],
  },
  {
    label: 'Additive & Design Engineering',
    keys: [
      'additive manufacturing',
      'design engineering',
      'computer-aided engineering',
      'computer-aided design',
      'engineering design',
      'materials science',
      'mechanics',
    ],
  },
  {
    label: 'Automotive Production',
    keys: ['automotive', 'vehicle technology'],
  },
  {
    label: 'AI & Automation',
    keys: [
      'artificial intelligence',
      'machine learning',
      'deep learning',
      'generative ai',
      'robotics',
      'automation',
      'mechatronics',
    ],
  },
  {
    label: 'Fluid Power & Energy',
    keys: ['fluid power', 'fluid dynamics', 'energy systems', 'mechanical power'],
  },
  {
    label: 'Circular Economy & Sustainability',
    keys: ['circular economy', 'sustainability', 'waste management', 'environmental monitoring'],
  },
  {
    label: 'Industrial Engineering Research',
    keys: [
      'industrial engineering',
      'industrial and production engineering',
      'production engineering',
      'manufacturing systems',
    ],
  },
];

export function isUuid(value) {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(
    value || ''
  );
}

export function formatLabel(value) {
  if (!value) return 'Ebook';
  return FORMAT_LABELS[String(value).toLowerCase()] || String(value);
}

export function formatPrice(price) {
  if (price === null || price === undefined) return '—';
  const value = Number(price);
  return `EGP ${value.toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

// Store currency is EGP (see apps/api catalog pricing). Kept in one place so
// the Paymob integration and any future currency switch stay consistent.
export const CURRENCY = 'EGP';

// Marketing/logic thresholds, in EGP.
export const FREE_DELIVERY_THRESHOLD = 400;
export const LOW_STOCK_THRESHOLD = 5;

// Derive a display state for a book's inventory. Books without a numeric
// stock (e.g. legacy demo fallbacks) are treated as available with no label.
export function stockState(book) {
  const stock = book && typeof book.stock === 'number' ? book.stock : null;
  if (stock === null) return { available: true, known: false, label: '', tone: 'ok' };
  if (stock <= 0) return { available: false, known: true, label: 'Out of stock', tone: 'out' };
  if (stock <= LOW_STOCK_THRESHOLD) {
    return { available: true, known: true, label: `Only ${stock} left`, tone: 'low' };
  }
  return { available: true, known: true, label: 'In stock', tone: 'ok' };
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

// Pick the most specific subject bucket for an API book, using title,
// Springer categories, and description in descending order of confidence.
export function primarySubject(apiBook) {
  const title = String(apiBook?.title || '').toLowerCase();
  const subjects = (apiBook?.subjects || apiBook?.category || [])
    .map((c) => (typeof c === 'string' ? c : c?.name || ''))
    .filter(Boolean)
    .map((s) => s.toLowerCase());
  const description = String(apiBook?.description || '').toLowerCase();

  let bestLabel = '';
  let bestScore = 0;
  for (const rule of SUBJECT_RULES) {
    const titleHits = rule.keys.filter((key) => title.includes(key)).length;
    const categoryHits = rule.keys.filter((key) =>
      subjects.some((s) => s.includes(key))
    ).length;
    const descriptionHits = rule.keys.filter((key) =>
      description.includes(key)
    ).length;
    // Cap each field so a single broad category can't outweigh a clear title.
    const score =
      (titleHits > 0 ? 10 : 0) +
      Math.min(categoryHits, 3) * 3 +
      Math.min(descriptionHits, 3);
    if (score > bestScore) {
      bestScore = score;
      bestLabel = rule.label;
    }
  }
  return bestScore > 0 ? bestLabel : '';
}

// A book's own metadata plus the titles of shelves it belongs to.
export function subjectHaystack(book) {
  if (!book) return '';
  const shelves = SHELVES.filter((shelf) => shelfMatches(book, shelf.id));
  return [
    book.title,
    book.author,
    book.genre,
    ...(book.subjects || []),
    book.description,
    book.closerLook,
    ...shelves.map((shelf) => shelf.title),
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase();
}

// Full searchable text for Discover: includes shelf keywords so searching a
// topic like "thermal" or "circular economy" finds the right titles.
export function searchHaystack(book) {
  if (!book) return '';
  const keywords = SHELVES.filter((shelf) => shelfMatches(book, shelf.id)).flatMap(
    (shelf) => shelf.keywords
  );
  return [subjectHaystack(book), ...keywords].join(' ').toLowerCase();
}

export function shelfMatches(book, shelfId) {
  if (!shelfId) return true;
  const shelf = SHELVES.find((s) => s.id === shelfId);
  if (!shelf) return true;
  const haystack = [
    book?.genre,
    ...(book?.subjects || []),
    book?.title,
    book?.description,
    book?.closerLook,
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase();
  return shelf.keywords.some((keyword) => haystack.includes(keyword));
}

// Live match counts per shelf so empty shelves are never advertised.
export function shelfCounts(books) {
  const counts = {};
  for (const shelf of SHELVES) {
    counts[shelf.id] = (books || []).filter((book) => shelfMatches(book, shelf.id)).length;
  }
  return counts;
}

// Pick two visually distinct covers from different subjects for the hero.
export function heroBooksFor(books) {
  const list = books || [];
  const first = list[0];
  if (!first) return [];
  const second =
    list.find(
      (b) =>
        b.id !== first.id && b.genre !== first.genre && b.coverBg !== first.coverBg
    ) ||
    list.find((b) => b.id !== first.id && b.genre !== first.genre) ||
    list[1];
  return second ? [first, second] : [first];
}

// Curated home selection: spread across subjects first, then by rating/reviews.
export function featuredBooksFor(books, limit = 4) {
  const sorted = [...(books || [])].sort(
    (a, b) =>
      (b.rating ?? -1) - (a.rating ?? -1) || (b.reviewCount ?? 0) - (a.reviewCount ?? 0)
  );
  const seen = new Set();
  const picked = [];
  for (const book of sorted) {
    const key = book.genre || book.title;
    if (seen.has(key)) continue;
    picked.push(book);
    seen.add(key);
    if (picked.length >= limit) break;
  }
  // If the catalogue has fewer distinct subjects than `limit`, fill the rest.
  if (picked.length < limit) {
    for (const book of sorted) {
      if (picked.includes(book)) continue;
      picked.push(book);
      if (picked.length >= limit) break;
    }
  }
  return picked;
}

// Related research: score other titles by shared subject, Springer subjects,
// and shelves rather than assuming a recurring author across proceedings.
export function relatedBooksFor(book, books, limit = 4) {
  if (!book) return [];
  return (books || [])
    .filter((b) => b.id !== book.id)
    .map((b) => {
      let score = 0;
      if (b.genre && b.genre === book.genre) score += 4;
      const mine = new Set(book.subjects || []);
      for (const s of b.subjects || []) if (mine.has(s)) score += 1;
      for (const shelf of SHELVES) {
        if (shelfMatches(book, shelf.id) && shelfMatches(b, shelf.id)) score += 1;
      }
      return { book: b, score };
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((entry) => entry.book);
}

export function normalizeBook(apiBook) {
  const meta = parseMeta(apiBook.metaData);
  const authors = (apiBook.author || []).map((a) => a.name).filter(Boolean);
  const subjects = (apiBook.category || []).map((c) => c.name).filter(Boolean);
  const genre =
    meta.shelf_label ||
    primarySubject({
      title: apiBook.title,
      subjects,
      description: apiBook.description,
    }) ||
    subjects[0] ||
    'General';
  const publisherName = apiBook.publisher ? apiBook.publisher.name : '';
  const publisherYear = meta.publisher_year || '';
  const palette = paletteFor(apiBook.id || apiBook.title);
  const authorWithBio = (apiBook.author || []).find((a) => a.about);

  const rawFormat = String(apiBook.format || 'ebook').toLowerCase();

  return {
    id: apiBook.id,
    slug: apiBook.slug || '',
    title: apiBook.title,
    coverTitle: coverTitleFor(apiBook.title),
    author: authors[0] || 'Unknown author',
    authors,
    price: apiBook.price === null || apiBook.price === undefined ? null : Number(apiBook.price),
    stock: typeof apiBook.stock === 'number' ? apiBook.stock : null,
    isEbook: rawFormat === 'ebook',
    category: (meta.shelf_label || genre).toUpperCase(),
    genre,
    subjects,
    language: (apiBook.language && apiBook.language.name) || 'English',
    format: formatLabel(rawFormat),
    pages: apiBook.pageCount || null,
    rating: apiBook.averageRating ?? null,
    reviewCount: apiBook.totalReviews ?? 0,
    ratingSummary: apiBook.ratingSummary || {
      average: apiBook.averageRating ?? null,
      total: apiBook.totalReviews ?? 0,
      distribution: [0, 0, 0, 0, 0],
    },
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
    // Viewer-specific digital reading state from GraphQL `readerAccess`.
    // PDFs are opened only through the protected reader — never via a public
    // download URL stored in metadata.
    readerAccess: {
      owned: Boolean(apiBook.readerAccess?.owned),
      canRead: Boolean(apiBook.readerAccess?.canRead),
      canDownload: Boolean(apiBook.readerAccess?.canDownload),
      hasPdf: Boolean(apiBook.readerAccess?.hasPdf),
      progressPage: apiBook.readerAccess?.progressPage ?? null,
      progressBps: apiBook.readerAccess?.progressBps ?? null,
    },
  };
}

export function normalizeReview(apiReview, currentUserId = null) {
  const user = apiReview.user || {};
  const author =
    `${user.firstName || ''} ${user.lastName || ''}`.trim() ||
    user.username ||
    'Reader';
  return {
    id: apiReview.id,
    author,
    badge: apiReview.verifiedPurchase ? 'Verified purchase' : '',
    rating: apiReview.rating ?? null,
    title: apiReview.title || '',
    quote: apiReview.body || '',
    bookId: apiReview.book ? apiReview.book.id : null,
    bookTitle: apiReview.book ? apiReview.book.title : '',
    status: apiReview.status || 'PUBLISHED',
    helpfulCount: apiReview.helpfulCount ?? 0,
    viewerMarkedHelpful: Boolean(apiReview.viewerMarkedHelpful),
    createdAt: apiReview.createdAt || null,
    updatedAt: apiReview.updatedAt || null,
    isMine: Boolean(currentUserId && user.id && String(user.id) === String(currentUserId)),
  };
}

// GraphQL returns ReadingStatus enum names (WANT_TO_READ / READ / ...);
// the UI uses the Django values (want_to_read / read / ...).
export function normalizeReadingEntry(entry) {
  return {
    id: entry.id,
    bookId: entry.book.id,
    status: String(entry.status || '').toLowerCase(),
    rating: entry.rating ?? null,
    finishedDate: entry.finishedDate || null,
    book: normalizeBook(entry.book),
  };
}

// "Reading DNA" derived from a reader's tracked books: most frequent
// subjects + the subject shelves those books belong to.
export function readingDNA(books) {
  const genreCounts = new Map();
  for (const book of books || []) {
    if (book && book.genre) {
      genreCounts.set(book.genre, (genreCounts.get(book.genre) || 0) + 1);
    }
  }
  const genres = [...genreCounts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([genre]) => genre);
  const shelves = SHELVES.filter((shelf) =>
    (books || []).some((book) => shelfMatches(book, shelf.id))
  ).map((shelf) => shelf.title);
  return { genres, shelves };
}

export function formatDateLong(isoDate) {
  if (!isoDate) return '';
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString('en-US', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

// The server quantizes money to 2 decimals with ROUND_HALF_EVEN (Decimal).
// Do the same in integer cents so the displayed bag total matches the charged
// order total to the cent, including FOLIO10's 10% discount and 8% tax.
function roundHalfEven(numerator, denominator) {
  const quotient = Math.floor(numerator / denominator);
  const remainder = numerator - quotient * denominator;
  if (remainder * 2 < denominator) return quotient;
  if (remainder * 2 > denominator) return quotient + 1;
  return quotient % 2 === 0 ? quotient : quotient + 1;
}

export function bagTotals(booksById, bag, promoApplied) {
  const count = bag.reduce((sum, item) => sum + item.qty, 0);
  const subtotalCents = bag.reduce((sum, item) => {
    const book = booksById[item.id];
    const price = book && book.price !== null && book.price !== undefined ? Number(book.price) : 0;
    return sum + Math.round(price * 100) * item.qty;
  }, 0);
  const discountCents = promoApplied ? roundHalfEven(subtotalCents, 10) : 0;
  const taxCents = roundHalfEven(subtotalCents * 8, 100);
  return {
    count,
    subtotal: subtotalCents / 100,
    discount: discountCents / 100,
    estimatedTax: taxCents / 100,
    grandTotal: Math.max(0, subtotalCents - discountCents + taxCents) / 100,
  };
}
