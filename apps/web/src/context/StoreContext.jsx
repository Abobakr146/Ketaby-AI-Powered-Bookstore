import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { DEFAULT_JOURNAL } from '../data/content.js';
import {
  bagTotals,
  isUuid,
  normalizeBook,
  normalizeReadingEntry,
  normalizeReview,
} from '../lib/books.js';
import * as api from '../services/api.js';
import { recommendBooks } from '../services/recommend.js';

const StoreContext = createContext(null);

const CART_SYNC_PENDING_KEY = 'ketaby-cart-sync-pending-v1';
const CART_SYNC_ERROR = 'Bag saved on this device — could not sync to your account.';
const READER_RETURN_KEY = 'ketaby-reader-return-v1';
const READER_PATH_RE = /^\/read\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\/?$/i;

function readerIdFromPath() {
  if (typeof window === 'undefined') return null;
  const match = window.location.pathname.match(READER_PATH_RE);
  return match ? match[1] : null;
}

function readReaderReturn() {
  try {
    const value = window.sessionStorage.getItem(READER_RETURN_KEY);
    return value && isUuid(value) ? value : null;
  } catch {
    return null;
  }
}

function clearReaderReturn() {
  try {
    window.sessionStorage.removeItem(READER_RETURN_KEY);
  } catch {
    // sessionStorage may be unavailable; nothing to clear.
  }
}

const INITIAL_MESSAGES = [
  {
    id: 'm1',
    role: 'assistant',
    text:
      "I'm Book Finder. I pick open-access engineering and manufacturing books. Tell me a field, method, or problem — thermal modelling, additive manufacturing, AI in production, circular economy — and I'll find the closest books.",
    books: [],
  },
];

function readStored(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function writeStored(key, value) {
  try {
    if (value === null || value === undefined) {
      window.localStorage.removeItem(key);
    } else {
      window.localStorage.setItem(key, JSON.stringify(value));
    }
  } catch {
    //Storage may be unavailable (private mode); state still works in-memory.
  }
}

function toQtyMap(items) {
  const map = {};
  for (const item of items) {
    if (item.qty > 0) map[item.id] = item.qty;
  }
  return map;
}

export function StoreProvider({ children }) {
  // Page routing state: 'home' | 'discover' | 'book' | 'signin' | 'shelf' | 'library' | 'bag' | 'checkout' | 'concierge'
  // The reader is an overlay route (`/read/<bookUuid>`) rendered without the
  // storefront header/footer; `page` stays intact underneath so closing the
  // reader returns to the page the reader opened from.
  const [page, setPage] = useState('home');
  const [activeBookId, setActiveBookId] = useState(null);
  const [readerBookId, setReaderBookId] = useState(() => readerIdFromPath());

  // Catalogue: loaded from the GraphQL API (apps/api). No bundled fake books
  // — if the API is unreachable the shelves stay empty and the UI says so.
  // booksSource: 'loading' | 'api' | 'offline'
  const [books, setBooks] = useState([]);
  const [booksSource, setBooksSource] = useState('loading');
  const [booksLoading, setBooksLoading] = useState(true);

  // Auth (Django session cookie is the source of truth; localStorage is a
  // display mirror restored/validated via /api/auth/me/ on load).
  const [user, setUser] = useState(() => readStored('ketaby-user-v1', null));

  // Reading list + own reviews (real backend data when signed in).
  const [readingByBookId, setReadingByBookId] = useState({});
  const [myReviews, setMyReviews] = useState([]);

  // Journal article (real API data when reachable; bundled fallback otherwise).
  const [journal, setJournal] = useState(DEFAULT_JOURNAL);

  // Bag & wishlist (guest cart persisted locally; checkout posts the items
  // to the backend when they are real API books).
  const [wishlist, setWishlist] = useState(() => readStored('ketaby-wishlist-v1', []));
  const [bag, setBag] = useState(() => readStored('ketaby-bag-v1', []));
  const [promoApplied, setPromoApplied] = useState(false);
  const [discoverShelfId, setDiscoverShelfId] = useState('');
  const [pendingSearch, setPendingSearch] = useState('');

  // Concierge chat (shared by the home preview and the concierge page).
  const [messages, setMessages] = useState(INITIAL_MESSAGES);
  const [chatInput, setChatInput] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const chatInputRef = useRef(null);

  // UI chrome
  const [toastMsg, setToastMsg] = useState('');
  const [journalOpen, setJournalOpen] = useState(false);
  const toastTimer = useRef(null);

  // One-shot Google OAuth return params, captured before anything strips them.
  const [authReturn] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    const error = params.get('auth_error');
    if (error) return { error };
    return params.get('auth') === 'google' ? { google: true } : null;
  });
  const authReturnHandled = useRef(false);
  // False until /api/auth/me/ confirms the session cookie, so a stale user
  // mirror in localStorage cannot trigger syncs or merges too early.
  const [sessionChecked, setSessionChecked] = useState(false);

  // Server cart sync state: `serverBagRef` is the last cart state known to be
  // persisted, `pendingCartSync` survives reloads so unsynced local edits are
  // pushed rather than overwritten on session restore.
  const bagRef = useRef(bag);
  const serverBagRef = useRef(null);
  const pendingCartSync = useRef(readStored(CART_SYNC_PENDING_KEY, false) === true);
  const syncQueue = useRef(Promise.resolve());

  const showToast = useCallback((msg) => {
    setToastMsg(msg);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToastMsg(''), 2600);
  }, []);

  const markCartSyncPending = useCallback(
    (notify = true) => {
      pendingCartSync.current = true;
      writeStored(CART_SYNC_PENDING_KEY, true);
      if (notify) showToast(CART_SYNC_ERROR);
    },
    [showToast]
  );

  const isSignedIn = Boolean(sessionChecked && user);

  // --- Catalogue loading ---------------------------------------------------
  const refreshBooks = useCallback(async () => {
    const apiBooks = await api.fetchBooks(100);
    setBooks(apiBooks.map(normalizeBook));
    setBooksSource('api');
    setBooksLoading(false);
    return apiBooks;
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        if (!cancelled) await refreshBooks();
      } catch {
        // API unreachable: leave the catalogue empty; the UI shows an error
        // notice instead of placeholder books.
        if (!cancelled) setBooksSource('offline');
      } finally {
        if (!cancelled) setBooksLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshBooks]);

  // --- Auth session restore -------------------------------------------------
  useEffect(() => {
    let cancelled = false;
    api
      .fetchMe()
      .then((me) => {
        if (cancelled) return;
        setUser(me);
        writeStored('ketaby-user-v1', me);
        setSessionChecked(true);
      })
      .catch(() => {
        if (!cancelled) setSessionChecked(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // --- Journal + reading list loading ---------------------------------------
  useEffect(() => {
    let cancelled = false;
    api
      .fetchJournalArticles()
      .then((articles) => {
        if (!cancelled && articles.length > 0) {
          const a = articles[0];
          setJournal({
            issueLabel: a.issueLabel || DEFAULT_JOURNAL.issueLabel,
            headline: a.headline || DEFAULT_JOURNAL.headline,
            dek: a.dek || DEFAULT_JOURNAL.dek,
            body: a.body || DEFAULT_JOURNAL.body,
            quote: a.quote || DEFAULT_JOURNAL.quote,
            quoteAttribution: a.quoteAttribution || DEFAULT_JOURNAL.quoteAttribution,
          });
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const refreshReadingList = useCallback(async () => {
    const entries = await api.fetchReadingList();
    const map = {};
    for (const entry of entries) {
      const normalized = normalizeReadingEntry(entry);
      map[normalized.bookId] = normalized;
    }
    setReadingByBookId(map);
    return map;
  }, []);

  const refreshReviews = useCallback(async () => {
    const reviews = await api.fetchMyReviews();
    setMyReviews(reviews.map((r) => normalizeReview(r, user?.id)));
  }, [user?.id]);

  useEffect(() => {
    if (!user) {
      setReadingByBookId({});
      setMyReviews([]);
      return undefined;
    }
    let cancelled = false;
    (async () => {
      try {
        await refreshReadingList();
      } catch {
        if (!cancelled) setReadingByBookId({});
      }
      try {
        if (!cancelled) await refreshReviews();
      } catch {
        if (!cancelled) setMyReviews([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user?.id, refreshReadingList, refreshReviews]); // eslint-disable-line react-hooks/exhaustive-deps

  const setBookStatus = useCallback(
    async (bookId, status, rating = null, finishedDate = null) => {
      const previous = readingByBookId[bookId];
      setReadingByBookId((prev) => ({
        ...prev,
        [bookId]: { ...(prev[bookId] || {}), bookId, status, rating },
      }));
      try {
        const entry = await api.setReadingStatus(bookId, status, rating, finishedDate);
        const normalized = normalizeReadingEntry(entry);
        setReadingByBookId((prev) => ({ ...prev, [bookId]: normalized }));
        return true;
      } catch {
        setReadingByBookId((prev) => {
          const next = { ...prev };
          if (previous) next[bookId] = previous;
          else delete next[bookId];
          return next;
        });
        showToast('Could not save to your shelf — please try again.');
        return false;
      }
    },
    [readingByBookId, showToast]
  );

  const clearBookStatus = useCallback(
    async (bookId) => {
      const previous = readingByBookId[bookId];
      setReadingByBookId((prev) => {
        const next = { ...prev };
        delete next[bookId];
        return next;
      });
      try {
        await api.removeReadingStatus(bookId);
        return true;
      } catch {
        if (previous) {
          setReadingByBookId((prev) => ({ ...prev, [bookId]: previous }));
        }
        showToast('Could not update your shelf — please try again.');
        return false;
      }
    },
    [readingByBookId, showToast]
  );

  const refreshUser = useCallback(async () => {
    const me = await api.fetchMe();
    setUser(me);
    return me;
  }, []);

  useEffect(() => writeStored('ketaby-user-v1', user), [user]);
  useEffect(() => writeStored('ketaby-wishlist-v1', wishlist), [wishlist]);
  useEffect(() => writeStored('ketaby-bag-v1', bag), [bag]);
  useEffect(() => {
    bagRef.current = bag;
  }, [bag]);

  const booksById = useMemo(() => {
    const map = {};
    for (const book of books) map[book.id] = book;
    return map;
  }, [books]);

  // Drop stale bag/wishlist entries that don't exist in the loaded catalogue
  // (e.g. placeholder book ids left in localStorage before they were removed).
  useEffect(() => {
    if (books.length === 0) return;
    setWishlist((prev) => {
      const next = prev.filter((id) => booksById[id]);
      return next.length === prev.length ? prev : next;
    });
    setBag((prev) => {
      let changed = false;
      const next = [];
      for (const item of prev) {
        const book = booksById[item.id];
        if (!book) {
          changed = true;
          continue;
        }
        // Ebooks are one personal licence per book.
        if (book.isEbook && item.qty !== 1) {
          next.push({ ...item, qty: 1 });
          changed = true;
          continue;
        }
        next.push(item);
      }
      return changed ? next : prev;
    });
  }, [books, booksById]);

  const activeBook = booksById[activeBookId] || books[0];
  const totals = useMemo(
    () => bagTotals(booksById, bag, promoApplied),
    [booksById, bag, promoApplied]
  );

  // --- Navigation ------------------------------------------------------------
  const openReader = useCallback((bookId) => {
    if (!isUuid(bookId)) return;
    const target = `/read/${bookId}`;
    if (window.location.pathname !== target) {
      window.history.pushState({ ketabyReader: true }, '', target);
    }
    setReaderBookId(bookId);
  }, []);

  const closeReader = useCallback(() => {
    const id = readerBookId;
    if (window.location.pathname.startsWith('/read/')) {
      // Storefront pages are state-based and have no deep-link URLs; replace
      // the reader path so a refresh lands on the storefront again.
      window.history.replaceState({}, '', '/');
    }
    setReaderBookId(null);
    clearReaderReturn();
    if (id) {
      const exists = books.some((book) => book.id === id);
      if (exists) {
        setActiveBookId(id);
        setPage((prev) => (prev === 'signin' ? 'shelf' : 'book'));
      } else if (page === 'home' && user) {
        setPage('shelf');
      }
    }
    refreshBooks().catch(() => {});
  }, [readerBookId, books, page, user, refreshBooks]);

  // Leaving the reader to sign in: remember where to return, move to the
  // existing sign-in page, and drop the /read URL until auth succeeds.
  const startReaderSignIn = useCallback((bookId) => {
    if (isUuid(bookId)) {
      try {
        window.sessionStorage.setItem(READER_RETURN_KEY, bookId);
      } catch {
        // Sign-in still works; it just returns to the shelf.
      }
    }
    if (window.location.pathname.startsWith('/read/')) {
      window.history.replaceState({}, '', '/');
    }
    setReaderBookId(null);
    setPage('signin');
    window.scrollTo({ top: 0 });
  }, []);

  const consumeReaderReturn = useCallback(() => {
    const id = readReaderReturn();
    clearReaderReturn();
    return id;
  }, []);

  useEffect(() => {
    const onPopState = () => setReaderBookId(readerIdFromPath());
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const navigateTo = useCallback((nextPage, bookId = null) => {
    clearReaderReturn();
    setReaderBookId(null);
    if (bookId) setActiveBookId(bookId);
    setPage(nextPage);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  const scrollToHomeSection = useCallback(
    (sectionId) => {
      if (page !== 'home') {
        setPage('home');
        setTimeout(() => {
          document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' });
        }, 100);
      } else {
        document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' });
      }
    },
    [page]
  );

  // --- Server cart sync ------------------------------------------------------
  // Guests keep the bag in localStorage. Signed-in customers also persist it on
  // the server (apps/api/apps/graphql/cart.py) so it survives across sessions.
  // A fresh sign-in (email or Google) folds the guest bag in via mergeGuestBag.
  // Diffing the local bag against the last known server cart means a later
  // successful sync also repairs lines from earlier failed attempts.
  const syncBagToServer = useCallback(
    (desiredBag) => {
      if (!isSignedIn) return Promise.resolve();
      syncQueue.current = syncQueue.current
        .catch(() => {})
        .then(async () => {
          try {
            if (serverBagRef.current === null) {
              const serverCart = await api.fetchCart();
              if (!serverCart) throw new Error('No server cart');
              serverBagRef.current = toQtyMap(api.cartToBag(serverCart));
            }
            const known = serverBagRef.current;
            const desired = toQtyMap(desiredBag.filter((i) => isUuid(i.id)));
            let failed = false;
            for (const id of new Set([...Object.keys(known), ...Object.keys(desired)])) {
              const target = desired[id] || 0;
              if ((known[id] || 0) === target) continue;
              try {
                if (target > 0) await api.cartSetQuantity(id, target);
                else await api.cartRemove(id);
                if (target > 0) known[id] = target;
                else delete known[id];
              } catch {
                failed = true; // leave `known` unchanged so the next sync retries
              }
            }
            if (failed) {
              markCartSyncPending();
            } else {
              pendingCartSync.current = false;
              writeStored(CART_SYNC_PENDING_KEY, null);
            }
          } catch {
            markCartSyncPending();
          }
        });
      return syncQueue.current;
    },
    [isSignedIn, markCartSyncPending]
  );

  // Apply a bag change synchronously to `bagRef` as well as state, so rapid
  // edits in the same tick don't clobber each other and the server sync always
  // receives the latest working bag.
  const commitLocalBag = useCallback(
    (transform) => {
      const nextBag =
        typeof transform === 'function' ? transform(bagRef.current) : transform;
      bagRef.current = nextBag;
      setBag(nextBag);
      syncBagToServer(nextBag);
    },
    [syncBagToServer]
  );

  // Session restore (not a fresh Google sign-in): adopt the user's server cart
  // as the working bag. If this device still has unsynced local bag edits, push
  // them instead — adopting the server cart would silently discard them.
  useEffect(() => {
    if (!sessionChecked || !user || (authReturn && !authReturn.error)) return;
    let cancelled = false;
    (async () => {
      try {
        const cart = await api.fetchCart();
        if (cancelled || !cart) return;
        const serverBag = api.cartToBag(cart);
        serverBagRef.current = toQtyMap(serverBag);
        if (pendingCartSync.current) {
          await syncBagToServer(bagRef.current);
        } else {
          bagRef.current = serverBag;
          setBag(serverBag);
        }
      } catch {
        if (!cancelled) markCartSyncPending();
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [sessionChecked, user?.id, authReturn, syncBagToServer, markCartSyncPending]); // eslint-disable-line react-hooks/exhaustive-deps

  // --- Bag & wishlist ---------------------------------------------------------
  const toggleWishlist = useCallback(
    (id, e) => {
      if (e) e.stopPropagation();
      const exists = wishlist.includes(id);
      setWishlist((prev) => (exists ? prev.filter((x) => x !== id) : [...prev, id]));
      showToast(exists ? 'Removed from your shelf' : 'Saved to your shelf');
      // Sync to the backend reading list when signed in (API books only).
      // Never downgrade an existing read/reading entry via the heart.
      if (user && isUuid(id)) {
        const entry = readingByBookId[id];
        if (!exists && !entry) {
          api
            .setReadingStatus(id, 'want_to_read')
            .then(() => refreshReadingList())
            .catch(() => showToast('Saved on this device — shelf sync failed.'));
        } else if (exists && entry && entry.status === 'want_to_read') {
          api
            .removeReadingStatus(id)
            .then(() => refreshReadingList())
            .catch(() => showToast('Removed on this device — shelf sync failed.'));
        }
      }
    },
    [wishlist, showToast, user, readingByBookId, refreshReadingList]
  );

  const addToBag = useCallback(
    (id, qty = 1) => {
      const book = booksById[id];
      // Ebooks are digital licences: one per book, never stock-limited.
      if (book?.isEbook) {
        if (bagRef.current.some((i) => i.id === id)) {
          showToast('This ebook is already in your bag');
          return;
        }
        commitLocalBag((prev) => [...prev, { id, qty: 1 }]);
        showToast('Ebook added to your bag');
        return;
      }
      const maxStock = book && typeof book.stock === 'number' ? book.stock : null;
      const existing = bagRef.current.find((i) => i.id === id);
      const currentQty = existing ? existing.qty : 0;

      // Out of stock, or already holding every available unit.
      if (maxStock !== null && currentQty >= maxStock) {
        showToast(
          maxStock <= 0 ? 'This book is out of stock' : `Only ${maxStock} available`
        );
        return;
      }
      let targetQty = currentQty + qty;
      const capped = maxStock !== null && targetQty > maxStock;
      if (capped) targetQty = maxStock;

      commitLocalBag((prev) =>
        prev.some((i) => i.id === id)
          ? prev.map((i) => (i.id === id ? { ...i, qty: targetQty } : i))
          : [...prev, { id, qty: targetQty }]
      );
      showToast(capped ? `Only ${maxStock} available — added all we can` : 'Added to your bag');
    },
    [showToast, booksById, commitLocalBag]
  );

  const updateBagQty = useCallback(
    (id, delta) => {
      const book = booksById[id];
      if (book?.isEbook) return;
      const maxStock = book && typeof book.stock === 'number' ? book.stock : null;
      if (!bagRef.current.some((i) => i.id === id)) return;
      commitLocalBag((prev) =>
        prev
          .map((i) => {
            if (i.id !== id) return i;
            let nextQty = i.qty + delta;
            if (maxStock !== null) nextQty = Math.min(nextQty, maxStock);
            return { ...i, qty: nextQty };
          })
          .filter((i) => i.qty > 0)
      );
    },
    [booksById, commitLocalBag]
  );

  const removeFromBag = useCallback(
    (id) => commitLocalBag((prev) => prev.filter((i) => i.id !== id)),
    [commitLocalBag]
  );

  const clearBag = useCallback(() => commitLocalBag([]), [commitLocalBag]);

  // --- Auth ---------------------------------------------------------------------
  // Guest wishlist (localStorage) -> backend reading list, best-effort:
  // only API-book ids with no existing entry are added as want_to_read.
  const mergeGuestWishlist = useCallback(async () => {
    const guestIds = readStored('ketaby-wishlist-v1', []).filter(isUuid);
    if (guestIds.length === 0) return true;
    try {
      const entries = await api.fetchReadingList();
      const known = new Set(entries.map((e) => e.book.id));
      let failed = 0;
      for (const id of guestIds) {
        if (known.has(id)) continue;
        try {
          await api.setReadingStatus(id, 'want_to_read');
        } catch {
          failed += 1; // guest heart stays in localStorage, not lost
        }
      }
      await refreshReadingList();
      return failed === 0;
    } catch {
      // Guest hearts stay in localStorage; mergeGuestData reports the failure.
      return false;
    }
  }, [refreshReadingList]);

  // Fold the guest localStorage bag into the server cart, then adopt the merged
  // server cart as the working bag. On failure, keep the local bag and mark it
  // unsynced so the next sync attempt repairs the server cart.
  const mergeGuestBag = useCallback(async () => {
    const guestItems = readStored('ketaby-bag-v1', [])
      .filter((i) => isUuid(i.id) && i.qty > 0)
      .map((i) => ({ bookId: i.id, quantity: i.qty }));
    try {
      const cart =
        guestItems.length > 0
          ? await api.cartMerge(guestItems)
          : await api.fetchCart();
      if (!cart) throw new Error('No server cart');
      const mergedBag = api.cartToBag(cart);
      bagRef.current = mergedBag;
      setBag(mergedBag);
      serverBagRef.current = toQtyMap(mergedBag);
      pendingCartSync.current = false;
      writeStored(CART_SYNC_PENDING_KEY, null);
      return true;
    } catch {
      markCartSyncPending(false);
      return false;
    }
  }, [markCartSyncPending]);

  const mergeGuestData = useCallback(async () => {
    const [wishlistOk, bagOk] = await Promise.all([mergeGuestWishlist(), mergeGuestBag()]);
    if (!wishlistOk || !bagOk) {
      // One tick later than the caller's welcome/sign-in toast so the warning
      // about unsynced guest data is never hidden.
      setTimeout(
        () =>
          showToast(
            'Signed in — some guest items stayed on this device and could not sync yet.'
          ),
        0
      );
    }
    return [wishlistOk, bagOk];
  }, [mergeGuestWishlist, mergeGuestBag, showToast]);

  // Google sign-in drops the browser back here after the OAuth round trip.
  // Wait for /api/auth/me/ so the new session is confirmed, then fold the guest
  // bag/wishlist into the account before navigating (the session-restore
  // hydration above deliberately skips this return). Report the outcome once
  // and strip the one-shot params so a refresh doesn't replay the toast.
  useEffect(() => {
    if (!authReturn || !sessionChecked || authReturnHandled.current) return;
    authReturnHandled.current = true;
    const params = new URLSearchParams(window.location.search);
    params.delete('auth_error');
    params.delete('auth');
    const query = params.toString();
    window.history.replaceState(
      {},
      '',
      `${window.location.pathname}${query ? `?${query}` : ''}`
    );

    if (authReturn.error) {
      showToast(authReturn.error);
      return;
    }
    if (!user) {
      showToast('Google sign-in did not establish a session — please try again.');
      return;
    }
    (async () => {
      const [wishlistOk, bagOk] = await mergeGuestData();
      const returnBookId = consumeReaderReturn();
      navigateTo('shelf');
      refreshBooks().catch(() => {});
      if (returnBookId) openReader(returnBookId);
      if (wishlistOk && bagOk) showToast('Signed in with Google');
    })();
  }, [
    authReturn,
    sessionChecked,
    user,
    navigateTo,
    openReader,
    consumeReaderReturn,
    refreshBooks,
    showToast,
    mergeGuestData,
  ]);

  const signIn = useCallback(
    async (email, password) => {
      const signedInUser = await api.signIn(email, password);
      setUser(signedInUser);
      serverBagRef.current = null;
      // Fold the guest bag/wishlist into the new account before resolving so
      // they are ready when the caller navigates away.
      await mergeGuestData();
      // Viewer-specific readerAccess flags change after sign-in.
      refreshBooks().catch(() => {});
      return signedInUser;
    },
    [mergeGuestData, refreshBooks]
  );

  const register = useCallback(
    async (payload) => {
      const registeredUser = await api.register(payload);
      setUser(registeredUser);
      serverBagRef.current = null;
      await mergeGuestData();
      refreshBooks().catch(() => {});
      return registeredUser;
    },
    [mergeGuestData, refreshBooks]
  );

  const signOut = useCallback(async () => {
    try {
      await api.signOut();
    } catch {
      // Cookie may already be gone; still clear local state.
    }
    setUser(null);
    serverBagRef.current = null;
    pendingCartSync.current = false;
    writeStored(CART_SYNC_PENDING_KEY, null);
    refreshBooks().catch(() => {});
  }, [refreshBooks]);

  // --- Concierge ------------------------------------------------------------------
  // Book Finder tries semantic search first (pgvector chunk embeddings via the
  // API) and falls back to the local keyword recommender if it is unavailable.
  const sendConciergeMessage = useCallback(
    async (textOverride = null) => {
      const trimmed = (textOverride !== null ? textOverride : chatInput).trim();
      if (!trimmed) return;
      setMessages((prev) => [
        ...prev,
        { id: `u-${Date.now()}`, role: 'user', text: trimmed },
      ]);
      if (textOverride === null) setChatInput('');
      setIsTyping(true);

      let reply = '';
      let recommendations = [];
      let matchedTerm = '';
      try {
        const apiBooks = await api.semanticSearchBooks(trimmed, 3);
        recommendations = (apiBooks || [])
          .map((item) => booksById[item.id] || normalizeBook(item))
          .filter(Boolean)
          .slice(0, 3);
        if (recommendations.length > 0) {
          reply = 'Here are the closest open-access books for your question:';
        }
      } catch {
        // Fall through to the local keyword recommender below.
      }

      if (recommendations.length === 0) {
        const fallback = recommendBooks(books, trimmed, 3);
        reply = fallback.reply;
        recommendations = fallback.books;
        matchedTerm = fallback.matchedTerm;
      }

      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now() + 1}`,
          role: 'assistant',
          text: reply,
          books: recommendations,
          matchedTerm,
        },
      ]);
      setIsTyping(false);
    },
    [chatInput, books, booksById]
  );

  const value = {
    page,
    setPage,
    navigateTo,
    scrollToHomeSection,
    readerBookId,
    openReader,
    closeReader,
    startReaderSignIn,
    consumeReaderReturn,
    sessionChecked,
    activeBookId,
    setActiveBookId,
    activeBook,
    books,
    booksById,
    booksSource,
    booksLoading,
    refreshBooks,
    user,
    signIn,
    register,
    signOut,
    refreshUser,
    readingByBookId,
    setBookStatus,
    clearBookStatus,
    refreshReadingList,
    myReviews,
    refreshReviews,
    journal,
    wishlist,
    toggleWishlist,
    bag,
    addToBag,
    updateBagQty,
    removeFromBag,
    clearBag,
    promoApplied,
    setPromoApplied,
    totals,
    discoverShelfId,
    setDiscoverShelfId,
    pendingSearch,
    setPendingSearch,
    messages,
    setMessages,
    chatInput,
    setChatInput,
    chatInputRef,
    isTyping,
    sendConciergeMessage,
    toastMsg,
    showToast,
    journalOpen,
    setJournalOpen,
  };

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useStore() {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error('useStore must be used inside <StoreProvider>');
  return ctx;
}
