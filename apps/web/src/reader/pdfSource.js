// PDF.js setup and authenticated byte-range loading for the protected reader.
//
// PDF bytes never come from a public URL: every range request goes to
// `/api/reader/assets/<assetId>/content/` with the session cookie (credentials:
// 'include') and the short-lived reader ticket in `Authorization: Bearer ...`.
// An expired ticket is refreshed once per request without reloading the book.

import * as pdfjsLib from 'pdfjs-dist';
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import { ReaderRangeFetcher, ReaderRequestError } from './rangeFetcher.js';

pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;

export { pdfjsLib, ReaderRequestError, ReaderRangeFetcher };

// Small books are fetched in one authenticated request (one B2 round-trip is
// much faster than many small ranges). Larger books use byte ranges with a
// generous chunk size so opening only fetches the structure and nearby pages.
export const FULL_FETCH_THRESHOLD_BYTES = 10 * 1024 * 1024;
export const INITIAL_CHUNK_BYTES = 512 * 1024;
export const RANGE_CHUNK_BYTES = 512 * 1024;
const ASSET_BASE = `${import.meta.env.BASE_URL || '/'}pdfjs/`;

// PDF.js range transport. `begin` is inclusive and `end` is exclusive, matching
// PDF.js's ChunkedStreamManager contract; HTTP Range's end is inclusive.
export class ReaderRangeTransport extends pdfjsLib.PDFDataRangeTransport {
  constructor({
    length,
    initialData,
    fetcher,
    contentDispositionFilename,
    onAccessEnded,
    onAuthRequired,
    onError,
  }) {
    super(length, initialData, false, contentDispositionFilename || null);
    this.fetcher = fetcher;
    this.onAccessEnded = onAccessEnded;
    this.onAuthRequired = onAuthRequired;
    this.onError = onError;
    this.aborted = false;
    this.abortController = new AbortController();
  }

  async requestDataRange(begin, end) {
    if (this.aborted) return;
    const lastByte = Math.min(this.length, end) - 1;
    if (begin > lastByte || begin < 0) return;
    try {
      const chunk = await this.fetcher.fetchRange(
        begin,
        lastByte,
        this.abortController.signal
      );
      if (this.aborted) return;
      this.onDataRange(begin, chunk);
    } catch (error) {
      if (this.aborted || error?.name === 'AbortError') return;
      if (error?.code === 'ACCESS_ENDED') {
        this.onAccessEnded?.(error);
      } else if (error?.code === 'AUTH_REQUIRED') {
        this.onAuthRequired?.(error);
      } else {
        this.onError?.(error);
      }
      this.abort();
    }
  }

  abort() {
    this.aborted = true;
    try {
      this.abortController.abort();
    } catch {
      // Ignore double-abort errors.
    }
  }
}

export async function createReaderPdfSource({
  getSession,
  refreshTicket,
  onAccessEnded,
  onAuthRequired,
  onError,
  fetchImpl,
  initialChunkSize = INITIAL_CHUNK_BYTES,
}) {
  const session = getSession();
  if (!session?.asset?.id || !session?.ticket) {
    throw new ReaderRequestError('Missing reading session.', 'AUTH_REQUIRED');
  }
  const size = Number(session.asset.sizeBytes) || 0;
  const fetcher = new ReaderRangeFetcher({
    assetId: session.asset.id,
    sizeBytes: size,
    getSession,
    refreshTicket,
    fetchImpl,
  });

  const pdfOptions = {
    enableXfa: false,
    cMapUrl: `${ASSET_BASE}cmaps/`,
    cMapPacked: true,
    standardFontDataUrl: `${ASSET_BASE}standard_fonts/`,
    wasmUrl: `${ASSET_BASE}wasm/`,
    iccUrl: `${ASSET_BASE}iccs/`,
    useSystemFonts: true,
  };

  if (size > 0 && size <= FULL_FETCH_THRESHOLD_BYTES) {
    const data = await fetcher.fetchRange(0, size - 1);
    const loadingTask = pdfjsLib.getDocument({ ...pdfOptions, data });
    return { loadingTask, transport: null, fetcher };
  }

  const initialLength = Math.max(1, Math.min(initialChunkSize, size));
  const initialData = await fetcher.fetchRange(0, initialLength - 1);
  const transport = new ReaderRangeTransport({
    length: size,
    initialData,
    fetcher,
    onAccessEnded,
    onAuthRequired,
    onError,
  });

  const loadingTask = pdfjsLib.getDocument({
    ...pdfOptions,
    range: transport,
    rangeChunkSize: RANGE_CHUNK_BYTES,
    disableAutoFetch: true,
  });

  return { loadingTask, transport, fetcher };
}
