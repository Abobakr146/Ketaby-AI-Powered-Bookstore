// JSON client for the staff API (/api/admin/).
//
// Uses the same-origin Django session cookie and CSRF token (GET /api/csrf/).
// The CSRF token is cached in memory and refreshed after login/logout, or
// automatically once when a mutating request hits a CSRF rejection.

let csrfToken = null;
let csrfPromise = null;
const unauthorizedHandlers = new Set();

export class ApiError extends Error {
  constructor(message, { status = 0, fields = null, code = null } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.fields = fields;
    this.code = code;
  }
}

export function onUnauthorized(handler) {
  unauthorizedHandlers.add(handler);
  return () => unauthorizedHandlers.delete(handler);
}

function readCookie(name) {
  if (typeof document === 'undefined') return null;
  const match = document.cookie
    .split(';')
    .map((part) => part.trim())
    .find((part) => part.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null;
}

export function invalidateCsrfToken() {
  csrfToken = null;
  csrfPromise = null;
}

async function ensureCsrfToken() {
  if (csrfToken) return csrfToken;
  if (!csrfPromise) {
    csrfPromise = fetch('/api/csrf/', { credentials: 'include' })
      .then((response) => response.json().catch(() => ({})))
      .then((payload) => {
        csrfToken = payload.csrfToken || readCookie('csrftoken');
        return csrfToken;
      })
      .catch(() => null)
      .finally(() => {
        csrfPromise = null;
      });
  }
  return csrfPromise;
}

async function parseBody(response) {
  const contentType = response.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) return null;
  try {
    return await response.json();
  } catch {
    return null;
  }
}

export async function apiRequest(path, { method = 'GET', body, retryCsrf = true } = {}) {
  const headers = { Accept: 'application/json' };
  let payload;
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  if (method !== 'GET' && method !== 'HEAD') {
    const token = await ensureCsrfToken();
    if (token) headers['X-CSRFToken'] = token;
  }

  let response;
  try {
    response = await fetch(`/api/admin${path}`, {
      method,
      credentials: 'include',
      headers,
      body: payload,
    });
  } catch {
    throw new ApiError(
      'Could not reach the Ketaby API. Check that the backend is running.',
      { status: 0 }
    );
  }

  const data = await parseBody(response);
  if (!response.ok) {
    // Django's CSRF rejection is an HTML 403 (data === null): refresh the
    // token and retry the mutation once. JSON 403s are real permission errors.
    if (response.status === 403 && retryCsrf && method !== 'GET' && data === null) {
      invalidateCsrfToken();
      return apiRequest(path, { method, body, retryCsrf: false });
    }
    if (response.status === 401) {
      unauthorizedHandlers.forEach((handler) => handler());
    }
    const message = (data && data.error) || `Request failed (${response.status}).`;
    throw new ApiError(message, {
      status: response.status,
      fields: (data && data.fields) || null,
      code: (data && data.code) || null,
    });
  }
  return data;
}

export const api = {
  get: (path) => apiRequest(path),
  post: (path, body = {}) => apiRequest(path, { method: 'POST', body }),
  patch: (path, body = {}) => apiRequest(path, { method: 'PATCH', body }),
  del: (path) => apiRequest(path, { method: 'DELETE' }),
};

export function buildQuery(params = {}) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, String(value));
    }
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}
