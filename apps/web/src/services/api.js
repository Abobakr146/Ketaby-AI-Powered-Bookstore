// HTTP client for the Django backend (apps/api).
//
// By default it talks to the Vite dev-server proxy (relative /graphql/ and
// /api/ — see vite.config.js) so everything is SAME-ORIGIN and Django's
// session + CSRF cookies work. Set VITE_API_URL only to call a deployed API
// directly (then the API must allow this origin and serve cookies suitably).
//
// GraphQL:  POST /graphql/
// Auth:     POST /api/auth/...  (session cookie, credentials: 'include')
//
// Django CSRF: GET /api/csrf/ returns the token in JSON (and sets the
// csrftoken cookie). GraphQL POSTs send X-CSRFToken. Login/logout rotate the
// token, so it is cached in memory and refreshed after auth changes.

const GRAPHQL_URL = import.meta.env.VITE_API_URL || '/graphql/';
const API_ROOT = GRAPHQL_URL.replace(/\/graphql\/?$/, '/');

// Absolute/relative URL for a REST endpoint under the API root. Used by the
// reader's binary range loader (never for B2 directly).
export function apiUrl(path) {
  return `${API_ROOT}${String(path || '').replace(/^\/+/, '')}`;
}

let csrfToken = null;
let csrfTokenPromise = null;

function readCookie(name) {
  if (typeof document === 'undefined') return null;
  const match = document.cookie
    .split(';')
    .map((part) => part.trim())
    .find((part) => part.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null;
}

async function ensureCsrfToken() {
  if (csrfToken) return csrfToken;
  if (!csrfTokenPromise) {
    csrfTokenPromise = fetch(`${API_ROOT}api/csrf/`, {
      credentials: 'include',
    })
      .then((response) => response.json().catch(() => ({})))
      .then((payload) => {
        csrfToken = payload.csrfToken || readCookie('csrftoken');
        return csrfToken;
      })
      .catch(() => null)
      .finally(() => {
        csrfTokenPromise = null;
      });
  }
  return csrfTokenPromise;
}

function invalidateCsrfToken() {
  csrfToken = null;
  csrfTokenPromise = null;
}

export async function graphql(query, variables = {}) {
  const csrfToken = await ensureCsrfToken();
  const response = await fetch(GRAPHQL_URL, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(csrfToken ? { 'X-CSRFToken': csrfToken } : {}),
    },
    body: JSON.stringify({ query, variables }),
  });
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok || !payload || payload.errors) {
    const first = payload && payload.errors && payload.errors[0];
    const message = (first && first.message) || `API request failed (${response.status})`;
    const error = new Error(message);
    // GraphQL extensions carry stable codes (UNAUTHENTICATED,
    // READER_ACCESS_DENIED, READER_DISABLED, ...) used by the reader UI.
    if (first && first.extensions && first.extensions.code) {
      error.code = first.extensions.code;
    }
    throw error;
  }
  return payload.data;
}

async function authPost(path, body) {
  const response = await fetch(`${API_ROOT}api/auth/${path}`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body || {}),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || `Auth request failed (${response.status})`);
  }
  return payload;
}

const BOOK_FIELDS = `
  id title slug isbn description price pageCount format stock
  averageRating totalReviews
  ratingSummary { average total distribution }
  coverUrl metaData
  readerAccess { owned canRead canDownload hasPdf progressPage progressBps }
  author { id name about }
  publisher { id name }
  language { code name }
  category { id name slug }
`;

const REVIEW_FIELDS = `
  id rating title body status verifiedPurchase
  helpfulCount viewerMarkedHelpful createdAt updatedAt
  user { id username firstName lastName }
  book { id title }
`;

export async function fetchBooks(limit = 100) {
  const data = await graphql(
    `query ($limit: Int!) { books(limit: $limit) { ${BOOK_FIELDS} } }`,
    { limit }
  );
  return data.books || [];
}

export async function fetchBook(id) {
  const data = await graphql(
    `query ($id: UUID!) { book(id: $id) { ${BOOK_FIELDS} } }`,
    { id }
  );
  return data.book;
}

// Semantic search over the pgvector book-chunk embeddings. Results come back
// already ranked by relevance (best match first); the server only returns
// published catalog books.
export async function semanticSearchBooks(query, limit = 20) {
  const data = await graphql(
    `query ($query: String!, $limit: Int) {
       semanticSearch(query: $query, limit: $limit) { ${BOOK_FIELDS} }
     }`,
    { query, limit }
  );
  return data.semanticSearch || [];
}

// --- Recommendations & personalized previews (recommendation-system and
// personalized-preview AI features bridged in apps/api/apps/recommendations).

const RECOMMENDATION_REASON_FIELDS = `
  reasonType contribution
  matchedTopics matchedRelatedSubjects matchedAuthors matchedGoals
  relatedBookTitle relatedInteractionTypes ratingScore
`;

export async function fetchRecommendations(limit = 6) {
  const data = await graphql(
    `query ($limit: Int) {
       recommendations(limit: $limit) {
         userState algorithmVersion
         items {
           rank score source
           book { ${BOOK_FIELDS} }
           reasons { ${RECOMMENDATION_REASON_FIELDS} }
         }
       }
     }`,
    { limit }
  );
  return data.recommendations;
}

export async function fetchWhyRecommended(bookId) {
  const data = await graphql(
    `query ($bookId: UUID!) {
       whyRecommended(bookId: $bookId) {
         source explanation
         reasons { ${RECOMMENDATION_REASON_FIELDS} }
       }
     }`,
    { bookId }
  );
  return data.whyRecommended;
}

export async function fetchPersonalizedPreview(bookId, language = null) {
  const data = await graphql(
    `query ($bookId: UUID!, $language: String) {
       personalizedPreview(bookId: $bookId, language: $language) {
         preview language
         book { id title }
       }
     }`,
    { bookId, language }
  );
  return data.personalizedPreview;
}

export async function fetchReviews(bookId, options = {}) {
  const { rating = null, sort = 'newest', limit = 100, offset = 0 } = options;
  const data = await graphql(
    `query ($id: UUID!, $rating: Int, $sort: String, $limit: Int, $offset: Int) {
       bookReviews(
         bookId: $id, rating: $rating, sort: $sort, limit: $limit, offset: $offset
       ) { ${REVIEW_FIELDS} }
     }`,
    { id: bookId, rating, sort, limit, offset }
  );
  return data.bookReviews || [];
}

// AI-generated review summary + clickable keyword themes (Amazon-style).
// Returns null when the book has no published reviews or the feature is off.
export async function fetchReviewSummary(bookId) {
  const data = await graphql(
    `query ($bookId: UUID!) {
       reviewSummary(bookId: $bookId) {
         summary source reviewCount totalReviews averageRating generatedAt
         keywords { label sentiment mentionCount reviewIds }
       }
     }`,
    { bookId }
  );
  return data.reviewSummary || null;
}

export async function createReview(bookId, rating, title, body) {
  const data = await graphql(
    `mutation ($bookId: UUID!, $rating: Int!, $title: String, $body: String) {
       createReview(bookId: $bookId, rating: $rating, title: $title, body: $body) {
         review { ${REVIEW_FIELDS} }
       }
     }`,
    { bookId, rating, title, body }
  );
  return data.createReview.review;
}

export async function updateReview(reviewId, rating, title, body) {
  const data = await graphql(
    `mutation ($reviewId: ID!, $rating: Int!, $title: String, $body: String) {
       updateReview(reviewId: $reviewId, rating: $rating, title: $title, body: $body) {
         review { ${REVIEW_FIELDS} }
       }
     }`,
    { reviewId, rating, title, body }
  );
  return data.updateReview.review;
}

export async function deleteReview(reviewId) {
  const data = await graphql(
    `mutation ($reviewId: ID!) { deleteReview(reviewId: $reviewId) { ok } }`,
    { reviewId }
  );
  return data.deleteReview.ok;
}

export async function reportReview(reviewId, reason = '') {
  const data = await graphql(
    `mutation ($reviewId: ID!, $reason: String) {
       reportReview(reviewId: $reviewId, reason: $reason) { ok }
     }`,
    { reviewId, reason }
  );
  return data.reportReview.ok;
}

export async function toggleReviewHelpful(reviewId) {
  const data = await graphql(
    `mutation ($reviewId: ID!) {
       toggleReviewHelpful(reviewId: $reviewId) {
         ok helpfulCount markedHelpful
       }
     }`,
    { reviewId }
  );
  return data.toggleReviewHelpful;
}

export async function createOrder(payload) {
  const data = await graphql(
    `mutation (
       $email: String!, $firstName: String!, $lastName: String!,
       $street: String!, $city: String!, $postalCode: String!,
       $state: String!, $country: String!, $phone: String!,
       $paymentMethod: String!, $promoCode: String, $items: [OrderItemInput!]!
     ) {
       createOrder(
         email: $email, firstName: $firstName, lastName: $lastName,
         street: $street, city: $city, postalCode: $postalCode,
         state: $state, country: $country, phone: $phone,
         paymentMethod: $paymentMethod, promoCode: $promoCode, items: $items
       ) {
         order { id email subtotal discountTotal taxTotal totalPrice status itemCount }
       }
     }`,
    payload
  );
  return data.createOrder.order;
}

// --- Server-side cart (signed-in customers; see apps/api/apps/graphql/cart.py)

const CART_ITEM_FIELDS = `id quantity book { id }`;
const CART_FIELDS = `id items { ${CART_ITEM_FIELDS} }`;

// Server cart -> the bag shape StoreContext uses: [{ id: bookId, qty }].
export function cartToBag(cart) {
  if (!cart || !cart.items) return [];
  return cart.items.map((item) => ({ id: item.book.id, qty: item.quantity }));
}

export async function fetchCart() {
  const data = await graphql(`query { cart { ${CART_FIELDS} } }`);
  return data.cart; // null for guests
}

export async function cartAdd(bookId, quantity = 1) {
  const data = await graphql(
    `mutation ($bookId: UUID!, $quantity: Int!) {
       cartAdd(bookId: $bookId, quantity: $quantity) { cart { ${CART_FIELDS} } }
     }`,
    { bookId, quantity }
  );
  return data.cartAdd.cart;
}

export async function cartSetQuantity(bookId, quantity) {
  const data = await graphql(
    `mutation ($bookId: UUID!, $quantity: Int!) {
       cartSetQuantity(bookId: $bookId, quantity: $quantity) { cart { ${CART_FIELDS} } }
     }`,
    { bookId, quantity }
  );
  return data.cartSetQuantity.cart;
}

export async function cartRemove(bookId) {
  const data = await graphql(
    `mutation ($bookId: UUID!) {
       cartRemove(bookId: $bookId) { cart { ${CART_FIELDS} } }
     }`,
    { bookId }
  );
  return data.cartRemove.cart;
}

export async function cartClear() {
  const data = await graphql(`mutation { cartClear { ok } }`);
  return data.cartClear.ok;
}

export async function cartMerge(items) {
  const data = await graphql(
    `mutation ($items: [CartMergeItem!]!) {
       cartMerge(items: $items) { cart { ${CART_FIELDS} } }
     }`,
    { items }
  );
  return data.cartMerge.cart;
}

// --- Order history (signed-in customers; see apps/api/apps/graphql/orders.py)

const ORDER_ITEM_FIELDS = `
  id quantity unitPrice
  book {
    id title slug coverUrl price
    readerAccess { owned canRead canDownload hasPdf progressPage progressBps }
  }
`;
const ORDER_FIELDS = `
  id status totalPrice itemCount createdAt
  email firstName lastName street city state postalCode country phone
  paymentMethod subtotal discountTotal taxTotal
  items { ${ORDER_ITEM_FIELDS} }
`;

export async function fetchMyOrders() {
  const data = await graphql(`query { myOrders { ${ORDER_FIELDS} } }`);
  return data.myOrders || []; // null for guests -> empty list
}

export async function fetchOrder(id) {
  const data = await graphql(
    `query ($id: Int!) { order(id: $id) { ${ORDER_FIELDS} } }`,
    { id }
  );
  return data.order;
}

const READING_ENTRY_FIELDS = `
  id status rating finishedDate createdAt updatedAt
  book { ${BOOK_FIELDS} }
`;

export async function fetchReadingList() {
  const data = await graphql(`query { myReadingList { ${READING_ENTRY_FIELDS} } }`);
  return data.myReadingList || [];
}

export async function setReadingStatus(bookId, status, rating = null, finishedDate = null) {
  const data = await graphql(
    `mutation ($id: UUID!, $status: String!, $rating: Int, $finishedDate: String) {
       setReadingStatus(bookId: $id, status: $status, rating: $rating, finishedDate: $finishedDate) {
         entry { ${READING_ENTRY_FIELDS} }
       }
     }`,
    { id: bookId, status, rating, finishedDate }
  );
  return data.setReadingStatus.entry;
}

export async function removeReadingStatus(bookId) {
  const data = await graphql(
    `mutation ($id: UUID!) { removeReadingStatus(bookId: $id) { ok } }`,
    { id: bookId }
  );
  return data.removeReadingStatus.ok;
}

export async function fetchMyReviews() {
  const data = await graphql(
    `query {
       myReviews {
         id rating title body status verifiedPurchase createdAt updatedAt
         book { id title }
         user { id username firstName lastName }
       }
     }`
  );
  return data.myReviews || [];
}

export async function updatePreferences(preferences) {
  const data = await graphql(
    `mutation ($prefs: String!) {
       updatePreferences(preferences: $prefs) {
         user { id username email firstName lastName preferences }
       }
     }`,
    { prefs: JSON.stringify(preferences) }
  );
  return data.updatePreferences.user;
}

export async function updateProfile(payload) {
  const data = await graphql(
    `mutation ($firstName: String!, $lastName: String!, $email: String!) {
       updateProfile(firstName: $firstName, lastName: $lastName, email: $email) {
         user { id username email firstName lastName preferences }
       }
     }`,
    payload
  );
  return data.updateProfile.user;
}

export async function fetchJournalArticles() {
  const data = await graphql(
    `query {
       journalArticles {
         id slug title issueLabel headline dek body quote quoteAttribution
       }
     }`
  );
  return data.journalArticles || [];
}

export async function subscribeNewsletter(email) {
  const response = await fetch(`${API_ROOT}api/newsletter/`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || `Subscription failed (${response.status})`);
  }
  return payload;
}

export async function signIn(email, password) {
  const payload = await authPost('signin/', { email, password });
  invalidateCsrfToken();
  return payload.user;
}

export async function register(payload) {
  const result = await authPost('register/', payload);
  invalidateCsrfToken();
  return result.user;
}

export async function signOut() {
  await authPost('signout/', {});
  invalidateCsrfToken();
}

export async function fetchMe() {
  const response = await fetch(`${API_ROOT}api/auth/me/`, {
    credentials: 'include',
  });
  if (!response.ok) return null;
  const payload = await response.json().catch(() => ({}));
  return payload.user || null;
}

// Google OAuth: the browser leaves the SPA for these, so they are plain URLs
// rather than fetch calls. See apps/api/apps/accounts/google.py.
export const GOOGLE_LOGIN_URL = `${API_ROOT}api/auth/google/login/`;

export async function fetchGoogleStatus() {
  const response = await fetch(`${API_ROOT}api/auth/google/status/`);
  if (!response.ok) return false;
  const payload = await response.json().catch(() => ({}));
  return Boolean(payload.configured);
}

// --- Protected PDF reader (see apps/api/apps/graphql/reader.py) -------------

const READER_BOOKMARK_FIELDS = `id assetId page offsetRatio label createdAt`;

const READER_SESSION_FIELDS = `
  ticket expiresAt
  book { id title slug }
  asset { id format versionLabel sizeBytes mimeType }
  permissions { canRead canDownload }
  progress { assetId page offsetRatio progressBps lastReadAt }
  bookmarks { ${READER_BOOKMARK_FIELDS} }
`;

export async function openReaderSession(bookId, assetId = null) {
  const data = await graphql(
    `mutation ($bookId: UUID!, $assetId: UUID) {
       readerSession(bookId: $bookId, assetId: $assetId) { ${READER_SESSION_FIELDS} }
     }`,
    { bookId, assetId }
  );
  return data.readerSession;
}

export async function saveReadingProgress(assetId, locator, progressBps) {
  const data = await graphql(
    `mutation ($assetId: UUID!, $locator: ReaderLocatorInput!, $progressBps: Int!) {
       readingProgressSet(assetId: $assetId, locator: $locator, progressBps: $progressBps) {
         progress { assetId page offsetRatio progressBps lastReadAt }
       }
     }`,
    {
      assetId,
      locator: { page: locator.page, offsetRatio: locator.offsetRatio ?? null },
      progressBps,
    }
  );
  return data.readingProgressSet.progress;
}

export async function createReaderBookmark(assetId, locator, label = '') {
  const data = await graphql(
    `mutation ($assetId: UUID!, $locator: ReaderLocatorInput!, $label: String) {
       bookmarkCreate(assetId: $assetId, locator: $locator, label: $label) {
         bookmark { ${READER_BOOKMARK_FIELDS} }
       }
     }`,
    {
      assetId,
      locator: { page: locator.page, offsetRatio: locator.offsetRatio ?? null },
      label,
    }
  );
  return data.bookmarkCreate.bookmark;
}

export async function deleteReaderBookmark(id) {
  const data = await graphql(
    `mutation ($id: UUID!) { bookmarkDelete(id: $id) { ok } }`,
    { id }
  );
  return data.bookmarkDelete.ok;
}

export async function fetchContinueReading(limit = 8) {
  const data = await graphql(
    `query ($limit: Int) {
       continueReading(limit: $limit) {
         assetId
         book {
           id title slug coverUrl
           author { id name }
         }
         progress { page progressBps lastReadAt }
       }
     }`,
    { limit }
  );
  return data.continueReading || [];
}

const LIBRARY_ENTRY_FIELDS = `
  assetId
  book { id title slug coverUrl author { id name } }
  progress { page progressBps lastReadAt }
`;

// Every book the signed-in user currently owns and can open in the reader,
// including ones they have not started yet.
export async function fetchMyLibrary(limit = 120) {
  const data = await graphql(
    `query ($limit: Int) {
       myLibrary(limit: $limit) { ${LIBRARY_ENTRY_FIELDS} }
     }`,
    { limit }
  );
  return data.myLibrary || [];
}

// Authenticated byte-range endpoint. The reader ticket travels in the
// Authorization header, never in this URL.
export function readerContentUrl(assetId) {
  return apiUrl(`api/reader/assets/${assetId}/content/`);
}
