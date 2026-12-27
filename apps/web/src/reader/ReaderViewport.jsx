import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import PdfPage from './PdfPage.jsx';
import { clampPage } from './progress.js';

// Windowed continuous-scroll PDF surface. Exposes `goToPage` to the toolbar
// and reports the current page for progress tracking.
const ReaderViewport = forwardRef(function ReaderViewport(
  {
    doc,
    numPages,
    baseSize,
    scale,
    initialPage,
    renderQueue,
    onCurrentPageChange,
    onViewportResize,
  },
  ref
) {
  const scrollRef = useRef(null);
  const pagesRef = useRef(null);
  const pageElsRef = useRef(new Map());
  const [scrollEl, setScrollEl] = useState(null);
  const [rawSizes, setRawSizes] = useState({});
  const currentPageRef = useRef(clampPage(initialPage, numPages));
  const onPageChangeRef = useRef(onCurrentPageChange);
  onPageChangeRef.current = onCurrentPageChange;
  const onViewportResizeRef = useRef(onViewportResize);
  onViewportResizeRef.current = onViewportResize;
  const rafRef = useRef(null);
  const restoredDocRef = useRef(null);
  const prevScaleRef = useRef(scale);

  const scrollCallbackRef = useCallback((el) => {
    scrollRef.current = el;
    setScrollEl(el);
  }, []);

  const registerPage = useCallback((pageNumber, el) => {
    if (el) pageElsRef.current.set(pageNumber, el);
    else pageElsRef.current.delete(pageNumber);
  }, []);

  const handleRawSize = useCallback((pageNumber, size) => {
    setRawSizes((prev) => {
      const existing = prev[pageNumber];
      if (
        existing &&
        Math.abs(existing.width - size.width) < 0.01 &&
        Math.abs(existing.height - size.height) < 0.01
      ) {
        return prev;
      }
      return { ...prev, [pageNumber]: size };
    });
  }, []);

  const scrollToPage = useCallback(
    (target, behavior = 'auto') => {
      const el = scrollEl;
      if (!el) return;
      const page = clampPage(target, numPages);
      const pageEl = pageElsRef.current.get(page);
      if (pageEl) {
        el.scrollTo({ top: Math.max(0, pageEl.offsetTop - 16), behavior });
      }
      currentPageRef.current = page;
      onPageChangeRef.current?.(page);
    },
    [scrollEl, numPages]
  );

  useImperativeHandle(
    ref,
    () => ({
      goToPage: (page, behavior = 'smooth') => scrollToPage(page, behavior),
    }),
    [scrollToPage]
  );

  // Report viewport size for fit-width / fit-page zoom calculations.
  useEffect(() => {
    const el = scrollEl;
    if (!el) return undefined;
    const report = () => {
      onViewportResizeRef.current?.({
        width: el.clientWidth,
        height: el.clientHeight,
      });
    };
    report();
    if (typeof ResizeObserver === 'undefined') {
      window.addEventListener('resize', report);
      return () => window.removeEventListener('resize', report);
    }
    const observer = new ResizeObserver(report);
    observer.observe(el);
    return () => observer.disconnect();
  }, [scrollEl]);

  // Restore the saved position once per loaded document.
  useEffect(() => {
    if (!scrollEl || !doc || restoredDocRef.current === doc) return undefined;
    const page = clampPage(initialPage, numPages);
    let raf = requestAnimationFrame(() => {
      if (restoredDocRef.current === doc) return;
      restoredDocRef.current = doc;
      scrollToPage(page, 'auto');
    });
    return () => cancelAnimationFrame(raf);
    // `initialPage` is intentionally read once for the document; later page
    // changes come from the user scrolling, not from prop updates.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc, scrollEl, numPages, scrollToPage]);

  // Keep the current page anchored when zoom changes resize every page.
  useLayoutEffect(() => {
    if (prevScaleRef.current === scale) return;
    prevScaleRef.current = scale;
    const page = currentPageRef.current;
    const raf = requestAnimationFrame(() => {
      const el = scrollEl;
      const pageEl = pageElsRef.current.get(page);
      if (el && pageEl) el.scrollTo({ top: Math.max(0, pageEl.offsetTop - 16) });
    });
    return () => cancelAnimationFrame(raf);
  }, [scale, scrollEl]);

  const handleScroll = useCallback(() => {
    if (rafRef.current) return;
    const el = scrollEl;
    if (!el) return;
    rafRef.current = requestAnimationFrame(() => {
      rafRef.current = null;
      const center = el.scrollTop + el.clientHeight * 0.45;
      let found = 1;
      const pagesContainer = pagesRef.current;
      if (pagesContainer) {
        for (let n = 1; n <= numPages; n += 1) {
          const pageEl = pageElsRef.current.get(n);
          if (!pageEl) continue;
          const top = pageEl.offsetTop;
          const bottom = top + pageEl.offsetHeight;
          if (center < bottom) {
            found = n;
            break;
          }
          found = n;
        }
      }
      if (found !== currentPageRef.current) {
        currentPageRef.current = found;
        onPageChangeRef.current?.(found);
      }
    });
  }, [scrollEl, numPages]);

  useEffect(
    () => () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    },
    []
  );

  const placeholderSize = baseSize || { width: 612, height: 792 };
  const pages = useMemo(
    () => Array.from({ length: numPages }, (_, index) => index + 1),
    [numPages]
  );

  return (
    <div
      ref={scrollCallbackRef}
      className="reader-scroll"
      onScroll={handleScroll}
      tabIndex={0}
      role="region"
      aria-label="Book pages"
    >
      <div className="reader-pages" ref={pagesRef}>
        {pages.map((pageNumber) => {
          const raw = rawSizes[pageNumber] || placeholderSize;
          return (
            <PdfPage
              key={pageNumber}
              doc={doc}
              pageNumber={pageNumber}
              scale={scale}
              scrollEl={scrollEl}
              slotWidth={raw.width * scale}
              slotHeight={raw.height * scale}
              onRawSize={handleRawSize}
              registerPage={registerPage}
              renderQueue={renderQueue}
            />
          );
        })}
      </div>
    </div>
  );
});

export default ReaderViewport;
