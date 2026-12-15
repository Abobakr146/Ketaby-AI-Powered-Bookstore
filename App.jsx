import React, { useState, useRef } from 'react';
import {
  ShoppingBag,
  Heart,
  ArrowUpRight,
  ArrowUp,
  ArrowRight,
  ArrowLeft,
  Sparkles,
  X,
  Plus,
  Minus,
  Trash2,
  Check,
  Menu,
  Star,
  Search,
  ChevronDown,
  Lock,
  BookOpen,
} from 'lucide-react';

const BOOKS = [
  {
    id: 'art-of-noticing',
    title: 'The art of noticing',
    coverTitle: ['The art of', 'noticing'],
    author: 'Elena Marsh',
    price: 24,
    category: 'A FRESH PERSPECTIVE',
    genre: 'Personal growth',
    language: 'English',
    format: 'Paperback',
    pages: 256,
    rating: 4.8,
    reviewCount: 128,
    moodId: 'fresh-perspective',
    cardBg: '#EBE3FC',
    coverBg: '#FF7349',
    description:
      'A small invitation to pay attention. Through thoughtful essays and everyday observations, Elena Marsh helps us rediscover the extraordinary hiding in ordinary moments.',
    closerLook:
      'What if a more meaningful life begins not with doing more, but with noticing more? This warm, practical collection explores attention, creativity, and the beauty of being present.',
    publisher: 'Published by Field Notes Press · 2025',
    isbn: 'ISBN 978-1-4028-9462-6',
    authorBio:
      'Elena writes about everyday creativity and the quiet art of paying attention. This is her third collection of essays.',
    finishedDate: '12 May 2026',
  },
  {
    id: 'space-between',
    title: 'The space between',
    coverTitle: ['The space', 'between'],
    author: 'Nora Ellis',
    price: 22,
    category: 'FOR THE THOUGHTFUL SOUL',
    genre: 'Literary fiction',
    language: 'English',
    format: 'Paperback',
    pages: 312,
    rating: 4.6,
    reviewCount: 94,
    moodId: 'little-escape',
    cardBg: '#EDE9DF',
    coverBg: '#C6B7FA',
    description:
      'A warm, grounded novel about second chances, unexpected friendships, and the quiet turning points that reshape a life.',
    closerLook:
      'Set across two seasons in a quiet bookshop by the river, Nora Ellis crafts an intimate story about the pauses between chapters.',
    publisher: 'Published by Harbor & Ink · 2026',
    isbn: 'ISBN 978-1-4028-9510-4',
    authorBio:
      'Nora Ellis is a novelist whose work explores memory, community, and the small kindnesses that hold people together.',
    finishedDate: '28 Apr 2026',
  },
  {
    id: 'quieter-kind-of-life',
    title: 'A quieter kind of life',
    coverTitle: ['A quieter', 'kind of life'],
    author: 'James Holloway',
    price: 26,
    category: 'A MOMENT OF CALM',
    genre: 'Philosophy',
    language: 'English',
    format: 'Paperback',
    pages: 224,
    rating: 4.9,
    reviewCount: 162,
    moodId: 'slower-moment',
    cardBg: '#E3DDFB',
    coverBg: '#D6FC51',
    description:
      'Reflections on stepping off the treadmill of constant urgency, building intentional mornings, and making room for deep reading.',
    closerLook:
      'Part memoir, part field guide, James Holloway shows how small shifts in daily rhythm create space for clarity and calm.',
    publisher: 'Published by Stillwater Press · 2025',
    isbn: 'ISBN 978-1-4028-9488-6',
    authorBio:
      'James Holloway is an essayist and cultural observer writing on slow living, architecture, and attention.',
    finishedDate: '19 Apr 2026',
  },
  {
    id: 'where-we-begin-again',
    title: 'Where we begin again',
    coverTitle: ['Where we', 'begin', 'again'],
    author: 'Clara Bennett',
    price: 19,
    category: 'A STORY TO GET LOST IN',
    genre: 'Literary fiction',
    language: 'English',
    format: 'Paperback',
    pages: 286,
    rating: 4.7,
    reviewCount: 83,
    moodId: 'true-story',
    cardBg: '#F4E1D6',
    coverBg: '#E6C9FF',
    description:
      'An intimate portrait of starting over in a coastal town, woven with letters, memory, and the books that carry us through.',
    closerLook:
      'Told through found letters and late-night conversations, Clara Bennett captures the tender courage of beginning anew.',
    publisher: 'Published by Tidewater Books · 2026',
    isbn: 'ISBN 978-1-4028-9533-3',
    authorBio:
      'Clara Bennett writes lyrical fiction rooted in coastal towns, family history, and second acts.',
    finishedDate: '10 Apr 2026',
  },
  {
    id: 'small-wonders',
    title: 'Small wonders',
    coverTitle: ['Small', 'wonders'],
    author: 'Elena Marsh',
    price: 20,
    category: 'A FRESH PERSPECTIVE',
    genre: 'Memoir & essays',
    language: 'English',
    format: 'Paperback',
    pages: 204,
    rating: 4.5,
    reviewCount: 71,
    moodId: 'fresh-perspective',
    cardBg: '#EBE3FC',
    coverBg: '#FF7349',
    description:
      'Short, luminous essays celebrating morning walks, handwritten marginalia, and the quiet rituals that anchor our weeks.',
    closerLook:
      'A companion volume to The art of noticing, perfect for keeping on a bedside table and reading a few pages at a time.',
    publisher: 'Published by Field Notes Press · 2024',
    isbn: 'ISBN 978-1-4028-9401-5',
    authorBio:
      'Elena writes about everyday creativity and the quiet art of paying attention.',
    finishedDate: '02 Mar 2026',
  },
  {
    id: 'room-to-breathe',
    title: 'Room to breathe',
    coverTitle: ['Room to', 'breathe'],
    author: 'James Holloway',
    price: 23,
    category: 'A MOMENT OF CALM',
    genre: 'Personal growth',
    language: 'English',
    format: 'Hardcover',
    pages: 240,
    rating: 4.6,
    reviewCount: 64,
    moodId: 'slower-moment',
    cardBg: '#E3DDFB',
    coverBg: '#D6FC51',
    description:
      'An invitation to clear mental clutter, honor unhurried afternoons, and design a life with generous margins.',
    closerLook:
      'With calm, grounded prose, Holloway examines why boredom and stillness are essential ingredients for original thought.',
    publisher: 'Published by Stillwater Press · 2025',
    isbn: 'ISBN 978-1-4028-9499-2',
    authorBio:
      'James Holloway is an essayist and cultural observer writing on slow living, architecture, and attention.',
    finishedDate: '18 Feb 2026',
  },
];

const MOODS = [
  {
    id: 'little-escape',
    number: '01',
    title: 'A little escape',
    subtitle: 'Fiction that takes you elsewhere',
    bg: '#C8BAFA',
  },
  {
    id: 'fresh-perspective',
    number: '02',
    title: 'A fresh perspective',
    subtitle: 'Ideas that stay with you',
    bg: '#D6FC51',
  },
  {
    id: 'true-story',
    number: '03',
    title: 'A true story',
    subtitle: 'Lives worth getting to know',
    bg: '#FF8B6A',
  },
  {
    id: 'slower-moment',
    number: '04',
    title: 'A slower moment',
    subtitle: 'Make a little room for yourself',
    bg: '#E4C6FF',
  },
];

const READER_REVIEWS = [
  {
    id: 'r1',
    author: 'Alex Morgan',
    badge: 'Verified reader',
    rating: 5,
    quote:
      'A lovely reminder to slow down. I found myself noticing the little things long after the last page.',
  },
  {
    id: 'r2',
    author: 'Sam Taylor',
    badge: 'Verified reader',
    rating: 5,
    quote:
      'Thoughtful without being heavy. The kind of book you underline and pass to a friend.',
  },
  {
    id: 'r3',
    author: 'Jamie Lee',
    badge: 'Verified reader',
    rating: 5,
    quote:
      'Beautiful little essays. Best enjoyed a few pages at a time, with your morning coffee.',
  },
];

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
    bookIds: ['space-between', 'where-we-begin-again'],
  },
];

function BookCover({ titleLines, author, bgColor, size = 'md', className = '' }) {
  const sizes = {
    xs: 'w-9 h-12 p-1.5',
    sm: 'w-14 h-20 p-2',
    md: 'w-[148px] h-[206px] p-4',
    lg: 'w-[220px] sm:w-[250px] h-[310px] sm:h-[350px] p-6',
    hero: 'w-[170px] sm:w-[200px] h-[245px] sm:h-[285px] p-5',
  };

  const titleSizes = {
    xs: 'text-[6px]',
    sm: 'text-[8px]',
    md: 'text-[18px]',
    lg: 'text-[28px] sm:text-[32px]',
    hero: 'text-[22px] sm:text-[25px]',
  };

  const authorSizes = {
    xs: 'text-[4px]',
    sm: 'text-[5px]',
    md: 'text-[8.5px]',
    lg: 'text-[11px]',
    hero: 'text-[9.5px]',
  };

  const shadowStyle =
    size === 'xs' || size === 'sm'
      ? '2px 2px 0px #18181B'
      : size === 'lg' || size === 'hero'
      ? '6px 7px 0px #18181B'
      : '4px 5px 0px #18181B';

  return (
    <div
      className={`relative select-none border-[1.5px] border-[#18181B] rounded-[3px] flex flex-col justify-between transition-transform duration-300 shrink-0 ${sizes[size]} ${className}`}
      style={{ backgroundColor: bgColor, boxShadow: shadowStyle }}
    >
      <div className="absolute left-2 top-0 bottom-0 w-[1px] bg-[#18181B]/15 pointer-events-none" />
      <div className={size === 'xs' || size === 'sm' ? 'pl-1' : 'pl-2'}>
        <div
          className={`font-bold tracking-tight text-[#18181B] leading-[1.05] ${titleSizes[size]}`}
        >
          {titleLines.map((line, i) => (
            <div key={i}>{line}</div>
          ))}
        </div>
      </div>

      {size !== 'xs' && (
        <div className={size === 'sm' ? 'pl-1 space-y-1' : 'pl-2 space-y-2.5'}>
          <div className="h-[1.5px] w-full bg-[#18181B]/75" />
          <div
            className={`uppercase font-semibold tracking-[0.06em] text-[#18181B] truncate ${authorSizes[size]}`}
          >
            {author}
          </div>
        </div>
      )}
    </div>
  );
}

export default function App() {
  // Page routing state: 'home' | 'discover' | 'book' | 'signin' | 'shelf' | 'bag' | 'checkout'
  const [page, setPage] = useState('home');
  const [activeBookId, setActiveBookId] = useState('art-of-noticing');

  // Auth & Profile
  const [isSignedIn, setIsSignedIn] = useState(false);
  const [signInMode, setSignInMode] = useState('signin'); // 'signin' | 'signup'
  const [signInEmail, setSignInEmail] = useState('');
  const [signInPassword, setSignInPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [shelfTab, setShelfTab] = useState('My books');
  const [shelfSubTab, setShelfSubTab] = useState('Read');

  // Bag & Wishlist
  const [wishlist, setWishlist] = useState(['art-of-noticing', 'space-between']);
  const [bag, setBag] = useState([
    { id: 'art-of-noticing', qty: 1 },
    { id: 'quieter-kind-of-life', qty: 1 },
  ]);
  const [promoCode, setPromoCode] = useState('');
  const [promoApplied, setPromoApplied] = useState(false);
  const [isGiftOrder, setIsGiftOrder] = useState(false);

  // Discover Search & Filters
  const [searchQuery, setSearchQuery] = useState('Reflective reads');
  const [selectedGenres, setSelectedGenres] = useState([]);
  const [selectedLanguages, setSelectedLanguages] = useState([]);
  const [selectedFormats, setSelectedFormats] = useState([]);
  const [minRating, setMinRating] = useState(0);
  const [sortBy, setSortBy] = useState('best');

  // Book Detail
  const [detailQty, setDetailQty] = useState(1);
  const [reviews, setReviews] = useState(READER_REVIEWS);
  const [reviewModalOpen, setReviewModalOpen] = useState(false);
  const [newReviewText, setNewReviewText] = useState('');

  // Checkout
  const [checkoutEmail, setCheckoutEmail] = useState('alex.morgan@example.com');
  const [firstName, setFirstName] = useState('Alex');
  const [lastName, setLastName] = useState('Morgan');
  const [street, setStreet] = useState('');
  const [apt, setApt] = useState('');
  const [city, setCity] = useState('');
  const [zip, setZip] = useState('');
  const [stateRegion, setStateRegion] = useState('');
  const [country, setCountry] = useState('United States');
  const [phone, setPhone] = useState('');
  const [sameAsBilling, setSameAsBilling] = useState(true);
  const [paymentMethod, setPaymentMethod] = useState('card');
  const [orderPlaced, setOrderPlaced] = useState(false);

  // Home Concierge & Newsletter & Modals
  const [messages, setMessages] = useState(INITIAL_MESSAGES);
  const [chatInput, setChatInput] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const chatInputRef = useRef(null);
  const [newsletterEmail, setNewsletterEmail] = useState('');
  const [subscribed, setSubscribed] = useState(false);
  const [newsletterError, setNewsletterError] = useState('');
  const [journalOpen, setJournalOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [toastMsg, setToastMsg] = useState('');

  const showToast = (msg) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg(''), 2600);
  };

  const navigateTo = (nextPage, bookId = null) => {
    setMobileMenuOpen(false);
    if (bookId) {
      setActiveBookId(bookId);
      setDetailQty(1);
    }
    setPage(nextPage);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const scrollToHomeSection = (sectionId) => {
    setMobileMenuOpen(false);
    if (page !== 'home') {
      setPage('home');
      setTimeout(() => {
        document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    } else {
      document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' });
    }
  };

  const totalBagCount = bag.reduce((sum, item) => sum + item.qty, 0);
  const subtotal = bag.reduce((sum, item) => {
    const b = BOOKS.find((x) => x.id === item.id);
    return sum + (b ? b.price * item.qty : 0);
  }, 0);
  const discount = promoApplied ? subtotal * 0.1 : 0;
  const estimatedTax = subtotal > 0 ? +(subtotal * 0.08).toFixed(2) : 0;
  const grandTotal = Math.max(0, subtotal - discount + estimatedTax);

  const toggleWishlist = (id, e) => {
    if (e) e.stopPropagation();
    const exists = wishlist.includes(id);
    setWishlist((prev) =>
      exists ? prev.filter((x) => x !== id) : [...prev, id]
    );
    showToast(exists ? 'Removed from your shelf' : 'Saved to your shelf');
  };

  const addToBag = (id, qty = 1) => {
    setBag((prev) => {
      const existing = prev.find((i) => i.id === id);
      if (existing) {
        return prev.map((i) => (i.id === id ? { ...i, qty: i.qty + qty } : i));
      }
      return [...prev, { id, qty }];
    });
    showToast('Added to your bag');
  };

  const updateBagQty = (id, delta) => {
    setBag((prev) =>
      prev
        .map((i) => (i.id === id ? { ...i, qty: i.qty + delta } : i))
        .filter((i) => i.qty > 0)
    );
  };

  const removeFromBag = (id) => {
    setBag((prev) => prev.filter((i) => i.id !== id));
  };

  const toggleFilter = (setter, value) => {
    setter((prev) =>
      prev.includes(value) ? prev.filter((v) => v !== value) : [...prev, value]
    );
  };

  const sendConciergeMessage = (textOverride = null) => {
    const trimmed = (textOverride !== null ? textOverride : chatInput).trim();
    if (!trimmed) return;
    const lower = trimmed.toLowerCase();
    let reply = 'Thoughtful choice. Here are two titles from our shelf that fit:';
    let recIds = ['art-of-noticing', 'quieter-kind-of-life'];
    if (lower.includes('calm') || lower.includes('slow') || lower.includes('quiet') || lower.includes('weekend')) {
      reply = 'For a slower, calmer pace, start with these two:';
      recIds = ['quieter-kind-of-life', 'room-to-breathe'];
    } else if (lower.includes('hope') || lower.includes('fiction') || lower.includes('story') || lower.includes('midnight') || lower.includes('starting over')) {
      reply = 'Stories of renewal, second chances, and quiet connection, picked for you:';
      recIds = ['space-between', 'where-we-begin-again'];
    } else if (lower.includes('essay') || lower.includes('creativity') || lower.includes('notic')) {
      reply = 'Warm, observant essays on everyday attention and creativity:';
      recIds = ['art-of-noticing', 'small-wonders'];
    }
    const userMsg = { id: `u-${Date.now()}`, role: 'user', text: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    if (textOverride === null) setChatInput('');
    setIsTyping(true);
    setTimeout(() => {
      setMessages((prev) => [
        ...prev,
        { id: `a-${Date.now() + 1}`, role: 'assistant', text: reply, bookIds: recIds },
      ]);
      setIsTyping(false);
    }, 350);
  };

  const handleConciergeSubmit = (e) => {
    e.preventDefault();
    sendConciergeMessage();
  };

  const activeBook = BOOKS.find((b) => b.id === activeBookId) || BOOKS[0];

  const filteredDiscoverBooks = BOOKS.filter((b) => {
    if (selectedGenres.length && !selectedGenres.includes(b.genre)) return false;
    if (selectedLanguages.length && !selectedLanguages.includes(b.language)) return false;
    if (selectedFormats.length && !selectedFormats.includes(b.format)) return false;
    if (minRating > 0 && b.rating < minRating) return false;
    if (
      searchQuery.trim() &&
      searchQuery.trim().toLowerCase() !== 'reflective reads'
    ) {
      const q = searchQuery.toLowerCase();
      return (
        b.title.toLowerCase().includes(q) ||
        b.author.toLowerCase().includes(q) ||
        b.genre.toLowerCase().includes(q) ||
        b.description.toLowerCase().includes(q)
      );
    }
    return true;
  }).sort((a, b) => {
    if (sortBy === 'price-asc') return a.price - b.price;
    if (sortBy === 'price-desc') return b.price - a.price;
    if (sortBy === 'rating') return b.rating - a.rating;
    return 0;
  });

  return (
    <div
      className="min-h-screen bg-[#F7F5F0] text-[#18181B] antialiased selection:bg-[#D6FC51] selection:text-[#18181B] flex flex-col"
      style={{
        fontFamily:
          "'Plus Jakarta Sans', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* Toast Notification */}
      {toastMsg && (
        <div
          className="fixed bottom-6 right-6 z-50 bg-[#141418] text-[#D6FC51] px-5 py-3 rounded-full border-[1.5px] border-[#18181B] text-[13px] font-bold flex items-center gap-2"
          style={{ boxShadow: '3px 4px 0px #18181B' }}
        >
          <Check className="w-4 h-4" />
          <span>{toastMsg}</span>
        </div>
      )}

      {/* Navigation */}
      <header className="sticky top-0 z-40 bg-[#F7F5F0]/95 backdrop-blur-sm border-b border-[#E5E1D8]">
        <div className="max-w-[1220px] mx-auto px-5 sm:px-8 h-[72px] flex items-center justify-between">
          <button
            type="button"
            onClick={() => navigateTo('home')}
            className="text-[28px] tracking-tight text-[#1E332A] font-normal leading-none cursor-pointer"
            style={{ fontFamily: "'Georgia', 'Times New Roman', serif" }}
          >
            Ketaby
          </button>

          <nav className="hidden md:flex items-center gap-9 text-[14px] font-medium text-[#2A332F]">
            <button
              type="button"
              onClick={() => navigateTo('discover')}
              className={`hover:text-[#5E2CED] transition-colors cursor-pointer ${
                page === 'discover' ? 'text-[#5E2CED] font-semibold' : ''
              }`}
            >
              Discover
            </button>
            <button
              type="button"
              onClick={() => navigateTo('concierge')}
              className={`hover:text-[#5E2CED] transition-colors cursor-pointer ${
                page === 'concierge' ? 'text-[#5E2CED] font-semibold' : ''
              }`}
            >
              Concierge
            </button>
            <button
              type="button"
              onClick={() => scrollToHomeSection('shelves')}
              className="hover:text-[#5E2CED] transition-colors cursor-pointer"
            >
              Bookshelves
            </button>
            <button
              type="button"
              onClick={() => scrollToHomeSection('journal')}
              className="hover:text-[#5E2CED] transition-colors cursor-pointer"
            >
              The journal
            </button>
          </nav>

          <div className="flex items-center gap-5 sm:gap-7 text-[14px] font-medium text-[#2A332F]">
            {isSignedIn ? (
              <button
                type="button"
                onClick={() => navigateTo('shelf')}
                className={`hidden sm:inline-block hover:text-[#5E2CED] transition-colors cursor-pointer ${
                  page === 'shelf' ? 'text-[#5E2CED] font-semibold' : ''
                }`}
              >
                My shelf
              </button>
            ) : (
              <button
                type="button"
                onClick={() => navigateTo('signin')}
                className={`hidden sm:inline-block hover:text-[#5E2CED] transition-colors cursor-pointer ${
                  page === 'signin' ? 'text-[#5E2CED] font-semibold' : ''
                }`}
              >
                Sign in
              </button>
            )}

            <button
              type="button"
              onClick={() => navigateTo('bag')}
              className={`inline-flex items-center gap-2 hover:text-[#5E2CED] transition-colors cursor-pointer ${
                page === 'bag' ? 'text-[#5E2CED] font-semibold' : ''
              }`}
            >
              <ShoppingBag className="w-[17px] h-[17px] stroke-[1.75]" />
              <span>Bag ({totalBagCount})</span>
            </button>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="md:hidden p-1.5 rounded-lg border border-[#18181B]/20"
              aria-label="Toggle navigation"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <div className="md:hidden border-t border-[#E5E1D8] bg-[#F7F5F0] px-5 py-4 flex flex-col gap-3 text-[15px] font-medium">
            <button
              type="button"
              onClick={() => navigateTo('discover')}
              className="text-left py-1 hover:text-[#5E2CED]"
            >
              Discover
            </button>
            <button
              type="button"
              onClick={() => navigateTo('concierge')}
              className="text-left py-1 hover:text-[#5E2CED]"
            >
              Concierge
            </button>
            <button
              type="button"
              onClick={() => scrollToHomeSection('shelves')}
              className="text-left py-1 hover:text-[#5E2CED]"
            >
              Bookshelves
            </button>
            <button
              type="button"
              onClick={() => scrollToHomeSection('journal')}
              className="text-left py-1 hover:text-[#5E2CED]"
            >
              The journal
            </button>
            <button
              type="button"
              onClick={() => navigateTo(isSignedIn ? 'shelf' : 'signin')}
              className="text-left py-1 hover:text-[#5E2CED]"
            >
              {isSignedIn ? 'My shelf' : 'Sign in'}
            </button>
          </div>
        )}
      </header>

      {/* MAIN CONTENT */}
      <main className="flex-1">
        {/* ======================== 1. HOMEPAGE ======================== */}
        {page === 'home' && (
          <>
            <section className="max-w-[1220px] mx-auto px-5 sm:px-8 pt-10 pb-14 md:pt-14 md:pb-20">
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-8 items-center">
                <div className="lg:col-span-6 space-y-6">
                  <div className="inline-flex items-center gap-2 text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
                    <span className="w-2 h-2 rounded-full bg-[#5E2CED]" />
                    <span>A LITTLE INTELLIGENCE. A LOT OF HEART.</span>
                  </div>
                  <h1 className="text-[44px] sm:text-[58px] lg:text-[64px] font-extrabold tracking-[-0.03em] leading-[1.03] text-[#18181B]">
                    Your next great read,{' '}
                    <span className="text-[#5E2CED]">closer than you think.</span>
                  </h1>
                  <p className="text-[16px] sm:text-[17px] leading-[1.6] text-[#52525B] max-w-[440px]">
                    Discover books that meet you where you are. Thoughtfully
                    curated by readers, thoughtfully matched by AI.
                  </p>
                  <div className="flex flex-wrap items-center gap-3.5 pt-1">
                    <button
                      type="button"
                      onClick={() => navigateTo('concierge')}
                      className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] hover:-translate-y-0.5 transition-transform cursor-pointer"
                      style={{ boxShadow: '3px 4px 0px #18181B' }}
                    >
                      <span>Find my next read</span>
                      <ArrowUpRight className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => navigateTo('discover')}
                      className="inline-flex items-center px-6 py-3.5 rounded-full bg-transparent text-[#18181B] text-[14px] font-semibold border-[1.5px] border-[#18181B] hover:bg-[#EDE9DF] transition-colors cursor-pointer"
                    >
                      Explore the shelves
                    </button>
                  </div>
                  <p className="text-[12px] text-[#71717A] pt-1">
                    No endless scrolling. Just a story worth your time.
                  </p>
                </div>

                <div className="lg:col-span-6 flex justify-center lg:justify-end">
                  <div className="relative w-full max-w-[520px] aspect-[1.06/1] bg-[#C8BAFA] rounded-[24px] overflow-hidden flex items-center justify-center p-6 sm:p-10">
                    <div className="absolute w-[82%] h-[82%] rounded-full border border-[#5E2CED]/25 pointer-events-none" />
                    <div className="relative flex items-center justify-center -mt-4">
                      <div className="-rotate-[8deg] -mr-5 z-10 hover:rotate-[-5deg] transition-transform duration-300">
                        <BookCover
                          titleLines={['The art', 'of', 'noticing']}
                          author="ELENA MARSH"
                          bgColor="#FF7349"
                          size="hero"
                        />
                      </div>
                      <div className="rotate-[6deg] z-20 translate-y-2 hover:rotate-[3deg] transition-transform duration-300">
                        <BookCover
                          titleLines={['A quieter', 'kind', 'of life']}
                          author="JAMES HOLLOWAY"
                          bgColor="#D6FC51"
                          size="hero"
                        />
                      </div>
                    </div>
                    <div
                      className="absolute bottom-6 right-5 sm:right-7 z-30 bg-white border-[1.5px] border-[#18181B] px-4 py-2.5 -rotate-[3deg]"
                      style={{ boxShadow: '3px 4px 0px #18181B' }}
                    >
                      <div className="text-[10px] font-bold tracking-[0.06em] uppercase text-[#5E2CED]">
                        THE FOLIO EDIT
                      </div>
                      <div className="text-[13px] font-medium text-[#18181B] mt-0.5">
                        A slower kind of discovery
                      </div>
                    </div>
                    <div className="absolute bottom-5 left-6 text-[10px] font-bold tracking-[0.06em] uppercase text-[#18181B]">
                      GOOD BOOKS. BETTER CONNECTIONS.
                    </div>
                  </div>
                </div>
              </div>
            </section>

            <section className="w-full bg-[#D6FC51] border-y border-[#18181B]/10">
              <div className="max-w-[1220px] mx-auto px-5 sm:px-8 py-4 flex flex-col md:flex-row md:items-center justify-between gap-3 text-[13px] sm:text-[14px] font-bold text-[#18181B]">
                <div>Independent spirit. Intelligent discovery.</div>
                <div className="flex flex-wrap items-center gap-x-8 gap-y-2">
                  <span>Curated by people</span>
                  <span>Matched to your taste</span>
                  <span>Made for real readers</span>
                </div>
              </div>
            </section>

            <section
              id="shelves"
              className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16 md:py-20"
            >
              <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
                <div>
                  <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-2">
                    A SHELF WITH YOUR NAME ON IT
                  </div>
                  <h2 className="text-[32px] sm:text-[40px] font-extrabold tracking-[-0.025em] leading-[1.1]">
                    Good stories. Great company.
                  </h2>
                  <p className="text-[15px] text-[#52525B] mt-2">
                    Start with a few favorites. We&apos;ll get to know your kind of book.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => navigateTo('discover')}
                  className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-[#5E2CED] hover:underline cursor-pointer"
                >
                  <span>View all books</span>
                  <ArrowUpRight className="w-4 h-4" />
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
                {BOOKS.slice(0, 4).map((book) => {
                  const isWished = wishlist.includes(book.id);
                  return (
                    <div
                      key={book.id}
                      onClick={() => navigateTo('book', book.id)}
                      className="group cursor-pointer flex flex-col"
                    >
                      <div
                        className="relative rounded-[18px] p-7 flex items-center justify-center mb-4 transition-transform duration-200 group-hover:-translate-y-1"
                        style={{ backgroundColor: book.cardBg }}
                      >
                        <button
                          type="button"
                          onClick={(e) => toggleWishlist(book.id, e)}
                          aria-label={`Save ${book.title}`}
                          className="absolute top-3.5 right-3.5 w-8 h-8 rounded-full bg-white border border-[#18181B] flex items-center justify-center hover:scale-105 transition-transform cursor-pointer z-10"
                        >
                          <Heart
                            className={`w-4 h-4 ${
                              isWished
                                ? 'fill-[#FF7349] text-[#FF7349]'
                                : 'text-[#18181B]'
                            }`}
                          />
                        </button>
                        <BookCover
                          titleLines={book.coverTitle}
                          author={book.author}
                          bgColor={book.coverBg}
                        />
                      </div>
                      <div className="text-[10px] font-bold tracking-[0.06em] uppercase text-[#5E2CED] mb-1">
                        {book.category}
                      </div>
                      <h3 className="text-[17px] font-bold group-hover:text-[#5E2CED] transition-colors">
                        {book.title}
                      </h3>
                      <div className="flex items-center justify-between mt-1 text-[14px]">
                        <span className="text-[#71717A]">{book.author}</span>
                        <span className="font-bold">${book.price.toFixed(2)}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            {/* AI Concierge */}
            <section
              id="concierge"
              className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-20"
            >
              <div className="bg-[#5E2CED] rounded-[28px] p-7 sm:p-11 lg:p-14 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
                <div className="lg:col-span-5 space-y-5">
                  <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#D6FC51]">
                    MEET YOUR AI BOOK CONCIERGE
                  </div>
                  <h2 className="text-[32px] sm:text-[40px] font-extrabold tracking-[-0.025em] leading-[1.08] text-white">
                    A good recommendation starts with a conversation.
                  </h2>
                  <p className="text-[15px] leading-[1.6] text-white/85 max-w-[380px]">
                    A mood, a favorite author, a book you couldn&apos;t put down. Tell
                    Folio what&apos;s on your mind. We&apos;ll find what belongs on
                    your bedside table.
                  </p>
                  <button
                    type="button"
                    onClick={() => navigateTo('concierge')}
                    className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-[#D6FC51] text-[#18181B] text-[14px] font-bold border-[1.5px] border-[#18181B] hover:-translate-y-0.5 transition-transform cursor-pointer"
                    style={{ boxShadow: '3px 4px 0px #18181B' }}
                  >
                    <span>Let&apos;s find your next book</span>
                    <ArrowUpRight className="w-4 h-4" />
                  </button>
                </div>

                <div className="lg:col-span-7">
                  <div
                    className="bg-white rounded-[20px] border-[1.5px] border-[#18181B] overflow-hidden"
                    style={{ boxShadow: '6px 7px 0px #18181B' }}
                  >
                    <div className="px-6 py-4 border-b border-[#E5E1D8] flex items-center gap-2 text-[#5E2CED] font-bold text-[15px]">
                      <Sparkles className="w-4 h-4 fill-[#5E2CED]" />
                      <span>Folio concierge</span>
                    </div>
                    <div className="p-5 sm:p-6 space-y-5 max-h-[340px] overflow-y-auto">
                      {messages.map((msg) =>
                        msg.role === 'user' ? (
                          <div key={msg.id} className="flex justify-end">
                            <div className="bg-[#EBE3FC] text-[#18181B] text-[13.5px] leading-[1.5] px-4 py-3 rounded-[14px] max-w-[85%] sm:max-w-[75%]">
                              {msg.text}
                            </div>
                          </div>
                        ) : (
                          <div key={msg.id} className="space-y-3">
                            <p className="text-[13.5px] text-[#3F3F46]">{msg.text}</p>
                            {msg.bookIds && (
                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                                {msg.bookIds.map((bId) => {
                                  const b = BOOKS.find((item) => item.id === bId);
                                  if (!b) return null;
                                  return (
                                    <button
                                      key={b.id}
                                      type="button"
                                      onClick={() => navigateTo('book', b.id)}
                                      className="flex items-center gap-3 p-3 rounded-[12px] bg-[#F7F5F0] border border-[#E5E1D8] hover:border-[#5E2CED] text-left transition-colors cursor-pointer"
                                    >
                                      <div
                                        className="w-9 h-12 rounded-[3px] shrink-0 border border-[#18181B]/20"
                                        style={{ backgroundColor: b.coverBg }}
                                      />
                                      <div className="min-w-0">
                                        <div className="text-[13px] font-semibold truncate">
                                          {b.title}
                                        </div>
                                        <div className="text-[12px] text-[#71717A] truncate">
                                          {b.author}
                                        </div>
                                      </div>
                                    </button>
                                  );
                                })}
                              </div>
                            )}
                          </div>
                        )
                      )}
                    </div>
                    <form
                      onSubmit={handleConciergeSubmit}
                      className="px-6 py-4 border-t border-[#E5E1D8] flex items-center gap-3 bg-white"
                    >
                      <input
                        ref={chatInputRef}
                        type="text"
                        value={chatInput}
                        onChange={(e) => setChatInput(e.target.value)}
                        placeholder="Ask me anything about books..."
                        className="flex-1 text-[14px] bg-transparent outline-none"
                      />
                      <button
                        type="submit"
                        aria-label="Send message"
                        className="w-8 h-8 rounded-full flex items-center justify-center text-[#5E2CED] hover:bg-[#EBE3FC] cursor-pointer"
                      >
                        <ArrowUp className="w-4 h-4 stroke-[2.25]" />
                      </button>
                    </form>
                  </div>
                </div>
              </div>
            </section>

            {/* Browse by Mood */}
            <section className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-20">
              <div className="mb-8">
                <h2 className="text-[32px] sm:text-[38px] font-extrabold tracking-[-0.025em]">
                  What are you in the mood for?
                </h2>
                <p className="text-[15px] text-[#52525B] mt-1.5">
                  There&apos;s a book for every version of you.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
                {MOODS.map((mood) => (
                  <button
                    key={mood.id}
                    type="button"
                    onClick={() => {
                      setSearchQuery(mood.title);
                      navigateTo('discover');
                    }}
                    className="text-left rounded-[16px] border-[1.5px] border-[#18181B] p-6 flex flex-col justify-between min-h-[168px] transition-transform hover:-translate-y-1 cursor-pointer"
                    style={{
                      backgroundColor: mood.bg,
                      boxShadow: '4px 5px 0px #18181B',
                    }}
                  >
                    <div className="flex items-center justify-between w-full">
                      <span className="text-[12px] font-bold">{mood.number}</span>
                      <ArrowUpRight className="w-4 h-4" />
                    </div>
                    <div className="mt-8">
                      <div className="text-[20px] font-extrabold tracking-tight">
                        {mood.title}
                      </div>
                      <div className="text-[13px] text-[#18181B]/80 mt-1">
                        {mood.subtitle}
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            </section>

            {/* Editors Letter */}
            <section
              id="journal"
              className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-20"
            >
              <div className="bg-[#141418] text-white rounded-[28px] p-8 sm:p-12 lg:p-14 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
                <div className="lg:col-span-6 space-y-5">
                  <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#D6FC51]">
                    THE FOLIO JOURNAL &nbsp;/&nbsp; ISSUE 01
                  </div>
                  <h2 className="text-[34px] sm:text-[42px] font-extrabold tracking-[-0.025em] leading-[1.08]">
                    In praise of <br className="hidden sm:inline" />
                    the unfinished shelf.
                  </h2>
                  <p className="text-[15px] leading-[1.6] text-[#A1A1AA] max-w-[420px]">
                    Why the books we haven&apos;t read yet are a beautiful reminder
                    of everything still waiting to be discovered.
                  </p>
                  <button
                    type="button"
                    onClick={() => setJournalOpen(true)}
                    className="inline-flex items-center gap-1.5 text-[14px] font-bold text-[#D6FC51] hover:underline cursor-pointer"
                  >
                    <span>Read the story</span>
                    <ArrowUpRight className="w-4 h-4" />
                  </button>
                </div>
                <div className="lg:col-span-6 lg:border-l lg:border-white/15 lg:pl-12 space-y-6">
                  <div className="text-[44px] font-black leading-none text-[#D6FC51] tracking-tighter">
                    &ldquo;
                  </div>
                  <blockquote className="text-[26px] sm:text-[32px] font-extrabold tracking-[-0.02em] leading-[1.18] text-[#D6FC51]">
                    A bookshelf is not a to-do list. It is a map of possibility.
                  </blockquote>
                  <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#C8BAFA]">
                    A NOTE FROM OUR EDITORS
                  </div>
                </div>
              </div>
            </section>

            {/* Newsletter */}
            <section className="border-t border-[#E5E1D8]">
              <div className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16 md:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
                <div className="lg:col-span-6 space-y-3">
                  <h2 className="text-[34px] sm:text-[42px] font-extrabold tracking-[-0.025em] leading-[1.08] text-[#5E2CED]">
                    A good read,
                    <br />
                    straight to your inbox.
                  </h2>
                  <p className="text-[15px] leading-[1.6] text-[#52525B] max-w-[400px]">
                    The occasional reading list, a new perspective, and books we
                    can&apos;t stop talking about. Never more noise.
                  </p>
                </div>
                <div className="lg:col-span-6">
                  {subscribed ? (
                    <div
                      className="flex items-center gap-3 bg-[#D6FC51] border-[1.5px] border-[#18181B] rounded-full px-6 py-4 text-[14px] font-bold"
                      style={{ boxShadow: '3px 4px 0px #18181B' }}
                    >
                      <Check className="w-5 h-5" />
                      <span>You&apos;re on the list. Look out for Issue 02 soon.</span>
                    </div>
                  ) : (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (!newsletterEmail.includes('@')) {
                          setNewsletterError('Please enter a valid email address.');
                          return;
                        }
                        setNewsletterError('');
                        setSubscribed(true);
                      }}
                    >
                      <div
                        className="flex items-center bg-white border-[1.5px] border-[#18181B] rounded-full p-1.5 pl-6"
                        style={{ boxShadow: '3px 4px 0px #18181B' }}
                      >
                        <input
                          type="email"
                          value={newsletterEmail}
                          onChange={(e) => setNewsletterEmail(e.target.value)}
                          placeholder="Your email address"
                          className="flex-1 text-[14px] bg-transparent outline-none min-w-0"
                        />
                        <button
                          type="submit"
                          className="inline-flex items-center gap-2 px-5 sm:px-6 py-3 rounded-full bg-[#5E2CED] text-white text-[13.5px] font-semibold hover:bg-[#4E1FD8] shrink-0 cursor-pointer"
                        >
                          <span>Count me in</span>
                          <ArrowRight className="w-4 h-4" />
                        </button>
                      </div>
                      {newsletterError && (
                        <p className="text-[12px] text-red-600 mt-2 pl-3">
                          {newsletterError}
                        </p>
                      )}
                    </form>
                  )}
                  <p className="text-[12px] text-[#71717A] mt-3 pl-2">
                    By subscribing, you agree to our Privacy policy. Unsubscribe anytime.
                  </p>
                </div>
              </div>
            </section>
          </>
        )}

        {/* ======================== 2. SIGN IN PAGE ======================== */}
        {page === 'signin' && (
          <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
              <div className="lg:col-span-5 space-y-6">
                <div>
                  <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-2">
                    YOUR NEXT CHAPTER STARTS HERE
                  </div>
                  <h1 className="text-[38px] sm:text-[44px] font-extrabold tracking-[-0.03em] leading-[1.05]">
                    {signInMode === 'signin'
                      ? 'Good to have you back.'
                      : 'Create your shelf.'}
                  </h1>
                  <p className="text-[15px] text-[#52525B] mt-3 leading-[1.6]">
                    Your shelves, your notes, your next great read. All right
                    where you left them.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setIsSignedIn(true);
                    showToast('Signed in as Alex');
                    navigateTo('shelf');
                  }}
                  className="w-full py-3 rounded-full bg-white border-[1.5px] border-[#18181B] text-[14px] font-semibold hover:bg-[#EDE9DF] transition-colors cursor-pointer"
                >
                  Continue with Google
                </button>

                <div className="flex items-center gap-3 text-[12px] text-[#71717A]">
                  <div className="flex-1 h-[1px] bg-[#E5E1D8]" />
                  <span>or sign in with your email</span>
                  <div className="flex-1 h-[1px] bg-[#E5E1D8]" />
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    setIsSignedIn(true);
                    showToast('Welcome back, Alex');
                    navigateTo('shelf');
                  }}
                  className="space-y-4"
                >
                  <div>
                    <label className="block text-[12px] font-semibold mb-1.5">
                      Email address
                    </label>
                    <input
                      type="email"
                      required
                      value={signInEmail}
                      onChange={(e) => setSignInEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="w-full px-4 py-3 rounded-[10px] bg-white border-[1.5px] border-[#18181B]/30 focus:border-[#5E2CED] text-[14px] outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-[12px] font-semibold mb-1.5">
                      Password
                    </label>
                    <input
                      type="password"
                      required
                      value={signInPassword}
                      onChange={(e) => setSignInPassword(e.target.value)}
                      placeholder="Enter your password"
                      className="w-full px-4 py-3 rounded-[10px] bg-white border-[1.5px] border-[#18181B]/30 focus:border-[#5E2CED] text-[14px] outline-none"
                    />
                  </div>

                  <div className="flex items-center justify-between text-[13px]">
                    <label className="inline-flex items-center gap-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={rememberMe}
                        onChange={(e) => setRememberMe(e.target.checked)}
                        className="accent-[#5E2CED]"
                      />
                      <span>Remember me</span>
                    </label>
                    <button
                      type="button"
                      onClick={() => showToast('Password reset link sent')}
                      className="text-[#5E2CED] font-medium hover:underline cursor-pointer"
                    >
                      Forgot password?
                    </button>
                  </div>

                  <button
                    type="submit"
                    className="w-full py-3.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] inline-flex items-center justify-center gap-2 hover:-translate-y-0.5 transition-transform cursor-pointer"
                    style={{ boxShadow: '3px 4px 0px #18181B' }}
                  >
                    <span>
                      {signInMode === 'signin' ? 'Sign in' : 'Create account'}
                    </span>
                    <ArrowUpRight className="w-4 h-4" />
                  </button>
                </form>

                <p className="text-[13px] text-center text-[#52525B]">
                  {signInMode === 'signin' ? 'New to Ketaby?' : 'Already have a shelf?'}{' '}
                  <button
                    type="button"
                    onClick={() =>
                      setSignInMode((m) => (m === 'signin' ? 'signup' : 'signin'))
                    }
                    className="text-[#5E2CED] font-semibold hover:underline cursor-pointer"
                  >
                    {signInMode === 'signin' ? 'Create an account' : 'Sign in'}
                  </button>
                </p>
              </div>

              <div className="lg:col-span-7">
                <div className="bg-[#C8BAFA] rounded-[28px] p-8 sm:p-12 flex flex-col justify-between min-h-[540px] relative overflow-hidden">
                  <div>
                    <h2 className="text-[32px] sm:text-[38px] font-extrabold tracking-[-0.025em] leading-[1.08] text-[#18181B] max-w-[340px]">
                      A shelf that feels like you.
                    </h2>
                    <p className="text-[14px] text-[#27272A] mt-2">
                      Thoughtfully human. Intelligently matched.
                    </p>
                  </div>

                  <div className="relative flex items-center justify-center my-8">
                    <div className="-rotate-[8deg] -mr-5 z-10">
                      <BookCover
                        titleLines={['The art', 'of', 'noticing']}
                        author="ELENA MARSH"
                        bgColor="#FF7349"
                        size="hero"
                      />
                    </div>
                    <div className="rotate-[6deg] z-20 translate-y-2">
                      <BookCover
                        titleLines={['A quieter', 'kind', 'of life']}
                        author="JAMES HOLLOWAY"
                        bgColor="#D6FC51"
                        size="hero"
                      />
                    </div>
                  </div>

                  <div className="space-y-3">
                    <div className="text-[10px] font-bold tracking-[0.08em] uppercase">
                      GOOD BOOKS. BETTER CONNECTIONS.
                    </div>
                    <p className="text-[13.5px] text-[#27272A]">
                      Save your favorites. Find your people. Let a good book surprise you.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* ======================== 3. MY SHELF / PROFILE PAGE ======================== */}
        {page === 'shelf' && (
          <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
              <div>
                <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-1.5">
                  YOUR OWN LITTLE LITERARY WORLD
                </div>
                <h1 className="text-[38px] sm:text-[44px] font-extrabold tracking-[-0.03em]">
                  Hello, Alex.
                </h1>
                <p className="text-[14px] text-[#52525B] mt-1">
                  A curious mind. A growing shelf. Member since March 2025.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShelfTab('Account settings')}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-[#18181B] bg-white text-[13px] font-semibold hover:bg-[#EDE9DF] cursor-pointer self-start sm:self-auto"
              >
                <span>Edit profile</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            </div>

            {/* 4 KPI Stat Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { val: '24', label: 'books read' },
                { val: '18', label: 'books rated' },
                { val: String(wishlist.length), label: 'saved for later' },
                { val: '12 / 20', label: 'yearly reading goal' },
              ].map((stat, idx) => (
                <div
                  key={idx}
                  className="bg-[#EBE3FC] rounded-[16px] p-5 sm:p-6 border border-[#18181B]/10"
                >
                  <div className="text-[28px] sm:text-[32px] font-extrabold tracking-tight">
                    {stat.val}
                  </div>
                  <div className="text-[13px] text-[#52525B] mt-1">{stat.label}</div>
                </div>
              ))}
            </div>

            {/* Profile Tabs */}
            <div className="flex flex-wrap items-center gap-2 border-b border-[#E5E1D8] pb-3">
              {['My books', 'Ratings & reviews', 'Reading preferences', 'Account settings'].map(
                (tab) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setShelfTab(tab)}
                    className={`px-4 py-2 rounded-full text-[13px] font-semibold transition-colors cursor-pointer ${
                      shelfTab === tab
                        ? 'bg-[#5E2CED] text-white'
                        : 'text-[#52525B] hover:bg-[#EDE9DF]'
                    }`}
                  >
                    {tab}
                  </button>
                )
              )}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
              {/* Left DNA Sidebar */}
              <div className="lg:col-span-4 space-y-5">
                <div className="bg-white rounded-[20px] border border-[#E5E1D8] p-6 space-y-5">
                  <h3 className="text-[16px] font-extrabold">Your reading DNA</h3>
                  <div>
                    <div className="text-[10px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-2">
                      FAVORITE GENRES
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {['Literary fiction', 'Personal growth', 'Memoir & essays'].map(
                        (g) => (
                          <span
                            key={g}
                            className="px-3 py-1 rounded-full bg-[#F7F5F0] text-[12px] font-medium"
                          >
                            {g}
                          </span>
                        )
                      )}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-2">
                      THE MOODS YOU LOVE
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {['Hopeful', 'Reflective', 'A little unexpected'].map((m) => (
                        <span
                          key={m}
                          className="px-3 py-1 rounded-full bg-[#EBE3FC] text-[#5E2CED] text-[12px] font-medium"
                        >
                          {m}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-2">
                      YOUR PREFERENCES
                    </div>
                    <div className="space-y-1.5 text-[13px]">
                      <div className="flex justify-between">
                        <span className="text-[#71717A]">Language</span>
                        <span className="font-semibold">English</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#71717A]">Format</span>
                        <span className="font-semibold">Paperback</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#71717A]">Pace</span>
                        <span className="font-semibold">Unhurried</span>
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShelfTab('Reading preferences')}
                    className="inline-flex items-center gap-1 text-[13px] font-semibold text-[#5E2CED] hover:underline cursor-pointer"
                  >
                    <span>Update preferences</span>
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="bg-[#D6FC51] rounded-[20px] border border-[#18181B]/15 p-6 space-y-2">
                  <div className="flex items-center gap-1.5 font-extrabold text-[15px]">
                    <Sparkles className="w-4 h-4" />
                    <span>Better with every book</span>
                  </div>
                  <p className="text-[13px] text-[#18181B]/85 leading-[1.5]">
                    Your ratings help your AI concierge find stories that feel like
                    you.
                  </p>
                </div>
              </div>

              {/* Right Main Shelf */}
              <div className="lg:col-span-8 space-y-8">
                <div>
                  <h2 className="text-[22px] font-extrabold mb-3">
                    The books that stayed with you.
                  </h2>
                  <div className="flex items-center gap-5 text-[13px] font-semibold border-b border-[#E5E1D8] pb-2.5 mb-6">
                    {[
                      { id: 'Read', label: 'Read (24)' },
                      { id: 'Currently reading', label: 'Currently reading (2)' },
                      { id: 'Want to read', label: `Want to read (${wishlist.length})` },
                    ].map((st) => (
                      <button
                        key={st.id}
                        type="button"
                        onClick={() => setShelfSubTab(st.id)}
                        className={`cursor-pointer pb-1 ${
                          shelfSubTab === st.id
                            ? 'text-[#5E2CED] border-b-2 border-[#5E2CED]'
                            : 'text-[#71717A]'
                        }`}
                      >
                        {st.label}
                      </button>
                    ))}
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
                    {(shelfSubTab === 'Want to read'
                      ? BOOKS.filter((b) => wishlist.includes(b.id))
                      : BOOKS.slice(0, 3)
                    ).map((book) => (
                      <div
                        key={book.id}
                        onClick={() => navigateTo('book', book.id)}
                        className="cursor-pointer group"
                      >
                        <div
                          className="rounded-[16px] p-5 flex items-center justify-center mb-3 group-hover:-translate-y-1 transition-transform"
                          style={{ backgroundColor: book.cardBg }}
                        >
                          <BookCover
                            titleLines={book.coverTitle}
                            author={book.author}
                            bgColor={book.coverBg}
                          />
                        </div>
                        <div className="text-[10px] font-bold uppercase text-[#5E2CED]">
                          {book.category}
                        </div>
                        <div className="font-bold text-[15px] mt-0.5">
                          {book.title}
                        </div>
                        <div className="text-[12.5px] text-[#71717A]">
                          {book.author}
                        </div>
                        <div className="flex items-center gap-0.5 mt-1.5 text-[#5E2CED]">
                          {Array.from({ length: 5 }).map((_, i) => (
                            <Star key={i} className="w-3.5 h-3.5 fill-[#5E2CED]" />
                          ))}
                        </div>
                        <div className="text-[11px] text-[#71717A] mt-1">
                          Finished {book.finishedDate}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Latest Reading Note */}
                <div className="bg-white rounded-[20px] border border-[#E5E1D8] p-6 space-y-3">
                  <div className="text-[15px] font-extrabold">
                    Your latest reading note
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
                    <span className="font-bold text-[#5E2CED]">
                      The art of noticing
                    </span>
                    <span className="text-[#5E2CED]">★★★★★</span>
                    <span className="text-[#71717A]">12 May 2026</span>
                  </div>
                  <p className="text-[14px] italic text-[#3F3F46]">
                    &ldquo;A lovely reminder to slow down. I found myself noticing
                    the little things long after the last page.&rdquo;
                  </p>
                  <div className="flex items-center gap-5 pt-1 text-[12.5px] font-semibold text-[#5E2CED]">
                    <button
                      type="button"
                      onClick={() => setReviewModalOpen(true)}
                      className="hover:underline cursor-pointer"
                    >
                      Edit review ↗
                    </button>
                    <button
                      type="button"
                      onClick={() => navigateTo('book', 'art-of-noticing')}
                      className="hover:underline cursor-pointer"
                    >
                      View all 18 ratings ↗
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* ======================== 4. BOOK DETAIL PAGE ======================== */}
        {page === 'book' && (
          <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-8 md:py-12 space-y-12">
            {/* Breadcrumb */}
            <div className="flex items-center gap-2 text-[12.5px] text-[#71717A]">
              <button
                type="button"
                onClick={() => navigateTo('discover')}
                className="hover:text-[#5E2CED] cursor-pointer"
              >
                Discover
              </button>
              <span>/</span>
              <span>{activeBook.genre}</span>
              <span>/</span>
              <span className="text-[#18181B] font-medium">{activeBook.title}</span>
            </div>

            {/* Hero Split */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
              <div className="lg:col-span-5">
                <div
                  className="rounded-[24px] p-10 sm:p-12 flex flex-col items-center justify-center gap-6"
                  style={{ backgroundColor: activeBook.cardBg }}
                >
                  <BookCover
                    titleLines={activeBook.coverTitle}
                    author={activeBook.author}
                    bgColor={activeBook.coverBg}
                    size="lg"
                  />
                  <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
                    {activeBook.category}
                  </div>
                </div>
              </div>

              <div className="lg:col-span-7 space-y-5">
                <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
                  {activeBook.genre.toUpperCase()} · THE KETABY EDIT
                </div>
                <h1 className="text-[38px] sm:text-[46px] font-extrabold tracking-[-0.03em] leading-[1.06]">
                  {activeBook.title}
                </h1>
                <div className="text-[15px] text-[#52525B]">
                  by <span className="font-semibold text-[#18181B]">{activeBook.author}</span>
                </div>
                <div className="flex items-center gap-2 text-[13.5px]">
                  <div className="flex text-[#5E2CED]">
                    {Array.from({ length: 5 }).map((_, i) => (
                      <Star key={i} className="w-4 h-4 fill-[#5E2CED]" />
                    ))}
                  </div>
                  <span className="font-bold">{activeBook.rating}</span>
                  <span className="text-[#71717A]">
                    · {activeBook.reviewCount} reader reviews
                  </span>
                </div>

                <p className="text-[15.5px] leading-[1.65] text-[#3F3F46] max-w-[540px]">
                  {activeBook.description}
                </p>

                <div className="grid grid-cols-3 gap-4 py-4 border-y border-[#E5E1D8] max-w-[460px]">
                  <div>
                    <div className="text-[10px] font-bold uppercase text-[#71717A]">
                      LANGUAGE
                    </div>
                    <div className="text-[14px] font-semibold mt-0.5">
                      {activeBook.language}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold uppercase text-[#71717A]">
                      FORMAT
                    </div>
                    <div className="text-[14px] font-semibold mt-0.5">
                      {activeBook.format}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold uppercase text-[#71717A]">
                      LENGTH
                    </div>
                    <div className="text-[14px] font-semibold mt-0.5">
                      {activeBook.pages} pages
                    </div>
                  </div>
                </div>

                <div className="text-[28px] font-extrabold">
                  ${activeBook.price.toFixed(2)}
                </div>

                <div className="flex flex-wrap items-center gap-4">
                  <div className="inline-flex items-center border-[1.5px] border-[#18181B] rounded-full bg-white px-2 py-1.5">
                    <button
                      type="button"
                      onClick={() => setDetailQty((q) => Math.max(1, q - 1))}
                      className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-[#EDE9DF] cursor-pointer"
                    >
                      <Minus className="w-3.5 h-3.5" />
                    </button>
                    <span className="w-8 text-center font-bold text-[14px]">
                      {detailQty}
                    </span>
                    <button
                      type="button"
                      onClick={() => setDetailQty((q) => q + 1)}
                      className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-[#EDE9DF] cursor-pointer"
                    >
                      <Plus className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <button
                    type="button"
                    onClick={() => addToBag(activeBook.id, detailQty)}
                    className="flex-1 sm:flex-initial px-8 py-3.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] inline-flex items-center justify-center gap-2 hover:-translate-y-0.5 transition-transform cursor-pointer"
                    style={{ boxShadow: '3px 4px 0px #18181B' }}
                  >
                    <span>Add to bag</span>
                    <ArrowUpRight className="w-4 h-4" />
                  </button>
                </div>

                <button
                  type="button"
                  onClick={(e) => toggleWishlist(activeBook.id, e)}
                  className="inline-flex items-center gap-2 text-[13.5px] font-semibold text-[#18181B] hover:text-[#5E2CED] cursor-pointer"
                >
                  <Heart
                    className={`w-4 h-4 ${
                      wishlist.includes(activeBook.id)
                        ? 'fill-[#FF7349] text-[#FF7349]'
                        : ''
                    }`}
                  />
                  <span>
                    {wishlist.includes(activeBook.id)
                      ? 'Saved to my shelf'
                      : 'Save to my shelf'}
                  </span>
                </button>

                <div className="text-[12px] text-[#71717A] space-y-0.5 pt-1">
                  <div>In stock · Ships in 1–2 business days</div>
                  <div>Free delivery on orders over $40.</div>
                </div>
              </div>
            </div>

            {/* Acid Lime Match Banner */}
            <div className="bg-[#D6FC51] rounded-[20px] p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-4 border border-[#18181B]/10">
              <div className="font-extrabold text-[18px] leading-snug">
                ✦ A little intelligence.
                <br />A very good match.
              </div>
              <p className="text-[14px] text-[#18181B]/85 max-w-[520px]">
                For readers who love reflective stories, fresh perspectives, and a
                slower pace. Your next small shift in the way you see the world.
              </p>
            </div>

            {/* Closer Look + About Author */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
              <div className="lg:col-span-7 space-y-3">
                <h2 className="text-[22px] font-extrabold">A closer look.</h2>
                <p className="text-[15px] leading-[1.65] text-[#3F3F46]">
                  {activeBook.closerLook}
                </p>
                <div className="text-[12px] text-[#71717A] pt-2">
                  <div>{activeBook.publisher}</div>
                  <div>{activeBook.isbn}</div>
                </div>
              </div>

              <div className="lg:col-span-5 bg-white rounded-[20px] border border-[#E5E1D8] p-6 space-y-3">
                <h3 className="text-[16px] font-extrabold">
                  About {activeBook.author}
                </h3>
                <p className="text-[14px] leading-[1.6] text-[#52525B]">
                  {activeBook.authorBio}
                </p>
                <button
                  type="button"
                  onClick={() => {
                    setSearchQuery(activeBook.author);
                    navigateTo('discover');
                  }}
                  className="inline-flex items-center gap-1 text-[13px] font-semibold text-[#5E2CED] hover:underline cursor-pointer"
                >
                  <span>Explore all books by {activeBook.author.split(' ')[0]}</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            {/* Reader Reviews */}
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <h2 className="text-[24px] font-extrabold">
                  A conversation between readers.
                </h2>
                <button
                  type="button"
                  onClick={() => setReviewModalOpen(true)}
                  className="px-5 py-2.5 rounded-full bg-[#5E2CED] text-white text-[13px] font-semibold border-[1.5px] border-[#18181B] inline-flex items-center gap-1.5 cursor-pointer"
                  style={{ boxShadow: '2px 3px 0px #18181B' }}
                >
                  <span>Write a review</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
                {reviews.map((rev) => (
                  <div
                    key={rev.id}
                    className="bg-white rounded-[18px] border border-[#E5E1D8] p-6 flex flex-col justify-between gap-4"
                  >
                    <div className="space-y-3">
                      <div className="flex text-[#5E2CED]">
                        {Array.from({ length: rev.rating }).map((_, i) => (
                          <Star key={i} className="w-3.5 h-3.5 fill-[#5E2CED]" />
                        ))}
                      </div>
                      <p className="text-[13.5px] leading-[1.6] text-[#3F3F46]">
                        {rev.quote}
                      </p>
                    </div>
                    <div className="text-[12px] text-[#71717A]">
                      {rev.author} · {rev.badge}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Stay on this shelf */}
            <div className="space-y-5">
              <div>
                <h2 className="text-[24px] font-extrabold">Stay on this shelf.</h2>
                <p className="text-[14px] text-[#52525B]">
                  More by {activeBook.author}, plus reflective reads from the same
                  shelf.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
                {BOOKS.filter((b) => b.id !== activeBook.id)
                  .slice(0, 4)
                  .map((book) => (
                    <div
                      key={book.id}
                      onClick={() => navigateTo('book', book.id)}
                      className="group cursor-pointer"
                    >
                      <div
                        className="rounded-[18px] p-6 flex items-center justify-center mb-3 group-hover:-translate-y-1 transition-transform"
                        style={{ backgroundColor: book.cardBg }}
                      >
                        <BookCover
                          titleLines={book.coverTitle}
                          author={book.author}
                          bgColor={book.coverBg}
                        />
                      </div>
                      <div className="text-[10px] font-bold uppercase text-[#5E2CED]">
                        {book.category}
                      </div>
                      <div className="font-bold text-[15px] mt-0.5">
                        {book.title}
                      </div>
                      <div className="flex justify-between text-[13.5px] mt-0.5">
                        <span className="text-[#71717A]">{book.author}</span>
                        <span className="font-bold">${book.price.toFixed(2)}</span>
                      </div>
                    </div>
                  ))}
              </div>
            </div>
          </section>
        )}

        {/* ======================== 5. SHOPPING BAG PAGE ======================== */}
        {page === 'bag' && (
          <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
            <div>
              <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-2">
                GOOD CHOICES, ALL TOGETHER
              </div>
              <h1 className="text-[36px] sm:text-[42px] font-extrabold tracking-[-0.03em]">
                Your next chapter, in the bag.
              </h1>
              <p className="text-[14.5px] text-[#52525B] mt-1">
                {totalBagCount} {totalBagCount === 1 ? 'book' : 'books'}. A little
                something to look forward to.
              </p>
            </div>

            {bag.length === 0 ? (
              <div className="bg-white rounded-[24px] border border-[#E5E1D8] p-14 text-center space-y-4">
                <BookOpen className="w-10 h-10 mx-auto text-[#5E2CED]" />
                <h2 className="text-[22px] font-extrabold">Your bag is empty</h2>
                <p className="text-[14px] text-[#52525B]">
                  Explore our curated shelves to find your next read.
                </p>
                <button
                  type="button"
                  onClick={() => navigateTo('discover')}
                  className="px-6 py-3 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] cursor-pointer"
                  style={{ boxShadow: '3px 4px 0px #18181B' }}
                >
                  Explore the shelves
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
                <div className="lg:col-span-8 space-y-5">
                  {subtotal >= 40 && (
                    <div className="bg-[#D6FC51] rounded-[16px] p-5 border border-[#18181B]/10">
                      <div className="font-extrabold text-[15px]">
                        A good read. Free delivery.
                      </div>
                      <div className="text-[13px] text-[#18181B]/80">
                        Your order qualifies for free standard shipping.
                      </div>
                    </div>
                  )}

                  <div className="space-y-4">
                    {bag.map((item) => {
                      const book = BOOKS.find((b) => b.id === item.id);
                      if (!book) return null;
                      return (
                        <div
                          key={book.id}
                          className="bg-white rounded-[18px] border border-[#E5E1D8] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-5"
                        >
                          <div className="flex items-start gap-4">
                            <div
                              onClick={() => navigateTo('book', book.id)}
                              className="cursor-pointer"
                            >
                              <BookCover
                                titleLines={book.coverTitle}
                                author={book.author}
                                bgColor={book.coverBg}
                                size="sm"
                              />
                            </div>
                            <div className="space-y-1.5">
                              <h3
                                onClick={() => navigateTo('book', book.id)}
                                className="font-extrabold text-[16px] hover:text-[#5E2CED] cursor-pointer"
                              >
                                {book.title}
                              </h3>
                              <div className="text-[12.5px] text-[#71717A]">
                                {book.author} · {book.format} · {book.language}
                              </div>
                              <div className="text-[11.5px] font-semibold text-emerald-700">
                                In stock
                              </div>
                              <div className="flex items-center gap-4 pt-1">
                                <div className="inline-flex items-center border border-[#E5E1D8] rounded-full px-2 py-0.5 text-[13px]">
                                  <button
                                    type="button"
                                    onClick={() => updateBagQty(book.id, -1)}
                                    className="p-1 cursor-pointer"
                                  >
                                    <Minus className="w-3 h-3" />
                                  </button>
                                  <span className="w-6 text-center font-semibold">
                                    {item.qty}
                                  </span>
                                  <button
                                    type="button"
                                    onClick={() => updateBagQty(book.id, 1)}
                                    className="p-1 cursor-pointer"
                                  >
                                    <Plus className="w-3 h-3" />
                                  </button>
                                </div>
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    toggleWishlist(book.id, e);
                                    removeFromBag(book.id);
                                  }}
                                  className="text-[12px] text-[#71717A] hover:text-[#18181B] cursor-pointer"
                                >
                                  Save for later
                                </button>
                                <button
                                  type="button"
                                  onClick={() => removeFromBag(book.id)}
                                  className="text-[12px] text-[#71717A] hover:text-red-600 cursor-pointer"
                                >
                                  Remove
                                </button>
                              </div>
                            </div>
                          </div>

                          <div className="text-[18px] font-extrabold self-end sm:self-center">
                            ${(book.price * item.qty).toFixed(2)}
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  <button
                    type="button"
                    onClick={() => navigateTo('discover')}
                    className="inline-flex items-center gap-1.5 text-[13.5px] font-semibold text-[#5E2CED] hover:underline cursor-pointer"
                  >
                    <ArrowLeft className="w-4 h-4" />
                    <span>Keep exploring the shelves</span>
                  </button>

                  <div className="bg-white rounded-[16px] border border-[#E5E1D8] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="font-bold text-[14.5px]">
                      A book is a lovely way to say something.
                    </div>
                    <label className="inline-flex items-center gap-2 text-[12.5px] text-[#52525B] cursor-pointer">
                      <input
                        type="checkbox"
                        checked={isGiftOrder}
                        onChange={(e) => setIsGiftOrder(e.target.checked)}
                        className="accent-[#5E2CED]"
                      />
                      <span>This order is a gift · Add a note at checkout</span>
                    </label>
                  </div>
                </div>

                {/* Right Summary */}
                <div className="lg:col-span-4 bg-[#EBE3FC] rounded-[22px] p-6 sm:p-7 space-y-5 border border-[#18181B]/10">
                  <h2 className="text-[20px] font-extrabold">The happy total.</h2>
                  <div className="space-y-2.5 text-[14px]">
                    <div className="flex justify-between">
                      <span className="text-[#52525B]">
                        Subtotal ({totalBagCount} books)
                      </span>
                      <span className="font-bold">${subtotal.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-[#52525B]">Standard delivery</span>
                      <span className="font-bold text-emerald-700">Free</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-[#52525B]">Estimated tax</span>
                      <span className="font-bold">${estimatedTax.toFixed(2)}</span>
                    </div>
                    {promoApplied && (
                      <div className="flex justify-between text-[#5E2CED]">
                        <span>Promo (FOLIO10)</span>
                        <span className="font-bold">-${discount.toFixed(2)}</span>
                      </div>
                    )}
                  </div>

                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      if (promoCode.trim()) {
                        setPromoApplied(true);
                        showToast('10% reader discount applied');
                      }
                    }}
                    className="flex items-center bg-white rounded-full border border-[#18181B]/20 px-4 py-2"
                  >
                    <input
                      type="text"
                      value={promoCode}
                      onChange={(e) => setPromoCode(e.target.value)}
                      placeholder="Promo code"
                      className="flex-1 text-[13px] bg-transparent outline-none min-w-0"
                    />
                    <button
                      type="submit"
                      className="text-[12.5px] font-bold text-[#5E2CED] cursor-pointer"
                    >
                      Apply
                    </button>
                  </form>

                  <div className="pt-3 border-t border-[#18181B]/15 flex justify-between items-baseline">
                    <span className="text-[16px] font-extrabold">Total</span>
                    <span className="text-[22px] font-extrabold">
                      ${grandTotal.toFixed(2)}
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={() => navigateTo('checkout')}
                    className="w-full py-3.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] inline-flex items-center justify-center gap-2 hover:-translate-y-0.5 transition-transform cursor-pointer"
                    style={{ boxShadow: '3px 4px 0px #18181B' }}
                  >
                    <span>Continue to checkout</span>
                    <ArrowUpRight className="w-4 h-4" />
                  </button>

                  <div className="text-[11px] text-center text-[#52525B] space-y-0.5">
                    <div>Secure checkout · Easy returns</div>
                    <div>Every order supports independent discovery</div>
                  </div>
                </div>
              </div>
            )}
          </section>
        )}

        {/* ======================== 6. DISCOVER / SEARCH PAGE ======================== */}
        {page === 'discover' && (
          <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
            <div>
              <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-2">
                A SHELF FOR EVERY KIND OF CURIOSITY
              </div>
              <h1 className="text-[36px] sm:text-[44px] font-extrabold tracking-[-0.03em] leading-[1.08]">
                Good stories,
                <br />
                just a search away.
              </h1>
            </div>

            {/* Search Pill */}
            <form
              onSubmit={(e) => e.preventDefault()}
              className="flex items-center bg-white border-[1.5px] border-[#18181B] rounded-full p-1.5 pl-6"
              style={{ boxShadow: '3px 4px 0px #18181B' }}
            >
              <Search className="w-4 h-4 text-[#71717A] mr-3 shrink-0" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search by title, author, or mood..."
                className="flex-1 text-[14.5px] bg-transparent outline-none min-w-0"
              />
              <button
                type="submit"
                className="px-6 py-2.5 rounded-full bg-[#5E2CED] text-white text-[13.5px] font-semibold inline-flex items-center gap-1.5 cursor-pointer"
              >
                <span>Search</span>
                <ArrowUpRight className="w-4 h-4" />
              </button>
            </form>

            {/* Acid Lime Banner */}
            <div className="bg-[#D6FC51] rounded-[16px] px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2 border border-[#18181B]/10">
              <div className="font-extrabold text-[14px]">
                ✦ A little more thoughtful.
              </div>
              <div className="text-[13px] text-[#18181B]/80">
                Stories and ideas for slowing down, looking closer, and finding a
                fresh perspective.
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
              {/* Left Filters */}
              <aside className="lg:col-span-3 space-y-6 bg-white/60 rounded-[18px] p-5 border border-[#E5E1D8]">
                <div className="flex items-center justify-between">
                  <h2 className="text-[15px] font-extrabold">Refine your shelf</h2>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedGenres([]);
                      setSelectedLanguages([]);
                      setSelectedFormats([]);
                      setMinRating(0);
                      setSearchQuery('Reflective reads');
                    }}
                    className="text-[12px] text-[#5E2CED] font-semibold hover:underline cursor-pointer"
                  >
                    Clear all
                  </button>
                </div>

                <div>
                  <div className="text-[10px] font-bold uppercase tracking-[0.08em] text-[#5E2CED] mb-2">
                    GENRE
                  </div>
                  <div className="space-y-2 text-[13px]">
                    {[
                      'Personal growth',
                      'Literary fiction',
                      'Memoir & essays',
                      'Philosophy',
                    ].map((g) => (
                      <label
                        key={g}
                        className="flex items-center gap-2 cursor-pointer"
                      >
                        <input
                          type="checkbox"
                          checked={selectedGenres.includes(g)}
                          onChange={() => toggleFilter(setSelectedGenres, g)}
                          className="accent-[#5E2CED]"
                        />
                        <span>{g}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="text-[10px] font-bold uppercase tracking-[0.08em] text-[#5E2CED] mb-2">
                    LANGUAGE
                  </div>
                  <div className="space-y-2 text-[13px]">
                    {['English', 'Arabic', 'French'].map((lang) => (
                      <label
                        key={lang}
                        className="flex items-center gap-2 cursor-pointer"
                      >
                        <input
                          type="checkbox"
                          checked={selectedLanguages.includes(lang)}
                          onChange={() => toggleFilter(setSelectedLanguages, lang)}
                          className="accent-[#5E2CED]"
                        />
                        <span>{lang}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="text-[10px] font-bold uppercase tracking-[0.08em] text-[#5E2CED] mb-2">
                    FORMAT
                  </div>
                  <div className="space-y-2 text-[13px]">
                    {['Hardcover', 'Paperback', 'Audio book'].map((fmt) => (
                      <label
                        key={fmt}
                        className="flex items-center gap-2 cursor-pointer"
                      >
                        <input
                          type="checkbox"
                          checked={selectedFormats.includes(fmt)}
                          onChange={() => toggleFilter(setSelectedFormats, fmt)}
                          className="accent-[#5E2CED]"
                        />
                        <span>{fmt}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="text-[10px] font-bold uppercase tracking-[0.08em] text-[#5E2CED] mb-2">
                    READER RATING
                  </div>
                  <div className="space-y-2 text-[13px]">
                    {[
                      { label: '4 stars & above', val: 4 },
                      { label: '3 stars & above', val: 3 },
                    ].map((r) => (
                      <label
                        key={r.val}
                        className="flex items-center gap-2 cursor-pointer"
                      >
                        <input
                          type="radio"
                          name="rating"
                          checked={minRating === r.val}
                          onChange={() => setMinRating(r.val)}
                          className="accent-[#5E2CED]"
                        />
                        <span>{r.label}</span>
                      </label>
                    ))}
                  </div>
                </div>
              </aside>

              {/* Right Results */}
              <div className="lg:col-span-9 space-y-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="text-[14px] font-bold">
                    {filteredDiscoverBooks.length} thoughtful finds for &ldquo;
                    {searchQuery || 'All books'}&rdquo;
                  </div>
                  <div className="inline-flex items-center gap-2 text-[13px]">
                    <span className="text-[#71717A]">Sort:</span>
                    <select
                      value={sortBy}
                      onChange={(e) => setSortBy(e.target.value)}
                      className="bg-transparent font-semibold outline-none cursor-pointer"
                    >
                      <option value="best">Best match</option>
                      <option value="rating">Highest rated</option>
                      <option value="price-asc">Price: Low to high</option>
                      <option value="price-desc">Price: High to low</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
                  {filteredDiscoverBooks.map((book) => {
                    const isWished = wishlist.includes(book.id);
                    return (
                      <div
                        key={book.id}
                        onClick={() => navigateTo('book', book.id)}
                        className="group cursor-pointer flex flex-col"
                      >
                        <div
                          className="relative rounded-[18px] p-6 flex items-center justify-center mb-3 group-hover:-translate-y-1 transition-transform"
                          style={{ backgroundColor: book.cardBg }}
                        >
                          <button
                            type="button"
                            onClick={(e) => toggleWishlist(book.id, e)}
                            className="absolute top-3 right-3 w-8 h-8 rounded-full bg-white border border-[#18181B] flex items-center justify-center cursor-pointer"
                          >
                            <Heart
                              className={`w-4 h-4 ${
                                isWished
                                  ? 'fill-[#FF7349] text-[#FF7349]'
                                  : 'text-[#18181B]'
                              }`}
                            />
                          </button>
                          <BookCover
                            titleLines={book.coverTitle}
                            author={book.author}
                            bgColor={book.coverBg}
                          />
                        </div>
                        <div className="text-[10px] font-bold uppercase text-[#5E2CED]">
                          {book.category}
                        </div>
                        <h3 className="font-bold text-[16px] mt-0.5 group-hover:text-[#5E2CED]">
                          {book.title}
                        </h3>
                        <div className="flex justify-between text-[13.5px] mt-0.5">
                          <span className="text-[#71717A]">{book.author}</span>
                          <span className="font-bold">${book.price.toFixed(2)}</span>
                        </div>
                        <div className="text-[11.5px] text-[#71717A] mt-1 flex items-center gap-1">
                          <Star className="w-3 h-3 fill-[#5E2CED] text-[#5E2CED]" />
                          <span>
                            {book.rating} · {book.format}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Bottom Concierge Callout */}
                <div className="bg-[#5E2CED] text-white rounded-[20px] p-6 sm:p-7 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="font-extrabold text-[18px]">
                    Not quite your kind of book?
                  </div>
                  <button
                    type="button"
                    onClick={() => navigateTo('concierge')}
                    className="inline-flex items-center gap-1.5 text-[13.5px] font-bold text-[#D6FC51] hover:underline cursor-pointer"
                  >
                    <span>
                      Tell your AI concierge what you&apos;re in the mood for.
                    </span>
                    <ArrowUpRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* ======================== 7. CHECKOUT PAGE ======================== */}
        {page === 'checkout' && (
          <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
            <div className="flex items-center gap-2 text-[12px] text-[#71717A]">
              <button
                type="button"
                onClick={() => navigateTo('bag')}
                className="hover:text-[#5E2CED] cursor-pointer"
              >
                Your bag
              </button>
              <span>›</span>
              <span className="text-[#18181B] font-semibold">Billing &amp; payment</span>
              <span>›</span>
              <span>A new chapter</span>
            </div>

            <div>
              <h1 className="text-[36px] sm:text-[42px] font-extrabold tracking-[-0.03em]">
                Almost on your bookshelf.
              </h1>
              <p className="text-[14.5px] text-[#52525B] mt-1">
                A few details, then we&apos;ll take it from here.
              </p>
            </div>

            {orderPlaced ? (
              <div
                className="bg-[#D6FC51] rounded-[24px] border-[1.5px] border-[#18181B] p-10 text-center space-y-4 max-w-[600px]"
                style={{ boxShadow: '5px 6px 0px #18181B' }}
              >
                <div className="w-12 h-12 rounded-full bg-[#18181B] text-[#D6FC51] flex items-center justify-center mx-auto">
                  <Check className="w-6 h-6" />
                </div>
                <h2 className="text-[28px] font-extrabold">
                  Your parcel is on its way.
                </h2>
                <p className="text-[14.5px] text-[#18181B]/80">
                  We&apos;ve sent an order confirmation to {checkoutEmail}. Happy
                  reading!
                </p>
                <button
                  type="button"
                  onClick={() => {
                    setOrderPlaced(false);
                    navigateTo('home');
                  }}
                  className="px-6 py-3 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] cursor-pointer"
                >
                  Return home
                </button>
              </div>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setBag([]);
                  setOrderPlaced(true);
                }}
                className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start"
              >
                {/* Left Form */}
                <div className="lg:col-span-7 space-y-8">
                  <div className="space-y-3">
                    <h2 className="text-[16px] font-extrabold">01 Your details</h2>
                    <div>
                      <label className="block text-[12px] font-semibold mb-1">
                        Email address
                      </label>
                      <input
                        type="email"
                        required
                        value={checkoutEmail}
                        onChange={(e) => setCheckoutEmail(e.target.value)}
                        className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none focus:border-[#5E2CED]"
                      />
                      <p className="text-[11.5px] text-[#71717A] mt-1">
                        We&apos;ll send your order confirmation and delivery updates here.
                      </p>
                    </div>
                  </div>

                  <div className="space-y-4">
                    <h2 className="text-[16px] font-extrabold">02 Billing address</h2>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <label className="block text-[12px] font-semibold mb-1">
                          First name
                        </label>
                        <input
                          type="text"
                          required
                          value={firstName}
                          onChange={(e) => setFirstName(e.target.value)}
                          className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[12px] font-semibold mb-1">
                          Last name
                        </label>
                        <input
                          type="text"
                          required
                          value={lastName}
                          onChange={(e) => setLastName(e.target.value)}
                          className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-[12px] font-semibold mb-1">
                        Street address
                      </label>
                      <input
                        type="text"
                        required
                        value={street}
                        onChange={(e) => setStreet(e.target.value)}
                        placeholder="Street and house number"
                        className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                      />
                    </div>

                    <div>
                      <label className="block text-[12px] font-semibold mb-1">
                        Apartment, suite, etc. (optional)
                      </label>
                      <input
                        type="text"
                        value={apt}
                        onChange={(e) => setApt(e.target.value)}
                        placeholder="Apartment, suite, floor"
                        className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                      />
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <label className="block text-[12px] font-semibold mb-1">
                          City
                        </label>
                        <input
                          type="text"
                          required
                          value={city}
                          onChange={(e) => setCity(e.target.value)}
                          placeholder="City"
                          className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[12px] font-semibold mb-1">
                          ZIP / postal code
                        </label>
                        <input
                          type="text"
                          required
                          value={zip}
                          onChange={(e) => setZip(e.target.value)}
                          placeholder="ZIP / postal code"
                          className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <label className="block text-[12px] font-semibold mb-1">
                          State / region
                        </label>
                        <input
                          type="text"
                          value={stateRegion}
                          onChange={(e) => setStateRegion(e.target.value)}
                          placeholder="Select state"
                          className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[12px] font-semibold mb-1">
                          Country
                        </label>
                        <select
                          value={country}
                          onChange={(e) => setCountry(e.target.value)}
                          className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                        >
                          <option>United States</option>
                          <option>United Kingdom</option>
                          <option>Canada</option>
                          <option>Egypt</option>
                        </select>
                      </div>
                    </div>

                    <div>
                      <label className="block text-[12px] font-semibold mb-1">
                        Phone number (optional)
                      </label>
                      <input
                        type="tel"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="For delivery updates"
                        className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                      />
                    </div>

                    <button
                      type="button"
                      onClick={() => setSameAsBilling((s) => !s)}
                      className="w-full text-left bg-[#D6FC51] rounded-[12px] px-4 py-3 border border-[#18181B]/15 cursor-pointer"
                    >
                      <div className="text-[13px] font-bold">
                        Delivery address is the same as billing address
                      </div>
                      <div className="text-[11px] text-[#18181B]/75">
                        {sameAsBilling
                          ? 'Selected · Use a different delivery address ↗'
                          : 'Using a separate delivery address'}
                      </div>
                    </button>
                  </div>

                  <div className="space-y-4">
                    <h2 className="text-[16px] font-extrabold">03 Payment method</h2>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <button
                        type="button"
                        onClick={() => setPaymentMethod('card')}
                        className={`p-4 rounded-[12px] text-left border-[1.5px] cursor-pointer ${
                          paymentMethod === 'card'
                            ? 'bg-[#EBE3FC] border-[#5E2CED]'
                            : 'bg-white border-[#E5E1D8]'
                        }`}
                      >
                        <div className="text-[13.5px] font-bold">
                          Credit / debit card
                        </div>
                        <div className="text-[11px] text-[#52525B]">
                          Selected · Visa, Mastercard, Amex
                        </div>
                      </button>
                      <button
                        type="button"
                        onClick={() => setPaymentMethod('paypal')}
                        className={`p-4 rounded-[12px] text-left border-[1.5px] cursor-pointer ${
                          paymentMethod === 'paypal'
                            ? 'bg-[#EBE3FC] border-[#5E2CED]'
                            : 'bg-white border-[#E5E1D8]'
                        }`}
                      >
                        <div className="text-[13.5px] font-bold">PayPal</div>
                        <div className="text-[11px] text-[#52525B]">
                          Pay with your PayPal account
                        </div>
                      </button>
                    </div>

                    {paymentMethod === 'card' && (
                      <div className="space-y-3">
                        <div>
                          <label className="block text-[12px] font-semibold mb-1">
                            Name on card
                          </label>
                          <input
                            type="text"
                            required
                            placeholder="Name as shown on your card"
                            className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                          />
                        </div>
                        <div>
                          <label className="block text-[12px] font-semibold mb-1">
                            Card number
                          </label>
                          <input
                            type="text"
                            required
                            placeholder="1234 5678 9012 3456"
                            className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                          />
                        </div>
                        <div className="grid grid-cols-2 gap-4">
                          <div>
                            <label className="block text-[12px] font-semibold mb-1">
                              Expiry date
                            </label>
                            <input
                              type="text"
                              required
                              placeholder="MM / YY"
                              className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                            />
                          </div>
                          <div>
                            <label className="block text-[12px] font-semibold mb-1">
                              Security code
                            </label>
                            <input
                              type="text"
                              required
                              placeholder="CVC"
                              className="w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
                            />
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5 text-[11px] text-[#71717A]">
                          <Lock className="w-3 h-3" />
                          <span>
                            Your payment details are encrypted and securely processed.
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                </div>

                {/* Right Order Summary */}
                <div className="lg:col-span-5 space-y-4">
                  <div className="bg-[#EBE3FC] rounded-[22px] p-6 sm:p-7 space-y-5 border border-[#18181B]/10">
                    <h2 className="text-[19px] font-extrabold">
                      Your next great reads.
                    </h2>
                    <div className="space-y-3 divide-y divide-[#18181B]/10">
                      {bag.map((item) => {
                        const book = BOOKS.find((b) => b.id === item.id);
                        if (!book) return null;
                        return (
                          <div
                            key={book.id}
                            className="pt-3 first:pt-0 flex items-center justify-between gap-3"
                          >
                            <div className="flex items-center gap-3">
                              <BookCover
                                titleLines={book.coverTitle}
                                author={book.author}
                                bgColor={book.coverBg}
                                size="xs"
                              />
                              <div>
                                <div className="text-[13.5px] font-bold">
                                  {book.title}
                                </div>
                                <div className="text-[11.5px] text-[#52525B]">
                                  {book.format} · Qty {item.qty}
                                </div>
                              </div>
                            </div>
                            <div className="text-[13.5px] font-bold">
                              ${(book.price * item.qty).toFixed(2)}
                            </div>
                          </div>
                        );
                      })}
                    </div>

                    <div className="space-y-2 pt-3 border-t border-[#18181B]/15 text-[13.5px]">
                      <div className="flex justify-between">
                        <span className="text-[#52525B]">Subtotal</span>
                        <span className="font-bold">${subtotal.toFixed(2)}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#52525B]">Standard delivery</span>
                        <span className="font-bold text-emerald-700">Free</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#52525B]">Estimated tax</span>
                        <span className="font-bold">${estimatedTax.toFixed(2)}</span>
                      </div>
                      <div className="flex justify-between pt-2 border-t border-[#18181B]/15 text-[16px] font-extrabold">
                        <span>Total</span>
                        <span>${grandTotal.toFixed(2)}</span>
                      </div>
                    </div>

                    <button
                      type="submit"
                      className="w-full py-3.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] inline-flex items-center justify-center gap-2 hover:-translate-y-0.5 transition-transform cursor-pointer"
                      style={{ boxShadow: '3px 4px 0px #18181B' }}
                    >
                      <span>Pay ${grandTotal.toFixed(2)} &amp; place order</span>
                      <ArrowUpRight className="w-4 h-4" />
                    </button>
                  </div>

                  <div className="bg-white rounded-[16px] border border-[#E5E1D8] p-5 space-y-1.5 text-[12.5px]">
                    <div className="font-extrabold text-[14px]">
                      A little patience. A lovely parcel.
                    </div>
                    <div className="text-[#52525B]">Free standard delivery</div>
                    <div className="text-[#52525B]">Arrives in 3–5 business days</div>
                    <div className="text-[#52525B]">Easy returns within 30 days</div>
                  </div>

                  <button
                    type="button"
                    onClick={() => navigateTo('bag')}
                    className="inline-flex items-center gap-1.5 text-[13px] font-semibold text-[#5E2CED] hover:underline cursor-pointer"
                  >
                    <ArrowLeft className="w-3.5 h-3.5" />
                    <span>Return to your bag</span>
                  </button>
                </div>
              </form>
            )}
          </section>
        )}

        {/* ======================== 8. AI CONCIERGE PAGE ======================== */}
        {page === 'concierge' && (
          <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
              <div>
                <div className="inline-flex items-center gap-2 text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED] mb-2">
                  <Sparkles className="w-3.5 h-3.5 fill-[#5E2CED]" />
                  <span>MEET YOUR AI BOOK CONCIERGE</span>
                </div>
                <h1 className="text-[36px] sm:text-[44px] font-extrabold tracking-[-0.03em] leading-[1.06]">
                  Tell Folio what you&apos;re in the mood for.
                </h1>
                <p className="text-[15px] text-[#52525B] mt-2 max-w-[540px]">
                  A feeling, a favorite book, a rainy afternoon—describe what you&apos;re
                  looking for and we&apos;ll curate a shelf just for you.
                </p>
              </div>

              <button
                type="button"
                onClick={() => setMessages(INITIAL_MESSAGES)}
                className="self-start sm:self-auto px-4 py-2 rounded-full border border-[#18181B] bg-white text-[13px] font-semibold hover:bg-[#EDE9DF] transition-colors cursor-pointer"
              >
                New conversation
              </button>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
              {/* Left Sidebar: Prompt Starters & Reading DNA */}
              <aside className="lg:col-span-4 space-y-5">
                <div className="bg-white rounded-[20px] border border-[#E5E1D8] p-6 space-y-4">
                  <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
                    TRY ASKING FOLIO
                  </div>
                  <div className="space-y-2.5">
                    {[
                      'Something hopeful like The Midnight Library',
                      'A quiet, slow-paced weekend read',
                      'Essays on creativity & noticing',
                      'A character-driven story about starting over',
                    ].map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => sendConciergeMessage(prompt)}
                        className="w-full text-left px-4 py-3 rounded-[12px] bg-[#F7F5F0] hover:bg-[#EBE3FC] border border-[#E5E1D8] hover:border-[#5E2CED] text-[13px] font-medium transition-colors flex items-center justify-between gap-2 cursor-pointer"
                      >
                        <span>{prompt}</span>
                        <ArrowUpRight className="w-3.5 h-3.5 text-[#5E2CED] shrink-0" />
                      </button>
                    ))}
                  </div>
                </div>

                <div className="bg-[#EBE3FC] rounded-[20px] border border-[#18181B]/10 p-6 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[14px] font-extrabold">Your reading DNA</span>
                    <button
                      type="button"
                      onClick={() => navigateTo(isSignedIn ? 'shelf' : 'signin')}
                      className="text-[12px] font-semibold text-[#5E2CED] hover:underline cursor-pointer"
                    >
                      {isSignedIn ? 'View shelf ↗' : 'Sign in ↗'}
                    </button>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {['Hopeful', 'Reflective', 'Literary fiction', 'Personal growth'].map(
                      (tag) => (
                        <span
                          key={tag}
                          className="px-3 py-1 rounded-full bg-white text-[12px] font-medium"
                        >
                          {tag}
                        </span>
                      )
                    )}
                  </div>
                </div>

                <div className="bg-[#D6FC51] rounded-[20px] border border-[#18181B]/15 p-6 space-y-2">
                  <div className="font-extrabold text-[15px]">
                    ✦ Better with every chat
                  </div>
                  <p className="text-[13px] text-[#18181B]/85 leading-[1.5]">
                    Click any recommended book to explore its details, save it to
                    your shelf, or add it straight to your bag.
                  </p>
                </div>
              </aside>

              {/* Right Main Chat Workspace */}
              <div className="lg:col-span-8">
                <div
                  className="bg-white rounded-[24px] border-[1.5px] border-[#18181B] overflow-hidden flex flex-col min-h-[540px]"
                  style={{ boxShadow: '6px 7px 0px #18181B' }}
                >
                  <div className="px-6 py-4 border-b border-[#E5E1D8] flex items-center justify-between bg-[#F7F5F0]/50">
                    <div className="flex items-center gap-2 text-[#5E2CED] font-bold text-[15px]">
                      <Sparkles className="w-4 h-4 fill-[#5E2CED]" />
                      <span>Folio concierge</span>
                    </div>
                    <span className="text-[12px] text-[#71717A]">
                      Thoughtfully matched to your shelf
                    </span>
                  </div>

                  <div className="flex-1 p-6 space-y-6 overflow-y-auto max-h-[480px]">
                    {messages.map((msg) =>
                      msg.role === 'user' ? (
                        <div key={msg.id} className="flex justify-end">
                          <div className="bg-[#EBE3FC] text-[#18181B] text-[14px] leading-[1.55] px-4 py-3 rounded-[16px] max-w-[85%] sm:max-w-[72%]">
                            {msg.text}
                          </div>
                        </div>
                      ) : (
                        <div key={msg.id} className="space-y-3.5">
                          <p className="text-[14px] text-[#3F3F46] leading-[1.55]">
                            {msg.text}
                          </p>
                          {msg.bookIds && (
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                              {msg.bookIds.map((bId) => {
                                const b = BOOKS.find((item) => item.id === bId);
                                if (!b) return null;
                                const isWished = wishlist.includes(b.id);
                                return (
                                  <div
                                    key={b.id}
                                    onClick={() => navigateTo('book', b.id)}
                                    className="p-3.5 rounded-[14px] bg-[#F7F5F0] border border-[#E5E1D8] hover:border-[#5E2CED] transition-colors flex items-center justify-between gap-3 cursor-pointer"
                                  >
                                    <div className="flex items-center gap-3 min-w-0">
                                      <BookCover
                                        titleLines={b.coverTitle}
                                        author={b.author}
                                        bgColor={b.coverBg}
                                        size="xs"
                                      />
                                      <div className="min-w-0">
                                        <div className="text-[13.5px] font-bold text-[#18181B] truncate">
                                          {b.title}
                                        </div>
                                        <div className="text-[12px] text-[#71717A] truncate">
                                          {b.author} · ${b.price.toFixed(2)}
                                        </div>
                                      </div>
                                    </div>
                                    <div className="flex items-center gap-1.5 shrink-0">
                                      <button
                                        type="button"
                                        onClick={(e) => toggleWishlist(b.id, e)}
                                        aria-label={`Save ${b.title}`}
                                        className="w-7 h-7 rounded-full bg-white border border-[#18181B]/20 flex items-center justify-center cursor-pointer"
                                      >
                                        <Heart
                                          className={`w-3.5 h-3.5 ${
                                            isWished
                                              ? 'fill-[#FF7349] text-[#FF7349]'
                                              : 'text-[#18181B]'
                                          }`}
                                        />
                                      </button>
                                      <button
                                        type="button"
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          addToBag(b.id, 1);
                                        }}
                                        aria-label={`Add ${b.title} to bag`}
                                        className="px-2.5 py-1 rounded-full bg-[#5E2CED] text-white text-[11px] font-semibold cursor-pointer"
                                      >
                                        + Bag
                                      </button>
                                    </div>
                                  </div>
                                );
                              })}
                            </div>
                          )}
                        </div>
                      )
                    )}
                    {isTyping && (
                      <div className="text-[13px] text-[#71717A] italic">
                        Folio is browsing the shelves...
                      </div>
                    )}
                  </div>

                  <form
                    onSubmit={handleConciergeSubmit}
                    className="px-6 py-4 border-t border-[#E5E1D8] flex items-center gap-3 bg-white"
                  >
                    <input
                      ref={chatInputRef}
                      type="text"
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      placeholder="Ask me anything about books, moods, or authors..."
                      className="flex-1 text-[14px] text-[#18181B] placeholder:text-[#71717A] bg-transparent outline-none"
                    />
                    <button
                      type="submit"
                      aria-label="Send message"
                      className="w-9 h-9 rounded-full bg-[#5E2CED] text-white flex items-center justify-center hover:bg-[#4E1FD8] transition-colors cursor-pointer"
                    >
                      <ArrowUp className="w-4 h-4 stroke-[2.25]" />
                    </button>
                  </form>
                </div>
              </div>
            </div>
          </section>
        )}
      </main>

      {/* Lavender Footer (matching Footer-3.png with ketaby wordmark) */}
      <footer className="bg-[#C8BAFA] text-[#18181B] mt-auto">
        <div className="max-w-[1220px] mx-auto px-5 sm:px-8 pt-14 pb-10">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-10 pb-12">
            <div className="md:col-span-5 space-y-3">
              <div className="text-[36px] font-extrabold tracking-[-0.04em] leading-none">
                ketaby
              </div>
              <div className="text-[16px] font-bold pt-1">
                For the love of a good book.
              </div>
              <p className="text-[13.5px] text-[#27272A]">
                Thoughtfully human. Intelligently matched.
              </p>
            </div>

            <div className="md:col-span-7 grid grid-cols-2 sm:grid-cols-3 gap-8 text-[14px]">
              <div className="space-y-3">
                <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
                  EXPLORE
                </div>
                <ul className="space-y-2.5">
                  <li>
                    <button
                      type="button"
                      onClick={() => navigateTo('discover')}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      All books
                    </button>
                  </li>
                  <li>
                    <button
                      type="button"
                      onClick={() => scrollToHomeSection('shelves')}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      Curated shelves
                    </button>
                  </li>
                  <li>
                    <button
                      type="button"
                      onClick={() => navigateTo('concierge')}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      Your AI concierge
                    </button>
                  </li>
                </ul>
              </div>

              <div className="space-y-3">
                <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
                  FOLIO
                </div>
                <ul className="space-y-2.5">
                  <li>
                    <button
                      type="button"
                      onClick={() => setJournalOpen(true)}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      Our story
                    </button>
                  </li>
                  <li>
                    <button
                      type="button"
                      onClick={() => scrollToHomeSection('journal')}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      The journal
                    </button>
                  </li>
                  <li>
                    <button
                      type="button"
                      onClick={() => navigateTo('signin')}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      Get in touch
                    </button>
                  </li>
                </ul>
              </div>

              <div className="space-y-3">
                <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
                  GOOD TO KNOW
                </div>
                <ul className="space-y-2.5">
                  <li>
                    <button
                      type="button"
                      onClick={() => navigateTo('bag')}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      Delivery &amp; returns
                    </button>
                  </li>
                  <li>
                    <button
                      type="button"
                      onClick={() => navigateTo('concierge')}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      FAQs
                    </button>
                  </li>
                  <li>
                    <button
                      type="button"
                      onClick={() => setJournalOpen(true)}
                      className="hover:text-[#5E2CED] cursor-pointer"
                    >
                      Privacy &amp; terms
                    </button>
                  </li>
                </ul>
              </div>
            </div>
          </div>

          <div className="pt-6 border-t border-[#18181B]/15 flex flex-col sm:flex-row items-center justify-between gap-3 text-[12px] text-[#27272A]">
            <div>© 2026 Folio. A new chapter in book discovery.</div>
            <div>Made for readers, by readers.</div>
          </div>
        </div>
      </footer>

      {/* Journal Modal */}
      {journalOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4"
          onClick={() => setJournalOpen(false)}
        >
          <div
            className="bg-[#141418] text-white border-[1.5px] border-[#D6FC51] rounded-[24px] max-w-[560px] w-full p-7 sm:p-9 space-y-4 relative"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={() => setJournalOpen(false)}
              className="absolute top-5 right-5 w-8 h-8 rounded-full border border-white/25 flex items-center justify-center cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
            <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#D6FC51]">
              THE FOLIO JOURNAL / ISSUE 01
            </div>
            <h3 className="text-[28px] font-extrabold leading-tight">
              In praise of the unfinished shelf.
            </h3>
            <p className="text-[14.5px] leading-[1.7] text-[#D4D4D8]">
              We often treat unread books on our nightstand as quiet obligations.
              Yet every spine waiting its turn is an invitation for a future
              version of you—a map of possibility rather than a to-do list.
            </p>
          </div>
        </div>
      )}

      {/* Write Review Modal */}
      {reviewModalOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4"
          onClick={() => setReviewModalOpen(false)}
        >
          <div
            className="bg-[#F7F5F0] border-[1.5px] border-[#18181B] rounded-[20px] max-w-[440px] w-full p-6 space-y-4 relative"
            style={{ boxShadow: '5px 6px 0px #18181B' }}
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={() => setReviewModalOpen(false)}
              className="absolute top-4 right-4 w-8 h-8 rounded-full border border-[#18181B] bg-white flex items-center justify-center cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
            <h3 className="text-[20px] font-extrabold">Add your reading note</h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!newReviewText.trim()) return;
                setReviews((prev) => [
                  {
                    id: `r-${Date.now()}`,
                    author: 'Alex Morgan',
                    badge: 'Verified reader',
                    rating: 5,
                    quote: newReviewText.trim(),
                  },
                  ...prev,
                ]);
                setNewReviewText('');
                setReviewModalOpen(false);
                showToast('Review added');
              }}
              className="space-y-3"
            >
              <textarea
                rows={4}
                required
                value={newReviewText}
                onChange={(e) => setNewReviewText(e.target.value)}
                placeholder="Share what stayed with you..."
                className="w-full p-3 rounded-[12px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
              />
              <button
                type="submit"
                className="w-full py-2.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] cursor-pointer"
              >
                Post review
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
