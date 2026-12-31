import { useEffect, useMemo, useState } from 'react';
import {
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Clock,
  Library,
  Search,
} from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { coverTitleFor, paletteFor } from '../lib/books.js';
import * as api from '../services/api.js';

function LibraryCover({ book, onOpen }) {
  const [failed, setFailed] = useState(false);
  const palette = paletteFor(book.id || book.title);
  const showImage = Boolean(book.coverUrl) && !failed;
  return (
    <button
      type="button"
      onClick={onOpen}
      disabled={!onOpen}
      aria-label={`Read ${book.title}`}
      className={`relative block h-[152px] w-[104px] shrink-0 overflow-hidden rounded-l-[1px] rounded-r-[4px] border border-[#26231D]/25 bg-[#EDE5D6] shadow-book-sm transition-transform duration-200 ${
        onOpen ? 'hover:-translate-y-0.5 cursor-pointer' : 'cursor-default'
      }`}
    >
      {showImage ? (
        <img
          src={book.coverUrl}
          alt={`${book.title} cover`}
          loading="lazy"
          onError={() => setFailed(true)}
          className="absolute inset-0 h-full w-full object-cover"
        />
      ) : (
        <span
          className="absolute inset-0 flex flex-col justify-between p-3 text-left"
          style={{ backgroundColor: palette.coverBg }}
        >
          <span className="font-serif text-[13px] font-semibold leading-[1.1] tracking-[-0.01em] text-[#26231D]">
            {coverTitleFor(book.title).map((line, index) => (
              <span key={index} className="block">
                {line}
              </span>
            ))}
          </span>
          <span className="block border-t border-[#26231D]/40 pt-1.5 text-[7px] font-medium uppercase tracking-[0.14em] text-[#26231D]/75">
            Ketaby
          </span>
        </span>
      )}
      <span className="pointer-events-none absolute inset-y-0 left-0 w-[5px] bg-gradient-to-r from-black/20 via-black/5 to-transparent" />
    </button>
  );
}

function normalizeEntry(entry) {
  const progress = entry.progress || null;
  const bps = Number(progress?.progressBps) || 0;
  const finished = Boolean(progress) && bps >= 10000;
  const reading = Boolean(progress) && !finished;
  const percent = finished ? 100 : reading ? Math.max(1, Math.round(bps / 100)) : 0;
  return {
    ...entry,
    progress,
    bps,
    ready: Boolean(entry.assetId),
    finished,
    reading,
    unread: !progress,
    percent,
  };
}

const FILTERS = [
  { id: 'all', label: 'All books' },
  { id: 'reading', label: 'In progress' },
  { id: 'unread', label: 'Not started' },
  { id: 'finished', label: 'Finished' },
];

export default function LibraryPage() {
  const { user, sessionChecked, navigateTo, openReader, booksById } = useStore();
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!sessionChecked) return undefined;
    if (!user) {
      setEntries([]);
      setLoading(false);
      return undefined;
    }
    let cancelled = false;
    setLoading(true);
    setError('');
    api
      .fetchMyLibrary(120)
      .then((rows) => {
        if (!cancelled) setEntries(rows.map(normalizeEntry));
      })
      .catch((err) => {
        if (!cancelled) {
          setEntries([]);
          setError(err?.message || 'Could not load your library.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user, sessionChecked, reloadKey]);

  const counts = useMemo(
    () => ({
      all: entries.length,
      reading: entries.filter((entry) => entry.reading).length,
      unread: entries.filter((entry) => entry.unread).length,
      finished: entries.filter((entry) => entry.finished).length,
    }),
    [entries]
  );

  const visibleEntries = useMemo(() => {
    const term = search.trim().toLocaleLowerCase();
    return entries.filter((entry) => {
      if (filter !== 'all' && !entry[filter]) return false;
      if (!term) return true;
      const authors = (entry.book.author || [])
        .map((author) => author.name || '')
        .join(' ');
      return `${entry.book.title || ''} ${authors}`.toLocaleLowerCase().includes(term);
    });
  }, [entries, filter, search]);

  // --- Signed-out gate -------------------------------------------------------
  if (!sessionChecked) {
    return (
      <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16">
        <div className="mx-auto max-w-[560px] rounded-[6px] border border-[#DBD1BF] bg-[#FCFAF5] p-12 text-center">
          <p className="reading-text text-[17px] text-[#5A5347]">Opening your library…</p>
        </div>
      </section>
    );
  }

  if (!user) {
    return (
      <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16">
        <div className="mx-auto max-w-[560px] space-y-4 rounded-[6px] border border-[#DBD1BF] bg-[#FCFAF5] p-12 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-[#2F4A3C]/20 bg-[#EDE5D6] text-[#2F4A3C]">
            <Library className="h-6 w-6" />
          </div>
          <h1 className="font-serif text-[30px] font-semibold">Sign in to open your library</h1>
          <p className="reading-text text-[17px] leading-relaxed text-[#5A5347]">
            Every book you own, with your place saved for when you come back.
          </p>
          <button
            type="button"
            onClick={() => navigateTo('signin')}
            className="cursor-pointer rounded-[3px] bg-[#2F4A3C] px-6 py-3 text-[12.5px] font-semibold uppercase tracking-[0.08em] text-[#F5F0E6] transition-colors hover:bg-[#243A2E]"
          >
            Sign in
          </button>
        </div>
      </section>
    );
  }

  const primaryButton =
    'inline-flex items-center gap-2 rounded-[3px] bg-[#2F4A3C] px-4 py-2.5 text-[11.5px] font-semibold uppercase tracking-[0.07em] text-[#F5F0E6] transition-colors hover:bg-[#243A2E] cursor-pointer';
  const secondaryButton =
    'inline-flex items-center gap-1.5 rounded-[3px] border border-[#26231D]/20 bg-[#FCFAF5] px-4 py-2.5 text-[11.5px] font-semibold uppercase tracking-[0.06em] text-[#5A5347] transition-colors hover:border-[#2F4A3C] hover:text-[#2F4A3C] cursor-pointer';

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16 space-y-9">
      <div className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="eyebrow mb-3 text-[#2F4A3C]">Your digital library</div>
          <h1 className="font-serif text-[40px] font-semibold tracking-[-0.02em] sm:text-[48px]">
            The books you own.
          </h1>
          <p className="reading-text mt-2 max-w-[560px] text-[16.5px] text-[#5A5347]">
            Open any book in the Ketaby reader and pick up right where you left off.
          </p>
        </div>
        <div className="flex items-center gap-8 rounded-[5px] border border-[#DBD1BF] bg-[#FCFAF5] px-5 py-3.5">
          <div>
            <div className="font-serif text-[24px] font-semibold leading-none">{counts.all}</div>
            <div className="eyebrow mt-1.5 text-[9px] text-[#8A8072]">In library</div>
          </div>
          <div className="h-8 w-px bg-[#DBD1BF]" />
          <div>
            <div className="font-serif text-[24px] font-semibold leading-none">{counts.reading}</div>
            <div className="eyebrow mt-1.5 text-[9px] text-[#8A8072]">In progress</div>
          </div>
          <div className="h-8 w-px bg-[#DBD1BF]" />
          <div>
            <div className="font-serif text-[24px] font-semibold leading-none">{counts.finished}</div>
            <div className="eyebrow mt-1.5 text-[9px] text-[#8A8072]">Finished</div>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
          {[0, 1].map((item) => (
            <div
              key={item}
              className="flex animate-pulse gap-5 rounded-[6px] border border-[#DBD1BF] bg-[#FCFAF5] p-5"
            >
              <div className="h-[152px] w-[104px] shrink-0 rounded-[3px] bg-[#EDE5D6]" />
              <div className="flex-1 space-y-3 py-1">
                <div className="h-3 w-20 rounded bg-[#EDE5D6]" />
                <div className="h-6 w-3/4 rounded bg-[#EDE5D6]" />
                <div className="h-3.5 w-1/3 rounded bg-[#EDE5D6]" />
                <div className="pt-8">
                  <div className="h-2 w-full rounded-full bg-[#EDE5D6]" />
                </div>
                <div className="h-9 w-40 rounded bg-[#EDE5D6]" />
              </div>
            </div>
          ))}
        </div>
      ) : error ? (
        <div className="mx-auto max-w-[560px] space-y-4 rounded-[6px] border border-[#DBD1BF] bg-[#FCFAF5] p-10 text-center">
          <h2 className="font-serif text-[24px] font-semibold">We couldn’t open your library</h2>
          <p className="text-[14px] text-[#9B3B30]">{error}</p>
          <button
            type="button"
            onClick={() => setReloadKey((value) => value + 1)}
            className={primaryButton}
          >
            Try again
          </button>
        </div>
      ) : entries.length === 0 ? (
        <div className="mx-auto max-w-[600px] space-y-4 rounded-[6px] border border-[#DBD1BF] bg-[#FCFAF5] px-8 py-14 text-center">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full border border-[#2F4A3C]/20 bg-[#EDE5D6] text-[#2F4A3C]">
            <Library className="h-7 w-7" />
          </div>
          <h2 className="font-serif text-[28px] font-semibold">Your library is waiting</h2>
          <p className="reading-text mx-auto max-w-[420px] text-[16.5px] leading-relaxed text-[#5A5347]">
            Every ebook you buy appears here instantly, ready to read in the browser whenever you are.
          </p>
          <button
            type="button"
            onClick={() => navigateTo('discover')}
            className={`${primaryButton} mt-1`}
          >
            <span>Browse the shelves</span>
            <ArrowUpRight className="h-4 w-4" />
          </button>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="flex flex-col gap-4 border-b border-[#DBD1BF] pb-0 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-6">
              {FILTERS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setFilter(item.id)}
                  className={`-mb-px cursor-pointer border-b-2 px-1 py-3 text-[13px] font-semibold transition-colors ${
                    filter === item.id
                      ? 'border-[#2F4A3C] text-[#2F4A3C]'
                      : 'border-transparent text-[#8A8072] hover:text-[#26231D]'
                  }`}
                >
                  {item.label} ({counts[item.id]})
                </button>
              ))}
            </div>
            <div className="relative mb-3 w-full sm:w-[250px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8A8072]" />
              <input
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search your library"
                aria-label="Search your library"
                className="w-full rounded-[4px] border border-[#26231D]/15 bg-[#FCFAF5] py-2.5 pl-9 pr-3 text-[13.5px] text-[#26231D] outline-none transition-colors placeholder:text-[#8A8072] focus:border-[#2F4A3C]"
              />
            </div>
          </div>

          {visibleEntries.length === 0 ? (
            <div className="rounded-[6px] border border-[#DBD1BF] bg-[#FCFAF5] px-6 py-12 text-center">
              <BookOpen className="mx-auto h-7 w-7 text-[#8A8072]" />
              <h2 className="mt-3 font-serif text-[22px] font-semibold">No books match this view</h2>
              <p className="reading-text mt-1 text-[15.5px] text-[#5A5347]">
                Try another filter or clear your search.
              </p>
              <button
                type="button"
                onClick={() => {
                  setFilter('all');
                  setSearch('');
                }}
                className={`${secondaryButton} mt-4`}
              >
                Clear filters
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
              {visibleEntries.map((entry) => {
                const { book, progress, finished, reading, unread, percent, ready } = entry;
                const authors = (book.author || []).map((author) => author.name).filter(Boolean);
                const authorLine = authors.length > 0 ? authors.join(', ') : 'Unknown author';
                const actionLabel = !ready
                  ? 'Preparing edition'
                  : finished
                    ? 'Read again'
                    : reading
                      ? 'Continue reading'
                      : 'Start reading';
                const statusLabel = !ready
                  ? 'Preparing'
                  : finished
                    ? 'Finished'
                    : reading
                      ? `Page ${progress?.page || 1} · ${percent}%`
                      : 'Not started';
                const inCatalog = Boolean(booksById[book.id]);
                return (
                  <article
                    key={book.id}
                    className="flex gap-5 rounded-[6px] border border-[#DBD1BF] bg-[#FCFAF5] p-5 transition-colors hover:border-[#2F4A3C]/45"
                  >
                    <LibraryCover
                      book={book}
                      onOpen={ready ? () => openReader(book.id) : undefined}
                    />
                    <div className="flex min-w-0 flex-1 flex-col">
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="eyebrow mb-1.5 text-[9px] text-[#8A8072]">
                            Owned · Ebook
                          </div>
                          <h2 className="font-serif text-[21px] font-semibold leading-[1.18] tracking-[-0.01em] text-[#26231D]">
                            {book.title}
                          </h2>
                          <p className="mt-1 truncate text-[13px] text-[#5A5347]">{authorLine}</p>
                        </div>
                        <span
                          className={`inline-flex shrink-0 items-center gap-1.5 rounded-[3px] border px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.05em] ${
                            finished
                              ? 'border-[#2F4A3C]/20 bg-[#D5DED2] text-[#2F4A3C]'
                              : reading
                                ? 'border-[#B08A4F]/25 bg-[#F3E9D2] text-[#8A6D1F]'
                                : 'border-[#DBD1BF] bg-[#EDE5D6] text-[#5A5347]'
                          }`}
                        >
                          {finished ? (
                            <CheckCircle2 className="h-3 w-3" />
                          ) : reading ? (
                            <Clock className="h-3 w-3" />
                          ) : (
                            <BookOpen className="h-3 w-3" />
                          )}
                          {statusLabel}
                        </span>
                      </div>

                      <div className="mt-auto space-y-3 pt-4">
                        {!ready ? (
                          <p className="text-[12.5px] text-[#8A8072]">
                            Your purchase is saved — the edition is being prepared for the reader.
                          </p>
                        ) : unread ? (
                          <p className="text-[12.5px] text-[#8A8072]">
                            Ready when you are — opens in the Ketaby reader.
                          </p>
                        ) : (
                          <div className="space-y-1.5">
                            <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#E5DCCB]">
                              <div
                                className="h-full rounded-full bg-[#2F4A3C]"
                                style={{ width: `${percent}%` }}
                              />
                            </div>
                            <div className="text-[11.5px] text-[#8A8072]">
                              {finished
                                ? 'You reached the last page.'
                                : `${percent}% through · page ${progress?.page || 1}`}
                            </div>
                          </div>
                        )}
                        <div className="flex flex-wrap items-center gap-2.5">
                          <button
                            type="button"
                            onClick={() => openReader(book.id)}
                            disabled={!ready}
                            className={`${primaryButton} disabled:cursor-not-allowed disabled:opacity-60`}
                          >
                            <BookOpen className="h-3.5 w-3.5" />
                            <span>{actionLabel}</span>
                          </button>
                          {inCatalog && (
                            <button
                              type="button"
                              onClick={() => navigateTo('book', book.id)}
                              className={secondaryButton}
                            >
                              Book details
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
