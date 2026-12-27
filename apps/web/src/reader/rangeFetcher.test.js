import { describe, expect, it, vi } from 'vitest';
import { ReaderRangeFetcher } from './rangeFetcher.js';

function response(status, body, jsonBody = null) {
  return {
    status,
    ok: status >= 200 && status < 300,
    async arrayBuffer() {
      return body.buffer.slice(body.byteOffset, body.byteOffset + body.byteLength);
    },
    async json() {
      if (jsonBody) return jsonBody;
      throw new Error('no json');
    },
  };
}

function setupSession(overrides = {}) {
  const session = {
    ticket: 'ticket-1',
    expiresAt: new Date(Date.now() + 10 * 60 * 1000).toISOString(),
    ...overrides,
  };
  const state = { session, refreshCount: 0 };
  const getSession = () => state.session;
  const refreshTicket = vi.fn(async () => {
    state.refreshCount += 1;
    state.session = {
      ...state.session,
      ticket: `ticket-${state.refreshCount + 1}`,
      expiresAt: new Date(Date.now() + 10 * 60 * 1000).toISOString(),
    };
    return state.session;
  });
  return { state, getSession, refreshTicket };
}

describe('ReaderRangeFetcher', () => {
  it('sends credentials, bearer ticket, and inclusive Range header', async () => {
    const { getSession, refreshTicket } = setupSession();
    const fetchImpl = vi.fn(async () =>
      response(206, new Uint8Array([1, 2, 3, 4]))
    );
    const fetcher = new ReaderRangeFetcher({
      assetId: 'asset-1',
      sizeBytes: 100,
      getSession,
      refreshTicket,
      fetchImpl,
    });
    const bytes = await fetcher.fetchRange(10, 13);
    expect(Array.from(bytes)).toEqual([1, 2, 3, 4]);
    expect(fetchImpl).toHaveBeenCalledTimes(1);
    const [url, options] = fetchImpl.mock.calls[0];
    expect(url).toBe('/api/reader/assets/asset-1/content/');
    expect(options.credentials).toBe('include');
    expect(options.headers.Authorization).toBe('Bearer ticket-1');
    expect(options.headers.Range).toBe('bytes=10-13');
    expect(refreshTicket).not.toHaveBeenCalled();
  });

  it('clamps ranges to the file bounds and trims a full 200 response', async () => {
    const { getSession, refreshTicket } = setupSession();
    const full = Uint8Array.from({ length: 100 }, (_, index) => index);
    const fetchImpl = vi.fn(async () => response(200, full));
    const fetcher = new ReaderRangeFetcher({
      assetId: 'asset-1',
      sizeBytes: 100,
      getSession,
      refreshTicket,
      fetchImpl,
    });
    const bytes = await fetcher.fetchRange(95, 200);
    expect(Array.from(bytes)).toEqual([95, 96, 97, 98, 99]);
    expect(fetchImpl.mock.calls[0][1].headers.Range).toBe('bytes=95-99');
  });

  it('refreshes proactively when the ticket is close to expiry', async () => {
    const { state, getSession, refreshTicket } = setupSession({
      expiresAt: new Date(Date.now() + 15 * 1000).toISOString(),
    });
    const fetchImpl = vi.fn(async () => response(206, new Uint8Array([9])));
    const fetcher = new ReaderRangeFetcher({
      assetId: 'asset-1',
      sizeBytes: 100,
      getSession,
      refreshTicket,
      fetchImpl,
    });
    await fetcher.fetchRange(0, 0);
    expect(state.refreshCount).toBe(1);
    expect(fetchImpl.mock.calls[0][1].headers.Authorization).toBe('Bearer ticket-2');
  });

  it('refreshes once on 401 and retries the range', async () => {
    const { state, getSession, refreshTicket } = setupSession();
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(response(401, new Uint8Array()))
      .mockResolvedValueOnce(response(206, new Uint8Array([7, 8])));
    const fetcher = new ReaderRangeFetcher({
      assetId: 'asset-1',
      sizeBytes: 100,
      getSession,
      refreshTicket,
      fetchImpl,
    });
    const bytes = await fetcher.fetchRange(5, 6);
    expect(Array.from(bytes)).toEqual([7, 8]);
    expect(state.refreshCount).toBe(1);
    expect(fetchImpl).toHaveBeenCalledTimes(2);
    expect(fetchImpl.mock.calls[1][1].headers.Authorization).toBe('Bearer ticket-2');
  });

  it('maps 403 and refresh failures to reader error codes', async () => {
    const first = setupSession();
    const fetch403 = vi.fn(async () =>
      response(403, new Uint8Array(), {
        error: 'access_revoked',
        message: 'Access revoked',
      })
    );
    const fetcher403 = new ReaderRangeFetcher({
      assetId: 'asset-1',
      sizeBytes: 100,
      getSession: first.getSession,
      refreshTicket: first.refreshTicket,
      fetchImpl: fetch403,
    });
    await expect(fetcher403.fetchRange(0, 9)).rejects.toMatchObject({
      code: 'ACCESS_ENDED',
      message: 'Access revoked',
    });

    const second = setupSession();
    const refreshDenied = vi.fn(async () => {
      const error = new Error('You do not have access');
      error.code = 'READER_ACCESS_DENIED';
      throw error;
    });
    const fetch401 = vi.fn(async () => response(401, new Uint8Array()));
    const fetcherRefresh = new ReaderRangeFetcher({
      assetId: 'asset-1',
      sizeBytes: 100,
      getSession: second.getSession,
      refreshTicket: refreshDenied,
      fetchImpl: fetch401,
    });
    await expect(fetcherRefresh.fetchRange(0, 9)).rejects.toMatchObject({
      code: 'ACCESS_ENDED',
    });

    const third = setupSession();
    const refreshExpired = vi.fn(async () => {
      const error = new Error('Sign in');
      error.code = 'UNAUTHENTICATED';
      throw error;
    });
    const fetcherAuth = new ReaderRangeFetcher({
      assetId: 'asset-1',
      sizeBytes: 100,
      getSession: third.getSession,
      refreshTicket: refreshExpired,
      fetchImpl: fetch401,
    });
    await expect(fetcherAuth.fetchRange(0, 9)).rejects.toMatchObject({
      code: 'AUTH_REQUIRED',
    });
  });

  it('does not retry more than once when the refreshed ticket is still 401', async () => {
    const { getSession, refreshTicket } = setupSession();
    const fetchImpl = vi.fn(async () => response(401, new Uint8Array()));
    const fetcher = new ReaderRangeFetcher({
      assetId: 'asset-1',
      sizeBytes: 100,
      getSession,
      refreshTicket,
      fetchImpl,
    });
    await expect(fetcher.fetchRange(0, 9)).rejects.toMatchObject({
      code: 'AUTH_REQUIRED',
    });
    expect(refreshTicket).toHaveBeenCalledTimes(1);
    expect(fetchImpl).toHaveBeenCalledTimes(2);
  });
});
