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

const INITIAL_MESSAGES = [
  {
    id: 'm1',
    role: 'user',
    text: 'I loved The Midnight Library. Something equally hopeful, but a little less fantastical?',
  },
  {
    id: 'm2',
    role: 'assistant',
    text: 'A story about second chances. I have just the shelf.',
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

export function StoreProvider({ children }) {
  // Page routing state: 'home' | 'discover' | 'book' | 'signin' | 'shelf' | 'bag' | 'checkout' | 'concierge'
  const [page, setPage] = useState('home');
  const [activeBookId, setActiveBookId] = useState(null);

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
  const [discoverMoodId, setDiscoverMoodId] = useState('');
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
  const authReturnHandled = useRef(false);

  const showToast = useCallback((msg) => {
    setToastMsg(msg);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToastMsg(''), 2600);
  }, []);

  // --- Catalogue loading ---------------------------------------------------
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const apiBooks = await api.fetchBooks(100);
        if (!cancelled) {
          setBooks(apiBooks.map(normalizeBook));
          setBooksSource('api');
        }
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
  }, []);

  // --- Auth session restore -------------------------------------------------
  useEffect(() => {
    let cancelled = false;
    api
      .fetchMe()
      .then((me) => {
        if (cancelled) return;
        setUser(me);
        writeStored('ketaby-user-v1', me);
        // Session restored: adopt the user's server cart as the working bag.
        // (A fresh sign-in merges the guest bag instead — see signIn/register.)
        if (me) {
          api
            .fetchCart()
            .then((cart) => {
              if (!cancelled && cart) setBag(api.cartToBag(cart));
            })
            .catch(() => {});
        }
      })
      .catch(() => {});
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
    setMyReviews(reviews.map(normalizeReview));
  }, []);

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
      const next = prev.filter((item) => booksById[item.id]);
      return next.length === prev.length ? prev : next;
    });
  }, [books, booksById]);

  const activeBook = booksById[activeBookId] || books[0];
  const totals = useMemo(
    () => bagTotals(booksById, bag, promoApplied),
    [booksById, bag, promoApplied]
  );

  // --- Navigation ------------------------------------------------------------
  const navigateTo = useCallback((nextPage, bookId = null) => {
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

  // Google sign-in drops the browser back here after the OAuth round trip.
  // Report the outcome once, then strip the one-shot params so a refresh
  // doesn't replay the toast. Success waits for the session restore to land
  // before navigating, otherwise ShelfPage would briefly show its
  // "not signed in" state.
  useEffect(() => {
    if (authReturnHandled.current) return;
    const params = new URLSearchParams(window.location.search);
    const error = params.get('auth_error');
    if (!error && params.get('auth') !== 'google') return;
    if (!error && !user) return;

    authReturnHandled.current = true;
    params.delete('auth_error');
    params.delete('auth');
    const query = params.toString();
    window.history.replaceState(
      {},
      '',
      `${window.location.pathname}${query ? `?${query}` : ''}`
    );

    if (error) {
      showToast(error);
      return;
    }
    navigateTo('shelf');
    showToast('Signed in with Google');
  }, [user, navigateTo, showToast]);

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
      const maxStock = book && typeof book.stock === 'number' ? book.stock : null;
      const existing = bag.find((i) => i.id === id);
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

      setBag((prev) => {
        const ex = prev.find((i) => i.id === id);
        if (ex) {
          return prev.map((i) => (i.id === id ? { ...i, qty: targetQty } : i));
        }
        return [...prev, { id, qty: targetQty }];
      });
      showToast(capped ? `Only ${maxStock} available — added all we can` : 'Added to your bag');
      // Keep the signed-in user's server cart in sync (best-effort; the local
      // bag stays the working copy and checkout is authoritative).
      if (user && isUuid(id)) {
        api.cartSetQuantity(id, targetQty).catch(() => {});
      }
    },
    [showToast, booksById, bag, user]
  );

  const updateBagQty = useCallback(
    (id, delta) => {
      const book = booksById[id];
      const maxStock = book && typeof book.stock === 'number' ? book.stock : null;
      // Target quantity for this change (used for the server sync too).
      const item = bag.find((i) => i.id === id);
      let targetQty = 0;
      if (item) {
        targetQty = item.qty + delta;
        if (maxStock !== null) targetQty = Math.min(targetQty, maxStock);
        if (targetQty < 1) targetQty = 0;
      }
      setBag((prev) =>
        prev
          .map((i) => {
            if (i.id !== id) return i;
            let nextQty = i.qty + delta;
            if (maxStock !== null) nextQty = Math.min(nextQty, maxStock);
            return { ...i, qty: nextQty };
          })
          .filter((i) => i.qty > 0)
      );
      if (user && isUuid(id) && item) {
        const sync =
          targetQty > 0 ? api.cartSetQuantity(id, targetQty) : api.cartRemove(id);
        sync.catch(() => {});
      }
    },
    [bag, booksById, user]
  );

  const removeFromBag = useCallback(
    (id) => {
      setBag((prev) => prev.filter((i) => i.id !== id));
      if (user && isUuid(id)) {
        api.cartRemove(id).catch(() => {});
      }
    },
    [user]
  );

  const clearBag = useCallback(() => {
    setBag([]);
    if (user) {
      api.cartClear().catch(() => {});
    }
  }, [user]);

  // --- Auth ---------------------------------------------------------------------
  // Guest wishlist (localStorage) -> backend reading list, best-effort:
  // only API-book ids with no existing entry are added as want_to_read.
  const mergeGuestWishlist = useCallback(async () => {
    const guestIds = readStored('ketaby-wishlist-v1', []).filter(isUuid);
    if (guestIds.length === 0) return;
    try {
      const entries = await api.fetchReadingList();
      const known = new Set(entries.map((e) => e.book.id));
      for (const id of guestIds) {
        if (!known.has(id)) {
          await api.setReadingStatus(id, 'want_to_read').catch(() => {});
        }
      }
      await refreshReadingList();
    } catch {
      // Offline/API error: guest wishlist remains local-only.
    }
  }, [refreshReadingList]);

  // --- Server cart sync ------------------------------------------------------
  // Guests keep the bag in localStorage. Signed-in customers also persist it on
  // the server (apps/api/apps/graphql/cart.py) so it survives across sessions.
  // Session-restore hydration lives in the fetchMe effect above; a fresh sign-in
  // folds the guest bag in via mergeGuestBag below.

  // Fold the guest localStorage bag into the server cart (on sign-in), then
  // adopt the merged server cart as the working bag.
  const mergeGuestBag = useCallback(async () => {
    const guestItems = readStored('ketaby-bag-v1', [])
      .filter((i) => isUuid(i.id))
      .map((i) => ({ bookId: i.id, quantity: i.qty }));
    try {
      const cart =
        guestItems.length > 0
          ? await api.cartMerge(guestItems)
          : await api.fetchCart();
      if (cart) setBag(api.cartToBag(cart));
    } catch {
      // Merge failed: the local bag is untouched and will retry next sign-in.
    }
  }, []);


  const signIn = useCallback(
    async (email, password) => {
      const signedInUser = await api.signIn(email, password);
      setUser(signedInUser);
      mergeGuestWishlist();
      // Fold the guest bag into the server cart before resolving so the bag is
      // ready when the caller navigates away.
      await mergeGuestBag();
      return signedInUser;
    },
    [mergeGuestWishlist, mergeGuestBag]
  );

  const register = useCallback(
    async (payload) => {
      const registeredUser = await api.register(payload);
      setUser(registeredUser);
      mergeGuestWishlist();
      await mergeGuestBag();
      return registeredUser;
    },
    [mergeGuestWishlist, mergeGuestBag]
  );

  const signOut = useCallback(async () => {
    try {
      await api.signOut();
    } catch {
      // Cookie may already be gone; still clear local state.
    }
    setUser(null);
  }, []);

  // --- Concierge ------------------------------------------------------------------
  const sendConciergeMessage = useCallback(
    (textOverride = null) => {
      const trimmed = (textOverride !== null ? textOverride : chatInput).trim();
      if (!trimmed) return;
      const { reply, books: recommendations } = recommendBooks(books, trimmed);
      setMessages((prev) => [
        ...prev,
        { id: `u-${Date.now()}`, role: 'user', text: trimmed },
      ]);
      if (textOverride === null) setChatInput('');
      setIsTyping(true);
      setTimeout(() => {
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now() + 1}`,
            role: 'assistant',
            text: reply,
            books: recommendations,
          },
        ]);
        setIsTyping(false);
      }, 350);
    },
    [chatInput, books]
  );

  const value = {
    page,
    setPage,
    navigateTo,
    scrollToHomeSection,
    activeBookId,
    setActiveBookId,
    activeBook,
    books,
    booksById,
    booksSource,
    booksLoading,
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
    discoverMoodId,
    setDiscoverMoodId,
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
