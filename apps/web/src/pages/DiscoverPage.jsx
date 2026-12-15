import { useEffect, useMemo, useState } from 'react';
import { ArrowUpRight, Search } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { MOODS } from '../data/content.js';
import { moodMatches } from '../lib/books.js';
import BookCard from '../components/BookCard.jsx';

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
        if (sortBy === 'price-desc') return (b.price ?? -Infinity) - (a.price ?? -Infinity);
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
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
      <div>
        <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8] mb-2">
          A SHELF FOR EVERY KIND OF CURIOSITY
        </div>
        <h1 className="text-[36px] sm:text-[44px] font-extrabold tracking-[-0.03em] leading-[1.08]">
          Good stories,
          <br />
          just a search away.
        </h1>
        {booksSource === 'offline' && !booksLoading && (
          <p className="text-[12.5px] text-red-600 mt-2">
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
        className="flex items-center bg-white border-[1.5px] border-[#0F1C2E] rounded-full p-1.5 pl-6"
        style={{ boxShadow: '3px 4px 0px #0F1C2E' }}
      >
        <Search className="w-4 h-4 text-[#64748B] mr-3 shrink-0" />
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
          className="px-6 py-2.5 rounded-full bg-[#1D4ED8] text-white text-[13.5px] font-semibold inline-flex items-center gap-1.5 cursor-pointer"
        >
          <span>Search</span>
          <ArrowUpRight className="w-4 h-4" />
        </button>
      </form>

      <div className="bg-[#F5C451] rounded-[16px] px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2 border border-[#0F1C2E]/10">
        <div className="font-extrabold text-[14px]">✦ A little more thoughtful.</div>
        <div className="text-[13px] text-[#0F1C2E]/80">
          Stories and ideas for slowing down, looking closer, and finding a fresh perspective.
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <aside className="lg:col-span-3 space-y-6 bg-white/60 rounded-[18px] p-5 border border-[#DCE3EC]">
          <div className="flex items-center justify-between">
            <h2 className="text-[15px] font-extrabold">Refine your shelf</h2>
            <button
              type="button"
              onClick={clearAll}
              className="text-[12px] text-[#1D4ED8] font-semibold hover:underline cursor-pointer"
            >
              Clear all
            </button>
          </div>
          {moodTitle && (
            <div className="text-[12.5px] bg-[#E3ECF9] rounded-[10px] px-3 py-2">
              Mood: <span className="font-bold">{moodTitle}</span>{' '}
              <button
                type="button"
                onClick={() => setDiscoverMoodId('')}
                className="text-[#1D4ED8] font-semibold hover:underline cursor-pointer"
              >
                clear
              </button>
            </div>
          )}

          <div>
            <div className="text-[10px] font-bold uppercase tracking-[0.08em] text-[#1D4ED8] mb-2">
              GENRE
            </div>
            <div className="space-y-2 text-[13px]">
              {genres.map((g) => (
                <label key={g} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedGenres.includes(g)}
                    onChange={() => toggleFilter(setSelectedGenres, g)}
                    className="accent-[#1D4ED8]"
                  />
                  <span>{g}</span>
                </label>
              ))}
            </div>
          </div>

          <div>
            <div className="text-[10px] font-bold uppercase tracking-[0.08em] text-[#1D4ED8] mb-2">
              LANGUAGE
            </div>
            <div className="space-y-2 text-[13px]">
              {languages.map((lang) => (
                <label key={lang} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedLanguages.includes(lang)}
                    onChange={() => toggleFilter(setSelectedLanguages, lang)}
                    className="accent-[#1D4ED8]"
                  />
                  <span>{lang}</span>
                </label>
              ))}
            </div>
          </div>

          <div>
            <div className="text-[10px] font-bold uppercase tracking-[0.08em] text-[#1D4ED8] mb-2">
              FORMAT
            </div>
            <div className="space-y-2 text-[13px]">
              {formats.map((fmt) => (
                <label key={fmt} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedFormats.includes(fmt)}
                    onChange={() => toggleFilter(setSelectedFormats, fmt)}
                    className="accent-[#1D4ED8]"
                  />
                  <span>{fmt}</span>
                </label>
              ))}
            </div>
          </div>

          <div>
            <div className="text-[10px] font-bold uppercase tracking-[0.08em] text-[#1D4ED8] mb-2">
              READER RATING
            </div>
            <div className="space-y-2 text-[13px]">
              {[
                { label: '4 stars & above', val: 4 },
                { label: '3 stars & above', val: 3 },
              ].map((r) => (
                <label key={r.val} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="radio"
                    name="rating"
                    checked={minRating === r.val}
                    onChange={() => setMinRating(r.val)}
                    className="accent-[#1D4ED8]"
                  />
                  <span>{r.label}</span>
                </label>
              ))}
            </div>
          </div>
        </aside>

        <div className="lg:col-span-9 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="text-[14px] font-bold">
              {booksLoading
                ? 'Loading the shelves…'
                : `${filteredBooks.length} thoughtful finds for “${
                    searchQuery || moodTitle || 'All books'
                  }”`}
            </div>
            <div className="inline-flex items-center gap-2 text-[13px]">
              <span className="text-[#64748B]">Sort:</span>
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
            <div className="bg-white rounded-[18px] border border-[#DCE3EC] p-10 text-center text-[14px] text-[#475569]">
              {booksSource === 'offline'
                ? 'The catalogue is unavailable — start the Ketaby API (apps/api) and reload.'
                : 'No books match those filters yet.'}{' '}
              {booksSource !== 'offline' && (
                <button
                  type="button"
                  onClick={clearAll}
                  className="text-[#1D4ED8] font-semibold hover:underline cursor-pointer"
                >
                  Clear all filters
                </button>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              {filteredBooks.map((book) => (
                <BookCard key={book.id} book={book} showRating />
              ))}
            </div>
          )}

          <div className="bg-[#1D4ED8] text-white rounded-[20px] p-6 sm:p-7 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="font-extrabold text-[18px]">Not quite your kind of book?</div>
            <button
              type="button"
              onClick={() => navigateTo('concierge')}
              className="inline-flex items-center gap-1.5 text-[13.5px] font-bold text-[#F5C451] hover:underline cursor-pointer"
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
