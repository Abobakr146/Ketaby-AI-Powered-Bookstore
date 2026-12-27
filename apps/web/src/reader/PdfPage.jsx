import { useEffect, useRef, useState } from 'react';
import { pdfjsLib } from './pdfSource.js';

// Renders one PDF page when it approaches the scroll viewport. Pages far away
// keep a correctly sized placeholder and release their canvas backing store.
export default function PdfPage({
  doc,
  pageNumber,
  scale,
  scrollEl,
  slotWidth,
  slotHeight,
  onRawSize,
  registerPage,
  renderQueue,
}) {
  const wrapperRef = useRef(null);
  const canvasRef = useRef(null);
  const textLayerRef = useRef(null);
  const [near, setNear] = useState(false);
  const [rendered, setRendered] = useState(false);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const el = wrapperRef.current;
    registerPage(pageNumber, el);
    return () => registerPage(pageNumber, null);
  }, [pageNumber, registerPage]);

  useEffect(() => {
    const el = wrapperRef.current;
    if (!el || !scrollEl) return undefined;
    if (typeof IntersectionObserver === 'undefined') {
      setNear(true);
      return undefined;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.target === el) setNear(entry.isIntersecting);
        }
      },
      { root: scrollEl, rootMargin: '900px 0px' }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [scrollEl]);

  useEffect(() => {
    if (!near || !doc) return undefined;
    let cancelled = false;
    let renderTask = null;
    let textLayer = null;

    setRendered(false);
    setFailed(false);

    (async () => {
      try {
        const page = await doc.getPage(pageNumber);
        if (cancelled) return;
        const baseViewport = page.getViewport({ scale: 1 });
        onRawSize?.(pageNumber, {
          width: baseViewport.width,
          height: baseViewport.height,
        });

        const viewport = page.getViewport({ scale });
        const canvas = canvasRef.current;
        const textDiv = textLayerRef.current;
        if (!canvas || !textDiv) return;

        const outputScale = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.max(1, Math.floor(viewport.width * outputScale));
        canvas.height = Math.max(1, Math.floor(viewport.height * outputScale));
        canvas.style.width = `${viewport.width}px`;
        canvas.style.height = `${viewport.height}px`;

        await renderQueue.run(async () => {
          if (cancelled) return;
          renderTask = page.render({
            canvas,
            viewport,
            transform:
              outputScale !== 1
                ? [outputScale, 0, 0, outputScale, 0, 0]
                : null,
            background: '#ffffff',
          });
          await renderTask.promise;
        });
        if (cancelled) return;

        // Text layer: selectable text and screen-reader access. PDF.js sizes
        // the layer from `--total-scale-factor`; keeping it equal to the CSS
        // viewport scale aligns it with the canvas.
        textDiv.replaceChildren();
        textDiv.style.setProperty('--total-scale-factor', String(viewport.scale));
        textDiv.style.setProperty('--scale-round-x', '1px');
        textDiv.style.setProperty('--scale-round-y', '1px');
        textDiv.style.width = `${viewport.width}px`;
        textDiv.style.height = `${viewport.height}px`;
        const textContent = await page.getTextContent();
        if (cancelled) return;
        textLayer = new pdfjsLib.TextLayer({
          textContentSource: textContent,
          container: textDiv,
          viewport,
        });
        await textLayer.render();
        if (!cancelled) setRendered(true);
      } catch (error) {
        if (
          cancelled ||
          error?.name === 'RenderingCancelledException' ||
          error?.name === 'AbortException'
        ) {
          return;
        }
        setFailed(true);
      }
    })();

    return () => {
      cancelled = true;
      try {
        renderTask?.cancel?.();
      } catch {
        // Rendering task already settled.
      }
      try {
        textLayer?.cancel?.();
      } catch {
        // Text layer already finished.
      }
      if (textLayerRef.current) textLayerRef.current.replaceChildren();
      if (canvasRef.current) {
        canvasRef.current.width = 0;
        canvasRef.current.height = 0;
      }
    };
  }, [near, doc, pageNumber, scale, renderQueue, onRawSize, attempt]);

  return (
    <div
      ref={wrapperRef}
      data-page-number={pageNumber}
      className="reader-page-slot"
      style={{ width: `${slotWidth}px`, height: `${slotHeight}px` }}
      aria-label={`Page ${pageNumber}`}
    >
      <canvas ref={canvasRef} className="reader-page-canvas" aria-hidden="true" />
      <div ref={textLayerRef} className="textLayer reader-text-layer" />
      {near && !rendered && !failed && (
        <div className="reader-page-placeholder" aria-hidden="true">
          <span>Page {pageNumber}</span>
        </div>
      )}
      {failed && (
        <div className="reader-page-placeholder reader-page-failed">
          <span>Could not render page {pageNumber}.</span>
          <button
            type="button"
            onClick={() => setAttempt((value) => value + 1)}
            className="reader-page-retry"
          >
            Retry
          </button>
        </div>
      )}
    </div>
  );
}
