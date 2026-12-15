// HTTP client for the Django backend (apps/api).
//
// GraphQL:  POST VITE_API_URL            (default http://127.0.0.1:8000/graphql/)
// Auth:     POST <api-root>api/auth/...  (session cookie, credentials:
//           'include', so sign-in persists across GraphQL mutations)
//
// Set VITE_API_URL in apps/web/.env.local (see .env.example at repo root).

const GRAPHQL_URL =
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/graphql/';
const API_ROOT = GRAPHQL_URL.replace(/\/graphql\/?$/, '/');

// Django CSRF: GET /api/csrf/ sets the csrftoken cookie; GraphQL POSTs send
// it back as X-CSRFToken. Login/logout rotate the token, so invalidate then.
let csrfTokenPromise = null;

function readCookie(name) {
  const match = document.cookie
    .split(';')
    .map((part) => part.trim())
    .find((part) => part.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null;
}

async function ensureCsrfToken() {
  const existing = readCookie('csrftoken');
  if (existing) return existing;
  if (!csrfTokenPromise) {
    csrfTokenPromise = fetch(`${API_ROOT}api/csrf/`, {
      credentials: 'include',
    })
      .then(() => readCookie('csrftoken'))
      .catch(() => null)
      .finally(() => {
        csrfTokenPromise = null;
      });
  }
  return csrfTokenPromise;
}

function invalidateCsrfToken() {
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
    const message =
      (payload && payload.errors && payload.errors[0] && payload.errors[0].message) ||
      `API request failed (${response.status})`;
    throw new Error(message);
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
  id title slug isbn description price pageCount format
  averageRating totalReviews coverUrl metaData
  author { id name about }
  publisher { id name }
  language { code name }
  category { id name slug }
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

export async function fetchReviews(bookId) {
  const data = await graphql(
    `query ($id: UUID!) {
       bookReviews(bookId: $id) {
         id rating title body createdAt
         user { id username firstName lastName }
       }
     }`,
    { id: bookId }
  );
  return data.bookReviews || [];
}

export async function createReview(bookId, rating, title, body) {
  const data = await graphql(
    `mutation ($id: UUID!, $rating: Int!, $title: String!, $body: String) {
       createReview(bookId: $id, rating: $rating, title: $title, body: $body) {
         review { id rating title body }
       }
     }`,
    { bookId, rating, title, body }
  );
  return data.createReview.review;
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
         id rating title body createdAt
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
