// Authenticated byte-range requests for the protected reader endpoint.
// Kept free of PDF.js imports so it can be unit-tested in isolation.

import { readerContentUrl } from '../services/api.js';

const REFRESH_LEEWAY_SECONDS = 60;

export class ReaderRequestError extends Error {
  constructor(message, code = 'RANGE_FAILED', status = 0) {
    super(message);
    this.name = 'ReaderRequestError';
    this.code = code;
    this.status = status;
  }
}

function ticketExpirySeconds(expiresAt) {
  if (typeof expiresAt === 'number') return expiresAt;
  const parsed = Date.parse(expiresAt || '');
  return Number.isFinite(parsed) ? parsed / 1000 : 0;
}

export function classifyRefreshError(error) {
  if (error?.code === 'READER_ACCESS_DENIED') {
    return new ReaderRequestError(
      error.message || 'You no longer have access to this book.',
      'ACCESS_ENDED'
    );
  }
  if (error?.code === 'UNAUTHENTICATED') {
    return new ReaderRequestError(
      error.message || 'Your session has expired. Sign in to continue reading.',
      'AUTH_REQUIRED'
    );
  }
  if (error?.code === 'READER_DISABLED') {
    return new ReaderRequestError(
      error.message || 'The reader is not available.',
      'READER_DISABLED'
    );
  }
  return new ReaderRequestError(
    error?.message || 'Could not refresh the reading session.',
    'RANGE_FAILED'
  );
}

export class ReaderRangeFetcher {
  constructor({ assetId, sizeBytes, getSession, refreshTicket, fetchImpl }) {
    this.assetId = assetId;
    this.sizeBytes = sizeBytes;
    this.getSession = getSession;
    this.refreshTicket = refreshTicket;
    this.fetchImpl = fetchImpl || ((...args) => fetch(...args));
    this.url = readerContentUrl(assetId);
    this.refreshPromise = null;
  }

  async _refresh() {
    if (!this.refreshPromise) {
      this.refreshPromise = Promise.resolve()
        .then(() => this.refreshTicket())
        .catch((error) => {
          throw classifyRefreshError(error);
        })
        .finally(() => {
          this.refreshPromise = null;
        });
    }
    return this.refreshPromise;
  }

  async _ticket() {
    const session = this.getSession();
    if (!session?.ticket) {
      throw new ReaderRequestError('Missing reading session.', 'AUTH_REQUIRED');
    }
    const remaining = ticketExpirySeconds(session.expiresAt) - Date.now() / 1000;
    if (remaining <= REFRESH_LEEWAY_SECONDS) {
      await this._refresh();
      return this.getSession().ticket;
    }
    return session.ticket;
  }

  async _request(start, endInclusive, ticket, signal) {
    return this.fetchImpl(this.url, {
      method: 'GET',
      credentials: 'include',
      signal,
      headers: {
        Authorization: `Bearer ${ticket}`,
        Range: `bytes=${start}-${endInclusive}`,
      },
    });
  }

  async fetchRange(start, endInclusive, signal) {
    const clampedStart = Math.max(0, Math.min(start, this.sizeBytes - 1));
    const clampedEnd = Math.max(
      clampedStart,
      Math.min(endInclusive, this.sizeBytes - 1)
    );

    let ticket = await this._ticket();
    let response;
    try {
      response = await this._request(clampedStart, clampedEnd, ticket, signal);
    } catch (error) {
      if (error?.name === 'AbortError') throw error;
      throw new ReaderRequestError('Could not reach the book service.', 'RANGE_FAILED');
    }

    if (response.status === 401) {
      await this._refresh();
      ticket = this.getSession().ticket;
      try {
        response = await this._request(clampedStart, clampedEnd, ticket, signal);
      } catch (error) {
        if (error?.name === 'AbortError') throw error;
        throw new ReaderRequestError('Could not reach the book service.', 'RANGE_FAILED');
      }
    }

    if (response.status === 403) {
      let payload = {};
      try {
        payload = await response.json();
      } catch {
        payload = {};
      }
      const code =
        payload.error === 'authentication_required' ? 'AUTH_REQUIRED' : 'ACCESS_ENDED';
      throw new ReaderRequestError(
        payload.message || 'You no longer have access to this book.',
        code,
        response.status
      );
    }
    if (response.status === 401) {
      throw new ReaderRequestError(
        'Your reading session has expired.',
        'AUTH_REQUIRED',
        response.status
      );
    }
    if (!response.ok) {
      throw new ReaderRequestError(
        `The book could not be loaded (${response.status}).`,
        'RANGE_FAILED',
        response.status
      );
    }

    const expected = clampedEnd - clampedStart + 1;
    let bytes = new Uint8Array(await response.arrayBuffer());
    // If the server (or an upstream) returned the whole file for a range
    // request, trim to the requested window.
    if (response.status === 200 && bytes.length > expected) {
      bytes = bytes.slice(clampedStart, clampedStart + expected);
    }
    if (bytes.length === 0) {
      throw new ReaderRequestError('The book returned an empty response.', 'RANGE_FAILED');
    }
    return bytes;
  }
}
