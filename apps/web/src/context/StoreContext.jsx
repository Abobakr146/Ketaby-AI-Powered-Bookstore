import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { DEMO_BOOKS } from '../data/demoBooks.js';
import { bagTotals, normalizeBook } from '../lib/books.js';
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
  const [activeBookId, setActiveBookId] = useState(DEMO_BOOKS[0].id);

  // Catalogue: live GraphQL books when the API is reachable and non-empty,
  // otherwise the bundled demo books (flagged via booksSource).
  const [books, setBooks] = useState(DEMO_BOOKS);
  const [booksSource, setBooksSource] = useState('demo');
  const [booksLoading, setBooksLoading] = useState(true);

  // Auth (Django session cookie is the source of truth; localStorage is a
  // display mirror restored/validated via /api/auth/me/ on load).
  const [user, setUser] = useState(() => readStored('ketaby-user-v1', null));

  // Bag & wishlist (guest cart persisted locally; checkout posts the items
  // to the backend when they are real API books).
  const [wishlist, setWishlist] = useState(() =>
    readStored('ketaby-wishlist-v1', [DEMO_BOOKS[0].id, DEMO_BOOKS[1].id])
  );
  const [bag, setBag] = useState(() =>
    readStored('ketaby-bag-v1', [
      { id: DEMO_BOOKS[0].id, qty: 1 },
      { id: DEMO_BOOKS[2].id, qty: 1 },
    ])
  );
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
        if (!cancelled && apiBooks.length > 0) {
          setBooks(apiBooks.map(normalizeBook));
          setBooksSource('api');
        }
      } catch {
        // API unreachable: keep the demo catalogue (booksSource stays 'demo').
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
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => writeStored('ketaby-user-v1', user), [user]);
  useEffect(() => writeStored('ketaby-wishlist-v1', wishlist), [wishlist]);
  useEffect(() => writeStored('ketaby-bag-v1', bag), [bag]);

  const booksById = useMemo(() => {
    const map = {};
    for (const book of books) map[book.id] = book;
    return map;
  }, [books]);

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

  // --- Bag & wishlist ---------------------------------------------------------
  const toggleWishlist = useCallback(
    (id, e) => {
      if (e) e.stopPropagation();
      const exists = wishlist.includes(id);
      setWishlist((prev) => (exists ? prev.filter((x) => x !== id) : [...prev, id]));
      showToast(exists ? 'Removed from your shelf' : 'Saved to your shelf');
    },
    [wishlist, showToast]
  );

  const addToBag = useCallback(
    (id, qty = 1) => {
      setBag((prev) => {
        const existing = prev.find((i) => i.id === id);
        if (existing) {
          return prev.map((i) => (i.id === id ? { ...i, qty: i.qty + qty } : i));
        }
        return [...prev, { id, qty }];
      });
      showToast('Added to your bag');
    },
    [showToast]
  );

  const updateBagQty = useCallback((id, delta) => {
    setBag((prev) =>
      prev
        .map((i) => (i.id === id ? { ...i, qty: i.qty + delta } : i))
        .filter((i) => i.qty > 0)
    );
  }, []);

  const removeFromBag = useCallback((id) => {
    setBag((prev) => prev.filter((i) => i.id !== id));
  }, []);

  const clearBag = useCallback(() => setBag([]), []);

  // --- Auth ---------------------------------------------------------------------
  const signIn = useCallback(async (email, password) => {
    const signedInUser = await api.signIn(email, password);
    setUser(signedInUser);
    return signedInUser;
  }, []);

  const register = useCallback(async (payload) => {
    const registeredUser = await api.register(payload);
    setUser(registeredUser);
    return registeredUser;
  }, []);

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
