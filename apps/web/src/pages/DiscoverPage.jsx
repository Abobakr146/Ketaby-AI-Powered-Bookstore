import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ArrowUpRight, Search } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { SHELVES } from '../data/content.js';
import { normalizeBook, searchHaystack, shelfMatches } from '../lib/books.js';
import * as api from '../services/api.js';
import BookCard from '../components/BookCard.jsx';

const FILTER_LABEL = 'eyebrow text-[10px] text-[#2F4A3C] mb-2.5';

export default function DiscoverPage() {
  const {
    page,
    books,
    booksById,
    booksSource,
    booksLoading,
    navigateTo,
    discoverShelfId,
    setDiscoverShelfId,
    pendingSearch,
    setPendingSearch,
  } = useStore();
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedGenres, setSelectedGenres] = useState([]);
  const [selectedLanguages, setSelectedLanguages] = useState([]);
  const [selectedFormats, setSelectedFormats] = useState([]);
  const [minRating, setMinRating] = useState(0);
  const [sortBy, setSortBy] = useState('best');
  const [semanticResults, setSemanticResults] = useState([]);
  const [semanticQuery, setSemanticQuery] = useState('');
  const [semanticStatus, setSemanticStatus] = useState('idle'); // idle | loading | ready | error
  const semanticRequestRef = useRef(0);
  const semanticStateRef = useRef({ query: '', status: 'idle' });

  const genres = useMemo(
    () => [...new Set(books.map((b) => b.genre).filter(Boolean))],
    [books]
  );
  const languages = useMemo(
    () => [...new Set(books.map((b) => b.language).filter(Boolean))],
    [books]
  );
  const formats = useMemo(
    () => [...new Set(books.map((b) => b.format).filter(Boolean))],
    [books]
  );

  // e.g. "Explore all books by Elena" on the book page hands over a search term.
  useEffect(() => {
    if (page === 'discover' && pendingSearch) {
      setSearchQuery(pendingSearch);
      setPendingSearch('');
    }
  }, [page, pendingSearch, setPendingSearch]);

  const runSemanticSearch = useCallback(async (rawQuery) => {
    const q = rawQuery.trim();
    if (!q) return;
    // A submit right after typing shouldn't duplicate the debounced request.
    if (semanticStateRef.current.query === q && semanticStateRef.current.status === 'loading') {
      return;
    }
    const requestId = semanticRequestRef.current + 1;
    semanticRequestRef.current = requestId;
    semanticStateRef.current = { query: q, status: 'loading' };
    setSemanticQuery(q);
    setSemanticStatus('loading');
    try {
      const results = await api.semanticSearchBooks(q, 50);
      if (requestId !== semanticRequestRef.current) return;
      semanticStateRef.current = { query: q, status: 'ready' };
      setSemanticResults(Array.isArray(results) ? results : []);
      setSemanticStatus('ready');
    } catch {
      if (requestId !== semanticRequestRef.current) return;
      semanticStateRef.current = { query: q, status: 'error' };
      setSemanticResults([]);
      setSemanticStatus('error');
    }
  }, []);

  // Debounced semantic search while typing; reset when the box is cleared.
  useEffect(() => {
    const q = searchQuery.trim();
    if (!q) {
      semanticRequestRef.current += 1;
      semanticStateRef.current = { query: '', status: 'idle' };
      setSemanticResults([]);
      setSemanticQuery('');
      setSemanticStatus('idle');
      return undefined;
    }
    const timer = setTimeout(() => runSemanticSearch(q), 350);
    return () => clearTimeout(timer);
  }, [searchQuery, runSemanticSearch]);

  const shelfTitle = SHELVES.find((s) => s.id === discoverShelfId)?.title;
  const trimmedQuery = searchQuery.trim();
  const activeSearch = trimmedQuery.length > 0;
  const semanticMatchesCurrent =
    activeSearch && semanticQuery === trimmedQuery && semanticStatus === 'ready';
  const semanticPending =
    activeSearch &&
    !(semanticQuery === trimmedQuery && (semanticStatus === 'ready' || semanticStatus === 'error'));
  const semanticFailed =
    activeSearch && semanticQuery === trimmedQuery && semanticStatus === 'error';

  const semanticBooks = useMemo(() => {
    if (!semanticMatchesCurrent) return [];
    return semanticResults
      .map((item) => booksById[item.id] || (item && item.id ? normalizeBook(item) : null))
      .filter(Boolean);
  }, [semanticMatchesCurrent, semanticResults, booksById]);

  const filteredBooks = useMemo(() => {
    if (semanticPending) return [];
    const q = trimmedQuery.toLowerCase();
    // When semantic results are ready they define the base set and order;
    // the remaining filters refine that list. On failure, fall back to the
    // local keyword haystack so search still works.
    const baseBooks = semanticMatchesCurrent ? semanticBooks : books;
    return baseBooks
      .filter((b) => {
        if (!shelfMatches(b, discoverShelfId)) return false;
        if (selectedGenres.length && !selectedGenres.includes(b.genre)) return false;
        if (selectedLanguages.length && !selectedLanguages.includes(b.language)) return false;
        if (selectedFormats.length && !selectedFormats.includes(b.format)) return false;
        if (minRating > 0 && (b.rating === null || b.rating < minRating)) return false;
        if (q && !semanticMatchesCurrent) return searchHaystack(b).includes(q);
        return true;
      })
      .sort((a, b) => {
        if (sortBy === 'price-asc') return (a.price ?? Infinity) - (b.price ?? Infinity);
        if (sortBy === 'price-desc') return (b.price ?? -Infinity) - (a.price ?? Infinity);
        if (sortBy === 'rating') return (b.rating ?? -1) - (a.rating ?? -1);
        return 0;
      });
  }, [
    books,
    semanticBooks,
    semanticMatchesCurrent,
    semanticPending,
    trimmedQuery,
    discoverShelfId,
    selectedGenres,
    selectedLanguages,
    selectedFormats,
    minRating,
    sortBy,
  ]);

  const toggleFilter = (setter, value) => {
    setter((prev) =>
      prev.includes(value) ? prev.filter((v) => v !== value) : [...prev, value]
    );
  };

  const clearAll = () => {
    setSelectedGenres([]);
    setSelectedLanguages([]);
    setSelectedFormats([]);
    setMinRating(0);
    setSearchQuery('');
    setDiscoverShelfId('');
    semanticRequestRef.current += 1;
    semanticStateRef.current = { query: '', status: 'idle' };
    setSemanticResults([]);
    setSemanticQuery('');
    setSemanticStatus('idle');
  };

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16 space-y-9">
      <div>
        <div className="eyebrow text-[#2F4A3C] mb-3">Open-access engineering &amp; manufacturing research</div>
        <h1 className="font-serif text-[38px] sm:text-[48px] font-semibold tracking-[-0.02em] leading-[1.06]">
          Peer-reviewed books,
          <br />
          just a search away.
        </h1>
        {booksSource === 'offline' && !booksLoading && (
          <p className="text-[12.5px] text-[#9B3B30] mt-3">
            Could not reach the Ketaby API — the catalog is unavailable right now. Start the
            backend (apps/api on port 8000) and reload.
          </p>
        )}
      </div>

      {/* Search queries the GraphQL `semanticSearch` resolver (pgvector
          chunk embeddings), then the remaining filters refine those ranked
          results client-side. If the semantic backend is unavailable the page
          falls back to the local keyword haystack. */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (trimmedQuery) runSemanticSearch(trimmedQuery);
        }}
        className="flex items-center bg-[#FCFAF5] border border-[#26231D]/20 rounded-[4px] p-1.5 pl-5 focus-within:border-[#2F4A3C] transition-colors"
      >
        <Search className="w-4 h-4 text-[#8A8072] mr-3 shrink-0" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            if (discoverShelfId) setDiscoverShelfId('');
          }}
          placeholder="Search by title, subject, or topic..."
          className="flex-1 text-[14.5px] bg-transparent outline-none min-w-0"
        />
        <button
          type="submit"
          className="px-6 py-2.5 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12px] font-semibold uppercase tracking-[0.08em] inline-flex items-center gap-1.5 hover:bg-[#243A2E] transition-colors cursor-pointer"
        >
          <span>Search</span>
          <ArrowUpRight className="w-4 h-4" />
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-9 items-start">
        <aside className="lg:col-span-3 space-y-6 bg-[#FCFAF5] rounded-[6px] p-6 border border-[#DBD1BF]">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-[19px] font-semibold">Refine your results</h2>
            <button
              type="button"
              onClick={clearAll}
              className="text-[11.5px] text-[#2F4A3C] font-semibold hover:underline cursor-pointer"
            >
              Clear all
            </button>
          </div>
          {shelfTitle && (
            <div className="text-[12.5px] bg-[#EDE5D6] rounded-[3px] px-3 py-2">
              Subject: <span className="font-semibold">{shelfTitle}</span>{' '}
              <button
                type="button"
                onClick={() => setDiscoverShelfId('')}
                className="text-[#2F4A3C] font-semibold hover:underline cursor-pointer"
              >
                clear
              </button>
            </div>
          )}

          <div>
            <div className={FILTER_LABEL}>Field</div>
            <div className="space-y-2.5 text-[13px]">
              {genres.map((g) => (
                <label key={g} className="flex items-center gap-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedGenres.includes(g)}
                    onChange={() => toggleFilter(setSelectedGenres, g)}
                    className="accent-[#2F4A3C]"
                  />
                  <span>{g}</span>
                </label>
              ))}
            </div>
          </div>

          <div className="pt-5 border-t border-[#DBD1BF]">
            <div className={FILTER_LABEL}>Language</div>
            <div className="space-y-2.5 text-[13px]">
              {languages.map((lang) => (
                <label key={lang} className="flex items-center gap-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedLanguages.includes(lang)}
                    onChange={() => toggleFilter(setSelectedLanguages, lang)}
                    className="accent-[#2F4A3C]"
                  />
                  <span>{lang}</span>
                </label>
              ))}
            </div>
          </div>

          <div className="pt-5 border-t border-[#DBD1BF]">
            <div className={FILTER_LABEL}>Format</div>
            <div className="space-y-2.5 text-[13px]">
              {formats.map((fmt) => (
                <label key={fmt} className="flex items-center gap-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedFormats.includes(fmt)}
                    onChange={() => toggleFilter(setSelectedFormats, fmt)}
                    className="accent-[#2F4A3C]"
                  />
                  <span>{fmt}</span>
                </label>
              ))}
            </div>
          </div>

          <div className="pt-5 border-t border-[#DBD1BF]">
            <div className={FILTER_LABEL}>Reader rating</div>
            <div className="space-y-2.5 text-[13px]">
              {[
                { label: '4 stars & above', val: 4 },
                { label: '3 stars & above', val: 3 },
              ].map((r) => (
                <label key={r.val} className="flex items-center gap-2.5 cursor-pointer">
                  <input
                    type="radio"
                    name="rating"
                    checked={minRating === r.val}
                    onChange={() => setMinRating(r.val)}
                    className="accent-[#2F4A3C]"
                  />
                  <span>{r.label}</span>
                </label>
              ))}
            </div>
          </div>
        </aside>

        <div className="lg:col-span-9 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="font-serif text-[17px] font-semibold">
              {booksLoading || semanticPending
                ? semanticPending
                  ? 'Searching semantically…'
                  : 'Loading the shelves…'
                : `${filteredBooks.length} matching ${filteredBooks.length === 1 ? 'book' : 'books'} for “${
                    searchQuery || shelfTitle || 'All books'
                  }”`}
              {semanticMatchesCurrent && (
                <span className="ml-2.5 align-middle inline-flex items-center px-2 py-0.5 rounded-[3px] bg-[#D5DED2] text-[10px] font-semibold uppercase tracking-[0.08em] text-[#2F4A3C]">
                  Semantic
                </span>
              )}
            </div>
            <div className="inline-flex items-center gap-2 text-[13px]">
              <span className="text-[#8A8072]">Sort:</span>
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

          {semanticFailed && (
            <p className="text-[12.5px] text-[#9B3B30]">
              Semantic search is unavailable right now — showing keyword matches instead.
            </p>
          )}

          {semanticPending ? (
            <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-10 text-center reading-text text-[16px] text-[#5A5347]">
              Searching the shelves by meaning…
            </div>
          ) : filteredBooks.length === 0 && !booksLoading ? (
            <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-10 text-center reading-text text-[16px] text-[#5A5347]">
              {booksSource === 'offline'
                ? 'The catalog is unavailable — start the Ketaby API (apps/api) and reload.'
                : 'No books match those filters yet.'}{' '}
              {booksSource !== 'offline' && (
                <button
                  type="button"
                  onClick={clearAll}
                  className="text-[#2F4A3C] font-semibold hover:underline cursor-pointer"
                >
                  Clear all filters
                </button>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-7">
              {filteredBooks.map((book) => (
                <BookCard key={book.id} book={book} showRating />
              ))}
            </div>
          )}

          <div className="bg-[#1E2922] text-[#F5F0E6] rounded-[6px] p-7 sm:p-8 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="font-serif text-[21px] font-semibold">Looking for a specific method or topic?</div>
            <button
              type="button"
              onClick={() => navigateTo('concierge')}
              className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold uppercase tracking-[0.06em] text-[#D8BD8A] underline decoration-[#D8BD8A]/30 underline-offset-[6px] hover:decoration-[#D8BD8A] cursor-pointer"
            >
              <span>Describe it to Book Finder.</span>
              <ArrowUpRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
