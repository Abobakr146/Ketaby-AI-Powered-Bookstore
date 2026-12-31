import { useEffect, useRef, useState } from 'react';
import { createReaderPdfSource } from './pdfSource.js';

// Loads a PDF.js document for the current reader session via the authenticated
// range loader. Ticket refreshes do not change the asset id, so they never
// recreate/reload the document — only auth refresh does.
export default function useReaderDocument({
  session,
  sessionRef,
  refreshTicket,
  reloadKey = 0,
  onAccessEnded,
  onAuthRequired,
}) {
  const [state, setState] = useState({
    status: 'idle',
    doc: null,
    numPages: 0,
    baseSize: null,
    error: null,
  });
  const callbacksRef = useRef({ onAccessEnded, onAuthRequired });
  callbacksRef.current = { onAccessEnded, onAuthRequired };

  const assetId = session?.asset?.id || null;
  const bookId = session?.book?.id || null;

  useEffect(() => {
    if (!assetId || !bookId) {
      setState({ status: 'idle', doc: null, numPages: 0, baseSize: null, error: null });
      return undefined;
    }
    let cancelled = false;
    let source = null;
    setState((prev) => ({
      ...prev,
      status: 'loading',
      doc: null,
      numPages: 0,
      baseSize: null,
      error: null,
    }));

    (async () => {
      try {
        source = await createReaderPdfSource({
          getSession: () => sessionRef.current,
          refreshTicket,
          onAccessEnded: (error) => callbacksRef.current.onAccessEnded?.(error),
          onAuthRequired: (error) => callbacksRef.current.onAuthRequired?.(error),
          onError: (error) => {
            // A fatal range failure after the first page loaded: replace the
            // reader with the reload screen instead of leaving pages stuck.
            if (!cancelled) {
              setState((prev) => ({ ...prev, status: 'error', error }));
            }
          },
        });
        const doc = await source.loadingTask.promise;
        if (cancelled) return;
        const firstPage = await doc.getPage(1);
        const viewport = firstPage.getViewport({ scale: 1 });
        if (cancelled) return;
        setState({
          status: 'ready',
          doc,
          numPages: doc.numPages,
          baseSize: { width: viewport.width, height: viewport.height },
          error: null,
        });
      } catch (error) {
        if (cancelled) return;
        if (error?.code === 'ACCESS_ENDED') {
          callbacksRef.current.onAccessEnded?.(error);
        } else if (error?.code === 'AUTH_REQUIRED') {
          callbacksRef.current.onAuthRequired?.(error);
        }
        setState((prev) => ({
          ...prev,
          status: 'error',
          error,
        }));
      }
    })();

    return () => {
      cancelled = true;
      try {
        source?.transport?.abort?.();
        source?.loadingTask?.destroy?.();
      } catch {
        // PDF.js teardown best-effort; the document is being replaced/unmounted.
      }
    };
    // `assetId`/`bookId` change only on a genuinely different file/book.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assetId, bookId, reloadKey]);

  return state;
}
