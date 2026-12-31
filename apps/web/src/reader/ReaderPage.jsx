import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  BookOpen,
  Loader2,
  Lock,
  LogIn,
  RefreshCw,
} from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import * as api from '../services/api.js';
import useReaderDocument from './useReaderDocument.js';
import ReaderToolbar from './ReaderToolbar.jsx';
import ReaderViewport from './ReaderViewport.jsx';
import ReaderSidebar from './ReaderSidebar.jsx';
import { createRenderQueue } from './renderQueue.js';
import {
  chooseInitialProgress,
  clampPage,
  computeProgressBps,
  markLocalProgressSynced,
  progressStorageId,
  readLocalProgress,
  writeLocalProgress,
} from './progress.js';
import './reader.css';

const MIN_SCALE = 0.25;
const MAX_SCALE = 5;

function clampScale(scale) {
  return Math.min(MAX_SCALE, Math.max(MIN_SCALE, scale));
}

function StatusScreen({ icon, title, message, actions, onBack }) {
  return (
    <div className="reader-status-screen">
      <div className="reader-status-top">
        <button type="button" className="reader-status-back" onClick={onBack}>
          <ArrowLeft className="h-4 w-4" />
          <span>Back</span>
        </button>
      </div>
      <div className="reader-status-card" role="status">
        <div className="reader-status-icon">{icon}</div>
        <h1>{title}</h1>
        {message && <p>{message}</p>}
        <div className="reader-status-actions">{actions}</div>
      </div>
    </div>
  );
}

function AccessNoticeOverlay({ notice, onSignIn, onBack }) {
  const isAuth = notice.kind === 'auth';
  return (
    <div className="reader-overlay" role="alertdialog" aria-modal="true" aria-labelledby="reader-notice-title">
      <div className="reader-overlay-card">
        <div className="reader-status-icon">
          {isAuth ? <LogIn className="h-6 w-6" /> : <Lock className="h-6 w-6" />}
        </div>
        <h2 id="reader-notice-title">
          {isAuth ? 'Your session has expired' : 'Reading access ended'}
        </h2>
        <p>
          {notice.message ||
            (isAuth
              ? 'Sign in again to continue reading from where you left off.'
              : 'Your access to this book is no longer active.')}
        </p>
        <div className="reader-status-actions">
          {isAuth ? (
            <button type="button" className="reader-btn reader-btn-primary" onClick={onSignIn}>
              <LogIn className="h-4 w-4" />
              <span>Sign in again</span>
            </button>
          ) : null}
          <button
            type="button"
            className={`reader-btn ${isAuth ? 'reader-btn-ghost' : 'reader-btn-primary'}`}
            onClick={onBack}
          >
            {!isAuth && <ArrowLeft className="h-4 w-4" />}
            <span>Back to book</span>
          </button>
        </div>
      </div>
    </div>
  );
}

export default function ReaderPage() {
  const {
    readerBookId: bookId,
    user,
    sessionChecked,
    closeReader,
    startReaderSignIn,
  } = useStore();

  const [session, setSession] = useState(null);
  const sessionRef = useRef(null);
  const [phase, setPhase] = useState('checking');
  const [phaseMessage, setPhaseMessage] = useState('');
  const [sessionReloadKey, setSessionReloadKey] = useState(0);
  const [docReloadKey, setDocReloadKey] = useState(0);
  const [accessNotice, setAccessNotice] = useState(null);

  const [currentPage, setCurrentPage] = useState(1);
  const [zoomMode, setZoomMode] = useState('width');
  const [customScale, setCustomScale] = useState(1);
  const [viewportSize, setViewportSize] = useState({ width: 0, height: 0 });
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [openPanel, setOpenPanel] = useState(null);
  const [bookmarks, setBookmarks] = useState([]);
  const [addingBookmark, setAddingBookmark] = useState(false);
  const [outline, setOutline] = useState([]);
  const [outlineLoading, setOutlineLoading] = useState(false);
  const [notice, setNotice] = useState('');

  const viewportRef = useRef(null);
  const renderQueue = useMemo(() => createRenderQueue(2), []);
  const progressRef = useRef({
    assetId: null,
    storageKey: null,
    page: 1,
    numPages: 0,
    dirty: false,
    flushing: false,
  });
  const debounceRef = useRef(null);

  const showTransientNotice = useCallback((message) => {
    setNotice(message);
  }, []);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = window.setTimeout(() => setNotice(''), 3200);
    return () => window.clearTimeout(timer);
  }, [notice]);

  // Reset reader-local state when navigating to another book URL.
  useEffect(() => {
    setSession(null);
    sessionRef.current = null;
    setAccessNotice(null);
    setOpenPanel(null);
    setBookmarks([]);
    setOutline([]);
    setOutlineLoading(false);
    setCurrentPage(1);
    setZoomMode('width');
    setCustomScale(1);
    setPhaseMessage('');
    setPhase('checking');
    progressRef.current = {
      assetId: null,
      storageKey: null,
      page: 1,
      numPages: 0,
      dirty: false,
      flushing: false,
    };
  }, [bookId]);

  // Open (or re-open after sign-in) a reading session once auth is confirmed.
  useEffect(() => {
    if (!bookId) return undefined;
    if (!sessionChecked) {
      setPhase('checking');
      return undefined;
    }
    if (!user) {
      setSession(null);
      sessionRef.current = null;
      setPhase('auth');
      return undefined;
    }

    let cancelled = false;
    setPhase('loading');
    setPhaseMessage('');
    (async () => {
      try {
        const payload = await api.openReaderSession(bookId);
        if (cancelled) return;
        sessionRef.current = payload;
        setSession(payload);
        setBookmarks(payload.bookmarks || []);
        const initial = chooseInitialProgress(
          payload.progress,
          readLocalProgress(progressStorageId(user.id, payload.asset.id))
        );
        setCurrentPage(Math.max(1, Number(initial.page) || 1));
        setPhase('ready');
      } catch (error) {
        if (cancelled) return;
        if (error?.code === 'UNAUTHENTICATED') {
          setPhase('auth');
        } else if (error?.code === 'READER_ACCESS_DENIED') {
          setPhase('denied');
          setPhaseMessage(error.message || 'You do not have access to this PDF.');
        } else if (error?.code === 'READER_DISABLED') {
          setPhase('disabled');
          setPhaseMessage(error.message || 'The reader is not available right now.');
        } else {
          setPhase('error');
          setPhaseMessage(error?.message || 'Could not open this book. Please try again.');
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [bookId, user, sessionChecked, sessionReloadKey]);

  const refreshTicket = useCallback(async () => {
    const current = sessionRef.current;
    if (!current) {
      const error = new Error('Sign in to continue reading.');
      error.code = 'UNAUTHENTICATED';
      throw error;
    }
    const fresh = await api.openReaderSession(bookId, current.asset.id);
    const updated = {
      ...current,
      ticket: fresh.ticket,
      expiresAt: fresh.expiresAt,
    };
    sessionRef.current = updated;
    setSession((prev) =>
      prev && prev.asset.id === updated.asset.id
        ? { ...prev, ticket: updated.ticket, expiresAt: updated.expiresAt }
        : prev
    );
    return { ticket: updated.ticket, expiresAt: updated.expiresAt };
  }, [bookId]);

  const handleAccessEnded = useCallback((error) => {
    setAccessNotice((prev) =>
      prev || {
        kind: 'ended',
        message:
          error?.message ||
          'Your access to this book is no longer active. It may have been revoked or expired.',
      }
    );
  }, []);

  const handleAuthRequired = useCallback((error) => {
    setAccessNotice((prev) =>
      prev || {
        kind: 'auth',
        message:
          error?.message || 'Your session has expired. Sign in again to continue reading.',
      }
    );
  }, []);

  const docState = useReaderDocument({
    session,
    sessionRef,
    refreshTicket,
    reloadKey: docReloadKey,
    onAccessEnded: handleAccessEnded,
    onAuthRequired: handleAuthRequired,
  });

  const doc = docState.doc;
  const numPages = docState.numPages;
  const baseSize = docState.baseSize;
  const docReady = phase === 'ready' && Boolean(session) && docState.status === 'ready';

  // Fit-width / fit-page compute scale from the current page-1 dimensions and
  // the available viewer area; custom zoom preserves the chosen scale.
  const scale = useMemo(() => {
    if (!baseSize) return 1;
    if (zoomMode === 'custom') return clampScale(customScale);
    const width =
      viewportSize.width || (typeof window !== 'undefined' ? window.innerWidth : 1024);
    const height =
      viewportSize.height ||
      (typeof window !== 'undefined' ? Math.max(320, window.innerHeight - 72) : 700);
    const compact = width < 640;
    const horizontalPad = compact ? 20 : 48;
    const verticalPad = compact ? 20 : 32;
    const availableWidth = Math.max(160, width - horizontalPad);
    if (zoomMode === 'page') {
      const availableHeight = Math.max(160, height - verticalPad);
      return clampScale(
        Math.min(availableWidth / baseSize.width, availableHeight / baseSize.height)
      );
    }
    return clampScale(availableWidth / baseSize.width);
  }, [baseSize, zoomMode, customScale, viewportSize]);

  const zoomBy = useCallback(
    (factor) => {
      setCustomScale(clampScale(scale * factor));
      setZoomMode('custom');
    },
    [scale]
  );

  const fitWidth = useCallback(() => setZoomMode('width'), []);
  const fitPage = useCallback(() => setZoomMode('page'), []);

  const handleCurrentPageChange = useCallback((page) => {
    setCurrentPage((prev) => (prev === page ? prev : page));
  }, []);

  const handleGoToPage = useCallback(
    (page, behavior = 'smooth') => {
      const total = numPages || 1;
      const target = clampPage(page, total);
      viewportRef.current?.goToPage(target, behavior);
      setCurrentPage((prev) => (prev === target ? prev : target));
      setOpenPanel(null);
    },
    [numPages]
  );

  // --- Progress persistence (local mirror + debounced server sync) ----------
  const syncProgress = useCallback(async () => {
    const state = progressRef.current;
    if (!state.assetId || !state.dirty || state.flushing || state.numPages < 1) return;
    const local = readLocalProgress(state.storageKey);
    if (!local) {
      state.dirty = false;
      return;
    }
    const bps = computeProgressBps(state.page, state.numPages);
    const snapshotUpdatedAt = local.updatedAt;
    state.dirty = false;
    state.flushing = true;
    let failed = false;
    try {
      await api.saveReadingProgress(state.assetId, { page: state.page }, bps);
      markLocalProgressSynced(state.storageKey, snapshotUpdatedAt);
    } catch (error) {
      if (error?.code === 'READER_ACCESS_DENIED') {
        handleAccessEnded(error);
      } else if (error?.code === 'UNAUTHENTICATED') {
        handleAuthRequired(error);
      } else {
        failed = true;
        if (progressRef.current.assetId === state.assetId) {
          state.dirty = true;
        }
      }
    } finally {
      state.flushing = false;
      if (state.dirty) {
        if (debounceRef.current) window.clearTimeout(debounceRef.current);
        debounceRef.current = window.setTimeout(
          () => {
            debounceRef.current = null;
            syncProgress();
          },
          failed ? 5000 : 900
        );
      }
    }
  }, [handleAccessEnded, handleAuthRequired]);

  useEffect(() => {
    const assetId = session?.asset?.id;
    if (!assetId || !doc || !numPages) return undefined;
    const page = clampPage(currentPage, numPages);
    const bps = computeProgressBps(page, numPages);
    const storageKey = progressStorageId(user?.id, assetId);
    writeLocalProgress(storageKey, {
      page,
      progressBps: bps,
      updatedAt: Date.now(),
      pendingSync: true,
    });
    progressRef.current = {
      ...progressRef.current,
      assetId,
      storageKey,
      page,
      numPages,
      dirty: true,
    };
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    debounceRef.current = window.setTimeout(() => {
      debounceRef.current = null;
      syncProgress();
    }, 900);
    return () => {
      if (debounceRef.current) {
        window.clearTimeout(debounceRef.current);
        debounceRef.current = null;
      }
    };
  }, [session?.asset?.id, user?.id, doc, numPages, currentPage, syncProgress]);

  useEffect(() => {
    const flush = () => {
      if (progressRef.current.dirty) syncProgress();
    };
    const onVisibility = () => {
      if (document.visibilityState === 'hidden') flush();
    };
    window.addEventListener('pagehide', flush);
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      window.removeEventListener('pagehide', flush);
      document.removeEventListener('visibilitychange', onVisibility);
      if (debounceRef.current) {
        window.clearTimeout(debounceRef.current);
        debounceRef.current = null;
      }
      flush();
    };
  }, [syncProgress]);

  const handleExit = useCallback(() => {
    progressRef.current.dirty && syncProgress();
    closeReader();
  }, [closeReader, syncProgress]);

  // --- Outline (table of contents) ------------------------------------------
  useEffect(() => {
    if (!doc) {
      setOutline([]);
      return undefined;
    }
    let cancelled = false;
    setOutlineLoading(true);
    (async () => {
      try {
        const raw = await doc.getOutline();
        if (cancelled) return;
        if (!raw || raw.length === 0) {
          setOutline([]);
          return;
        }
        const resolveItems = async (items, depth = 0) => {
          const resolved = [];
          for (const item of items) {
            let page = null;
            try {
              let destination = item.dest;
              if (typeof destination === 'string') {
                destination = await doc.getDestination(destination);
              }
              if (Array.isArray(destination) && destination.length > 0) {
                const ref = destination[0];
                if (typeof ref === 'number') {
                  page = ref + 1;
                } else if (ref && typeof ref === 'object' && doc.getPageIndex) {
                  page = (await doc.getPageIndex(ref)) + 1;
                }
              }
            } catch {
              page = null;
            }
            const children =
              depth < 5 && item.items?.length
                ? await resolveItems(item.items, depth + 1)
                : [];
            resolved.push({
              title: item.title || 'Untitled section',
              page: page && page >= 1 ? page : null,
              items: children,
            });
          }
          return resolved;
        };
        const tree = await resolveItems(raw);
        if (!cancelled) setOutline(tree);
      } catch {
        if (!cancelled) setOutline([]);
      } finally {
        if (!cancelled) setOutlineLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [doc]);

  // --- Bookmarks -------------------------------------------------------------
  const handleAddBookmark = useCallback(async () => {
    if (!session) return;
    setAddingBookmark(true);
    try {
      const created = await api.createReaderBookmark(
        session.asset.id,
        { page: currentPage },
        `Page ${currentPage}`
      );
      setBookmarks((prev) => [created, ...prev]);
      showTransientNotice('Bookmark added');
    } catch (error) {
      if (error?.code === 'READER_ACCESS_DENIED') handleAccessEnded(error);
      else if (error?.code === 'UNAUTHENTICATED') handleAuthRequired(error);
      else showTransientNotice(error?.message || 'Could not add that bookmark.');
    } finally {
      setAddingBookmark(false);
    }
  }, [
    session,
    currentPage,
    handleAccessEnded,
    handleAuthRequired,
    showTransientNotice,
  ]);

  const handleDeleteBookmark = useCallback(
    async (bookmarkId) => {
      try {
        await api.deleteReaderBookmark(bookmarkId);
        setBookmarks((prev) => prev.filter((bookmark) => bookmark.id !== bookmarkId));
      } catch (error) {
        if (error?.code === 'READER_ACCESS_DENIED') handleAccessEnded(error);
        else if (error?.code === 'UNAUTHENTICATED') handleAuthRequired(error);
        else showTransientNotice(error?.message || 'Could not delete that bookmark.');
      }
    },
    [handleAccessEnded, handleAuthRequired, showTransientNotice]
  );

  // --- Fullscreen ------------------------------------------------------------
  useEffect(() => {
    const onChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onChange);
    return () => document.removeEventListener('fullscreenchange', onChange);
  }, []);

  const toggleFullscreen = useCallback(async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (document.documentElement.requestFullscreen) {
        await document.documentElement.requestFullscreen();
      } else {
        throw new Error('Full screen is not supported in this browser.');
      }
    } catch {
      showTransientNotice('Full screen is not available in this browser.');
    }
  }, [showTransientNotice]);

  // --- Keyboard shortcuts ----------------------------------------------------
  useEffect(() => {
    if (phase !== 'ready' || !doc || accessNotice) return undefined;
    const onKeyDown = (event) => {
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
      const target = event.target;
      const tag = target?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || target?.isContentEditable) {
        return;
      }
      switch (event.key) {
        case 'ArrowLeft':
        case 'PageUp':
          event.preventDefault();
          handleGoToPage(Math.max(1, currentPage - 1));
          break;
        case 'ArrowRight':
        case 'PageDown':
          event.preventDefault();
          handleGoToPage(Math.min(numPages, currentPage + 1));
          break;
        case 'Home':
          event.preventDefault();
          handleGoToPage(1);
          break;
        case 'End':
          event.preventDefault();
          handleGoToPage(numPages);
          break;
        case '+':
        case '=':
          event.preventDefault();
          zoomBy(1.15);
          break;
        case '-':
        case '_':
          event.preventDefault();
          zoomBy(1 / 1.15);
          break;
        case '0':
          event.preventDefault();
          fitWidth();
          break;
        case 'f':
        case 'F':
          event.preventDefault();
          toggleFullscreen();
          break;
        case 'Escape':
          if (openPanel) {
            event.preventDefault();
            setOpenPanel(null);
          }
          break;
        default:
          break;
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    phase,
    doc,
    accessNotice,
    currentPage,
    numPages,
    openPanel,
    handleGoToPage,
    zoomBy,
    fitWidth,
    toggleFullscreen,
  ]);

  const togglePanel = useCallback((panelName) => {
    setOpenPanel((prev) => (prev === panelName ? null : panelName));
  }, []);

  // --- Render -----------------------------------------------------------------
  if (phase === 'checking' || phase === 'auth' || phase === 'loading') {
    const isAuthGate = phase === 'auth';
    return (
      <StatusScreen
        icon={isAuthGate ? <Lock className="h-6 w-6" /> : <Loader2 className="h-6 w-6 animate-spin" />}
        title={
          isAuthGate
            ? 'Sign in to open this book'
            : phase === 'checking'
              ? 'Checking your session…'
              : 'Opening your book…'
        }
        message={
          isAuthGate
            ? 'Your Ketaby reader lives in your account. Sign in to continue reading where you left off.'
            : 'Securing your reading session.'
        }
        onBack={handleExit}
        actions={
          isAuthGate ? (
            <button
              type="button"
              className="reader-btn reader-btn-primary"
              onClick={() => startReaderSignIn(bookId)}
            >
              <LogIn className="h-4 w-4" />
              <span>Sign in</span>
            </button>
          ) : null
        }
      />
    );
  }

  if (phase === 'denied' || phase === 'disabled') {
    return (
      <StatusScreen
        icon={<Lock className="h-6 w-6" />}
        title={phase === 'disabled' ? 'Reader unavailable' : 'This PDF is locked'}
        message={
          phaseMessage ||
          (phase === 'denied'
            ? 'Purchase this book with your account to unlock the in-browser reader.'
            : 'The reader is currently turned off. Please try again later.')
        }
        onBack={handleExit}
        actions={
          <button type="button" className="reader-btn reader-btn-primary" onClick={handleExit}>
            <ArrowLeft className="h-4 w-4" />
            <span>Back to book</span>
          </button>
        }
      />
    );
  }

  if (phase === 'error') {
    return (
      <StatusScreen
        icon={<BookOpen className="h-6 w-6" />}
        title="We couldn’t open this book"
        message={phaseMessage || 'Check your connection and try again.'}
        onBack={handleExit}
        actions={
          <>
            <button
              type="button"
              className="reader-btn reader-btn-primary"
              onClick={() => {
                setPhase('loading');
                setPhaseMessage('');
                setSessionReloadKey((value) => value + 1);
              }}
            >
              <RefreshCw className="h-4 w-4" />
              <span>Try again</span>
            </button>
            <button type="button" className="reader-btn reader-btn-ghost" onClick={handleExit}>
              Back to book
            </button>
          </>
        }
      />
    );
  }

  if (!session) {
    return (
      <StatusScreen
        icon={<Loader2 className="h-6 w-6 animate-spin" />}
        title="Opening your book…"
        message="Preparing your reading session."
        onBack={handleExit}
        actions={null}
      />
    );
  }

  if (docState.status === 'loading' || docState.status === 'idle') {
    return (
      <div className="reader-root">
        <div className="reader-loading-shell">
          <div className="reader-loading-top">
            <button type="button" className="reader-status-back" onClick={handleExit}>
              <ArrowLeft className="h-4 w-4" />
              <span>Back</span>
            </button>
            <span className="reader-loading-title">{session.book.title}</span>
          </div>
          <div className="reader-loading-body">
            <Loader2 className="h-7 w-7 animate-spin text-[#D8BD8A]" />
            <p>Preparing your book…</p>
            <span>Fetching the first pages securely.</span>
          </div>
        </div>
        {notice && <div className="reader-toast">{notice}</div>}
      </div>
    );
  }

  if (docState.status === 'error' || !doc) {
    return (
      <div className="reader-root">
        <StatusScreen
          icon={<BookOpen className="h-6 w-6" />}
          title="We couldn’t load these pages"
          message={
            docState.error?.message ||
            'The book could not be fetched. Check your connection and try again.'
          }
          onBack={handleExit}
          actions={
            <button
              type="button"
              className="reader-btn reader-btn-primary"
              onClick={() => {
                setAccessNotice(null);
                setDocReloadKey((value) => value + 1);
              }}
            >
              <RefreshCw className="h-4 w-4" />
              <span>Reload book</span>
            </button>
          }
        />
        {accessNotice && (
          <AccessNoticeOverlay
            notice={accessNotice}
            onSignIn={() => startReaderSignIn(bookId)}
            onBack={handleExit}
          />
        )}
        {notice && <div className="reader-toast">{notice}</div>}
      </div>
    );
  }

  return (
    <div className="reader-root">
      <ReaderToolbar
        title={session.book.title}
        currentPage={currentPage}
        numPages={numPages}
        scale={scale}
        zoomMode={zoomMode}
        isFullscreen={isFullscreen}
        openPanel={openPanel}
        bookmarkCount={bookmarks.length}
        onBack={handleExit}
        onPrev={() => handleGoToPage(Math.max(1, currentPage - 1))}
        onNext={() => handleGoToPage(Math.min(numPages, currentPage + 1))}
        onPageSubmit={(page) => handleGoToPage(page)}
        onZoomIn={() => zoomBy(1.15)}
        onZoomOut={() => zoomBy(1 / 1.15)}
        onFitWidth={fitWidth}
        onFitPage={fitPage}
        onToggleFullscreen={toggleFullscreen}
        onTogglePanel={togglePanel}
      />
      <div className="reader-stage">
        <ReaderViewport
          ref={viewportRef}
          doc={doc}
          numPages={numPages}
          baseSize={baseSize}
          scale={scale}
          initialPage={currentPage}
          renderQueue={renderQueue}
          onCurrentPageChange={handleCurrentPageChange}
          onViewportResize={setViewportSize}
        />
        <ReaderSidebar
          panel={openPanel}
          doc={doc}
          numPages={numPages}
          currentPage={currentPage}
          outline={outline}
          outlineLoading={outlineLoading}
          bookmarks={bookmarks}
          addingBookmark={addingBookmark}
          onClose={() => setOpenPanel(null)}
          onGoToPage={handleGoToPage}
          onAddBookmark={handleAddBookmark}
          onDeleteBookmark={handleDeleteBookmark}
        />
        <div className="reader-progress" aria-hidden="true">
          <div
            className="reader-progress-bar"
            style={{
              width: `${Math.max(1, Math.round((currentPage / Math.max(1, numPages)) * 100))}%`,
            }}
          />
        </div>
      </div>
      {accessNotice && (
        <AccessNoticeOverlay
          notice={accessNotice}
          onSignIn={() => startReaderSignIn(bookId)}
          onBack={handleExit}
        />
      )}
      {notice && (
        <div className="reader-toast" role="status">
          {notice}
        </div>
      )}
    </div>
  );
}
