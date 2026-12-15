import { useEffect, useMemo, useState } from 'react';
import { ArrowUpRight, Search } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { MOODS } from '../data/content.js';
import { moodMatches } from '../lib/books.js';
import BookCard from '../components/BookCard.jsx';

const FILTER_LABEL = 'eyebrow text-[10px] text-[#2F4A3C] mb-2.5';

export default function DiscoverPage() {
  const {
    page,
    books,
    booksSource,
    booksLoading,
    navigateTo,
    discoverMoodId,
    setDiscoverMoodId,
    pendingSearch,
    setPendingSearch,
  } = useStore();
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedGenres, setSelectedGenres] = useState([]);
  const [selectedLanguages, setSelectedLanguages] = useState([]);
  const [selectedFormats, setSelectedFormats] = useState([]);
  const [minRating, setMinRating] = useState(0);
  const [sortBy, setSortBy] = useState('best');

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

  const moodTitle = MOODS.find((m) => m.id === discoverMoodId)?.title;

  const filteredBooks = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return books
      .filter((b) => {
        if (!moodMatches(b, discoverMoodId)) return false;
        if (selectedGenres.length && !selectedGenres.includes(b.genre)) return false;
        if (selectedLanguages.length && !selectedLanguages.includes(b.language)) return false;
        if (selectedFormats.length && !selectedFormats.includes(b.format)) return false;
        if (minRating > 0 && (b.rating === null || b.rating < minRating)) return false;
        if (q) {
          return (
            b.title.toLowerCase().includes(q) ||
            b.author.toLowerCase().includes(q) ||
            (b.genre || '').toLowerCase().includes(q) ||
            (b.description || '').toLowerCase().includes(q)
          );
        }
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
    discoverMoodId,
    selectedGenres,
    selectedLanguages,
    selectedFormats,
    minRating,
    searchQuery,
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
    setDiscoverMoodId('');
  };

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16 space-y-9">
      <div>
        <div className="eyebrow text-[#2F4A3C] mb-3">A shelf for every kind of curiosity</div>
        <h1 className="font-serif text-[38px] sm:text-[48px] font-semibold tracking-[-0.02em] leading-[1.06]">
          Good stories,
          <br />
          just a search away.
        </h1>
        {booksSource === 'offline' && !booksLoading && (
          <p className="text-[12.5px] text-[#9B3B30] mt-3">
            Could not reach the Ketaby API — the catalogue is unavailable right now. Start the
            backend (apps/api on port 8000) and reload.
          </p>
        )}
      </div>

      {/* The grid filters the loaded catalogue client-side. The GraphQL
          `books(search:)` argument offers the same search server-side — see
          services/api.js / resolvers. */}
      <form
        onSubmit={(e) => e.preventDefault()}
        className="flex items-center bg-[#FCFAF5] border border-[#26231D]/20 rounded-[4px] p-1.5 pl-5 focus-within:border-[#2F4A3C] transition-colors"
      >
        <Search className="w-4 h-4 text-[#8A8072] mr-3 shrink-0" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            if (discoverMoodId) setDiscoverMoodId('');
          }}
          placeholder="Search by title, author, or mood..."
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
            <h2 className="font-serif text-[19px] font-semibold">Refine your shelf</h2>
            <button
              type="button"
              onClick={clearAll}
              className="text-[11.5px] text-[#2F4A3C] font-semibold hover:underline cursor-pointer"
            >
              Clear all
            </button>
          </div>
          {moodTitle && (
            <div className="text-[12.5px] bg-[#EDE5D6] rounded-[3px] px-3 py-2">
              Mood: <span className="font-semibold">{moodTitle}</span>{' '}
              <button
                type="button"
                onClick={() => setDiscoverMoodId('')}
                className="text-[#2F4A3C] font-semibold hover:underline cursor-pointer"
              >
                clear
              </button>
            </div>
          )}

          <div>
            <div className={FILTER_LABEL}>Genre</div>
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
              {booksLoading
                ? 'Loading the shelves…'
                : `${filteredBooks.length} thoughtful finds for “${
                    searchQuery || moodTitle || 'All books'
                  }”`}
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

          {filteredBooks.length === 0 && !booksLoading ? (
            <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-10 text-center reading-text text-[16px] text-[#5A5347]">
              {booksSource === 'offline'
                ? 'The catalogue is unavailable — start the Ketaby API (apps/api) and reload.'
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
            <div className="font-serif text-[21px] font-semibold">Not quite your kind of book?</div>
            <button
              type="button"
              onClick={() => navigateTo('concierge')}
              className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold uppercase tracking-[0.06em] text-[#D8BD8A] underline decoration-[#D8BD8A]/30 underline-offset-[6px] hover:decoration-[#D8BD8A] cursor-pointer"
            >
              <span>Tell your AI concierge what you&apos;re in the mood for.</span>
              <ArrowUpRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
