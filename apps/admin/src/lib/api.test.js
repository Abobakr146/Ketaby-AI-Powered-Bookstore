import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  api,
  ApiError,
  buildQuery,
  invalidateCsrfToken,
  onUnauthorized,
} from './api.js';

function jsonResponse(body, { status = 200, contentType = 'application/json' } = {}) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: {
      get: (name) => (name.toLowerCase() === 'content-type' ? contentType : null),
    },
    json: async () => body,
  };
}

beforeEach(() => {
  invalidateCsrfToken();
});

afterEach(() => {
  invalidateCsrfToken();
});

describe('buildQuery', () => {
  it('omits empty values and encodes the rest', () => {
    expect(buildQuery({ search: 'ada byron', page: 2, empty: '', nil: null, undef: undefined })).toBe(
      '?search=ada+byron&page=2'
    );
    expect(buildQuery({})).toBe('');
  });
});

describe('api client', () => {
  it('fetches a CSRF token and sends it on mutations', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ ok: true, csrfToken: 'tok-1' }))
      .mockResolvedValueOnce(jsonResponse({ updated: 1 }));
    vi.stubGlobal('fetch', fetchMock);

    const data = await api.post('/books/bulk/', { action: 'draft', ids: ['a'] });
    expect(data).toEqual({ updated: 1 });
    expect(fetchMock).toHaveBeenNthCalledWith(1, '/api/csrf/', {
      credentials: 'include',
    });
    const [url, options] = fetchMock.mock.calls[1];
    expect(url).toBe('/api/admin/books/bulk/');
    expect(options.method).toBe('POST');
    expect(options.credentials).toBe('include');
    expect(options.headers['X-CSRFToken']).toBe('tok-1');
    expect(JSON.parse(options.body)).toEqual({ action: 'draft', ids: ['a'] });
  });

  it('retries a mutation once after an HTML CSRF 403 with a fresh token', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ ok: true, csrfToken: 'old' }))
      .mockResolvedValueOnce(jsonResponse(null, { status: 403, contentType: 'text/html' }))
      .mockResolvedValueOnce(jsonResponse({ ok: true, csrfToken: 'new' }))
      .mockResolvedValueOnce(jsonResponse({ saved: true }));
    vi.stubGlobal('fetch', fetchMock);

    const data = await api.patch('/books/1/', { title: 'x' });
    expect(data).toEqual({ saved: true });
    expect(fetchMock).toHaveBeenCalledTimes(4);
    expect(fetchMock.mock.calls[3][1].headers['X-CSRFToken']).toBe('new');
  });

  it('does not retry JSON permission errors', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ ok: true, csrfToken: 'tok' }))
      .mockResolvedValueOnce(
        jsonResponse({ error: 'Missing permission.', code: 'forbidden' }, { status: 403 })
      );
    vi.stubGlobal('fetch', fetchMock);

    await expect(api.post('/books/bulk/', {})).rejects.toMatchObject({
      status: 403,
      code: 'forbidden',
      message: 'Missing permission.',
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('normalizes validation errors with fields', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValueOnce(jsonResponse({ ok: true, csrfToken: 'tok' }))
        .mockResolvedValueOnce(
          jsonResponse(
            { error: 'Please correct the errors below.', fields: { price: ['bad'] } },
            { status: 400 }
          )
        )
    );

    await expect(api.patch('/books/1/', {})).rejects.toMatchObject({
      message: 'Please correct the errors below.',
      status: 400,
      fields: { price: ['bad'] },
    });
  });

  it('fires unauthorized handlers on 401 responses', async () => {
    const handler = vi.fn();
    const off = onUnauthorized(handler);
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValueOnce(
        jsonResponse({ error: 'Authentication required.' }, { status: 401 })
      )
    );

    await expect(api.get('/me/')).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalledTimes(1);
    off();
  });
});
