import { useEffect, useMemo, useState } from 'react';
import { ArrowRight, ArrowUpRight, Check } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { SHELVES } from '../data/content.js';
import { featuredBooksFor, heroBooksFor, shelfCounts } from '../lib/books.js';
import {
  normalizeRecommendationItem,
  recommendationSubline,
} from '../lib/recommendations.js';
import BookCard from '../components/BookCard.jsx';
import BookCover from '../components/BookCover.jsx';
import ConciergeChat from '../components/ConciergeChat.jsx';
import * as api from '../services/api.js';

export default function HomePage() {
  const {
    books,
    booksSource,
    booksLoading,
    navigateTo,
    setJournalOpen,
    setDiscoverShelfId,
    journal,
    user,
    sessionChecked,
  } = useStore();
  const [newsletterEmail, setNewsletterEmail] = useState('');
  const [subscribed, setSubscribed] = useState(false);
  const [newsletterError, setNewsletterError] = useState('');
  const [subscribing, setSubscribing] = useState(false);
  const [recommendations, setRecommendations] = useState([]);
  const [recommendationsLoading, setRecommendationsLoading] = useState(false);

  useEffect(() => {
    if (!sessionChecked || !user) {
      setRecommendations([]);
      setRecommendationsLoading(false);
      return undefined;
    }
    let cancelled = false;
    setRecommendationsLoading(true);
    api
      .fetchRecommendations(4)
      .then((data) => {
        if (cancelled) return;
        const items = (data?.items || [])
          .map(normalizeRecommendationItem)
          .filter(Boolean);
        setRecommendations(items);
      })
      .catch(() => {
        // The section is progressive: hide it if recommendations are
        // unavailable instead of breaking the home page.
        if (!cancelled) setRecommendations([]);
      })
      .finally(() => {
        if (!cancelled) setRecommendationsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [sessionChecked, user?.id]);

  const submitNewsletter = async (e) => {
    e.preventDefault();
    setNewsletterError('');
    setSubscribing(true);
    try {
      await api.subscribeNewsletter(newsletterEmail);
      setSubscribed(true);
    } catch (err) {
      setNewsletterError(
        err instanceof TypeError
          ? 'Could not reach the Ketaby API — please try again later.'
          : err.message
      );
    } finally {
      setSubscribing(false);
    }
  };

  const heroBooks = useMemo(() => heroBooksFor(books), [books]);
  const featured = useMemo(() => featuredBooksFor(books, 4), [books]);
  const counts = useMemo(() => shelfCounts(books), [books]);
  const visibleShelves = SHELVES.filter((shelf) => counts[shelf.id] > 0);

  return (
    <>
      <section className="max-w-[1220px] mx-auto px-5 sm:px-8 pt-12 pb-16 md:pt-16 md:pb-24">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-10 items-center">
          <div className="lg:col-span-6 space-y-7">
            <div className="eyebrow inline-flex items-center gap-3 text-[#2F4A3C]">
              <span className="w-8 h-px bg-[#2F4A3C]" />
              <span>Open access. Thoughtfully curated.</span>
            </div>
            <h1 className="font-serif text-[44px] sm:text-[58px] lg:text-[66px] font-semibold tracking-[-0.02em] leading-[1.03] text-[#26231D]">
              The research you need,{' '}
              <span className="italic font-medium text-[#2F4A3C]">closer than you think.</span>
            </h1>
            <p className="reading-text text-[18px] sm:text-[19px] leading-[1.65] text-[#5A5347] max-w-[470px]">
              Peer-reviewed proceedings and technical guides in manufacturing, AI, energy
              and sustainability — curated for curious minds.
            </p>
            <div className="flex flex-wrap items-center gap-4 pt-1">
              <button
                type="button"
                onClick={() => navigateTo('concierge')}
                className="inline-flex items-center gap-2 px-7 py-3.5 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.09em] hover:bg-[#243A2E] transition-colors cursor-pointer"
              >
                <span>Ask the concierge</span>
                <ArrowUpRight className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => navigateTo('discover')}
                className="inline-flex items-center px-7 py-3.5 rounded-[3px] bg-transparent text-[#26231D] text-[12.5px] font-semibold uppercase tracking-[0.09em] border border-[#26231D]/25 hover:border-[#2F4A3C] hover:text-[#2F4A3C] transition-colors cursor-pointer"
              >
                Explore the catalogue
              </button>
            </div>
            <p className="text-[12.5px] text-[#8A8072] pt-1">
              No endless scrolling. Just the right reference.
            </p>
          </div>

          <div className="lg:col-span-6 flex justify-center lg:justify-end">
            <div className="relative w-full max-w-[520px] aspect-[1.06/1] bg-[#D5DED2] rounded-[6px] border border-[#2F4A3C]/10 overflow-hidden flex items-center justify-center p-6 sm:p-10">
              <div className="absolute inset-4 rounded-[3px] border border-[#2F4A3C]/10 pointer-events-none" />
              <div className="absolute w-[78%] h-[78%] rounded-full border border-[#2F4A3C]/10 pointer-events-none" />
              <div className="relative flex items-center justify-center -mt-4">
                {heroBooks[0] && (
                  <button
                    type="button"
                    onClick={() => navigateTo('book', heroBooks[0].id)}
                    aria-label={`View ${heroBooks[0].title}`}
                    className="-rotate-[8deg] -mr-5 z-10 hover:rotate-[-5deg] transition-transform duration-300 cursor-pointer"
                  >
                    <BookCover
                      titleLines={heroBooks[0].coverTitle}
                      author={heroBooks[0].author}
                      bgColor={heroBooks[0].coverBg}
                      coverUrl={heroBooks[0].coverUrl}
                      size="hero"
                    />
                  </button>
                )}
                {heroBooks[1] && (
                  <button
                    type="button"
                    onClick={() => navigateTo('book', heroBooks[1].id)}
                    aria-label={`View ${heroBooks[1].title}`}
                    className="rotate-[6deg] z-20 translate-y-2 hover:rotate-[3deg] transition-transform duration-300 cursor-pointer"
                  >
                    <BookCover
                      titleLines={heroBooks[1].coverTitle}
                      author={heroBooks[1].author}
                      bgColor={heroBooks[1].coverBg}
                      coverUrl={heroBooks[1].coverUrl}
                      size="hero"
                    />
                  </button>
                )}
                {heroBooks.length === 0 && (
                  <div className="text-[13px] font-medium text-[#26231D]/70 text-center max-w-[240px]">
                    {booksLoading
                      ? 'Loading the shelves…'
                      : booksSource === 'offline'
                        ? 'Catalogue unavailable — start the API to browse books.'
                        : 'No books published yet.'}
                  </div>
                )}
              </div>
              <div
                className="absolute bottom-6 right-5 sm:right-7 z-30 bg-[#FCFAF5] border border-[#26231D]/10 px-4 py-3 -rotate-[2deg] rounded-[2px] shadow-soft"
              >
                <div className="eyebrow text-[10px] text-[#2F4A3C]">The Ketaby Edit</div>
                <div className="reading-text text-[14px] text-[#26231D] mt-0.5">
                  Open access, peer reviewed
                </div>
              </div>
              <div className="absolute bottom-5 left-6 eyebrow text-[9.5px] text-[#2F4A3C]/80">
                Open research. Thoughtful curation.
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="w-full bg-[#EFE8DA] border-y border-[#DBD1BF]">
        <div className="max-w-[1220px] mx-auto px-5 sm:px-8 py-4 flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="font-serif text-[16px] italic text-[#26231D]">
            Independent spirit. Intelligent discovery.
          </div>
          <div className="flex flex-wrap items-center gap-x-8 gap-y-2 text-[11px] font-medium uppercase tracking-[0.13em] text-[#5A5347]">
            <span>Open access</span>
            <span>Curated by subject</span>
            <span>Made for researchers</span>
          </div>
        </div>
      </section>

      <section id="shelves" className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16 md:py-24">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
          <div>
            <div className="eyebrow text-[#2F4A3C] mb-3">A shelf built for curious work</div>
            <h2 className="font-serif text-[34px] sm:text-[42px] font-semibold tracking-[-0.02em] leading-[1.1]">
              Fresh from the open-access shelves
            </h2>
            <p className="reading-text text-[17px] text-[#5A5347] mt-2">
              Peer-reviewed titles from across our subjects — no endless scrolling.
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigateTo('discover')}
            className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold uppercase tracking-[0.08em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[6px] hover:decoration-[#2F4A3C] cursor-pointer"
          >
            <span>View all books</span>
            <ArrowUpRight className="w-4 h-4" />
          </button>
        </div>

        {books.length === 0 ? (
          <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-8 reading-text text-[16px] text-[#5A5347]">
            {booksLoading
              ? 'Loading the shelves…'
              : booksSource === 'offline'
                ? 'Could not reach the Ketaby API — the catalogue is unavailable right now.'
                : 'No books published yet.'}
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-7">
            {featured.map((book) => (
              <BookCard key={book.id} book={book} />
            ))}
          </div>
        )}
      </section>

      {user && (recommendationsLoading || recommendations.length > 0) && (
        <section
          id="for-you"
          className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-24"
        >
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
            <div>
              <div className="eyebrow text-[#2F4A3C] mb-3">Picked for your shelf</div>
              <h2 className="font-serif text-[34px] sm:text-[42px] font-semibold tracking-[-0.02em] leading-[1.1]">
                Recommended for you
              </h2>
              <p className="reading-text text-[17px] text-[#5A5347] mt-2">
                Based on your reading preferences, shelf, ratings and orders.
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigateTo('shelf')}
              className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold uppercase tracking-[0.08em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[6px] hover:decoration-[#2F4A3C] cursor-pointer"
            >
              <span>Tune your preferences</span>
              <ArrowUpRight className="w-4 h-4" />
            </button>
          </div>

          {recommendationsLoading && recommendations.length === 0 ? (
            <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-8 reading-text text-[16px] text-[#5A5347]">
              Curating your next reads…
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-7">
              {recommendations.map((item) => (
                <BookCard
                  key={item.book.id}
                  book={item.book}
                  showRating
                  subline={recommendationSubline(item)}
                />
              ))}
            </div>
          )}
        </section>
      )}

      <section id="concierge" className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-24">
        <div className="bg-[#1E2922] rounded-[6px] p-7 sm:p-11 lg:p-14 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-5 space-y-6">
            <div className="eyebrow text-[#D8BD8A]">Meet your research concierge</div>
            <h2 className="font-serif text-[34px] sm:text-[42px] font-semibold tracking-[-0.02em] leading-[1.08] text-[#F5F0E6]">
              A good recommendation starts with a question.
            </h2>
            <p className="reading-text text-[17px] leading-[1.65] text-[#F5F0E6]/70 max-w-[400px]">
              Describe a topic, method, or research question — Folio will shortlist
              the closest open-access titles.
            </p>
            <button
              type="button"
              onClick={() => navigateTo('concierge')}
              className="inline-flex items-center gap-2 px-7 py-3.5 rounded-[3px] bg-[#D8BD8A] text-[#26231D] text-[12.5px] font-semibold uppercase tracking-[0.09em] hover:bg-[#E4CEA3] transition-colors cursor-pointer"
            >
              <span>Shortlist titles</span>
              <ArrowUpRight className="w-4 h-4" />
            </button>
          </div>

          <div className="lg:col-span-7">
            <ConciergeChat variant="compact" />
          </div>
        </div>
      </section>

      <section className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-24">
        <div className="mb-10">
          <div className="eyebrow text-[#2F4A3C] mb-3">Browse by subject</div>
          <h2 className="font-serif text-[34px] sm:text-[42px] font-semibold tracking-[-0.02em]">
            Explore by field
          </h2>
          <p className="reading-text text-[17px] text-[#5A5347] mt-2">
            Peer-reviewed collections, grouped by what they&apos;re about.
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {visibleShelves.map((shelf) => (
            <button
              key={shelf.id}
              type="button"
              onClick={() => {
                setDiscoverShelfId(shelf.id);
                navigateTo('discover');
              }}
              className="text-left rounded-[4px] border border-[#26231D]/10 p-6 flex flex-col justify-between min-h-[176px] transition-all duration-300 hover:-translate-y-1 hover:shadow-soft cursor-pointer"
              style={{ backgroundColor: shelf.bg }}
            >
              <div className="flex items-center justify-between w-full">
                <span className="font-serif text-[13px] italic text-[#26231D]/70">{shelf.number}</span>
                <div className="flex items-center gap-3">
                  <span className="text-[11px] font-semibold uppercase tracking-[0.09em] text-[#2F4A3C]">
                    {counts[shelf.id]} {counts[shelf.id] === 1 ? 'title' : 'titles'}
                  </span>
                  <ArrowUpRight className="w-4 h-4 text-[#26231D]/70" />
                </div>
              </div>
              <div className="mt-8">
                <div className="font-serif text-[22px] font-semibold tracking-[-0.01em]">{shelf.title}</div>
                <div className="text-[12.5px] text-[#26231D]/70 mt-1.5">{shelf.subtitle}</div>
              </div>
            </button>
          ))}
        </div>
      </section>

      <section id="journal" className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-24">
        <div className="bg-[#26231D] text-[#F5F0E6] rounded-[6px] p-8 sm:p-12 lg:p-14 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <div className="eyebrow text-[#D8BD8A]">{journal.issueLabel}</div>
            <h2 className="font-serif text-[34px] sm:text-[42px] font-semibold tracking-[-0.02em] leading-[1.08]">
              {journal.headline}
            </h2>
            <p className="reading-text text-[17px] leading-[1.65] text-[#F5F0E6]/65 max-w-[430px]">
              {journal.dek}
            </p>
            <button
              type="button"
              onClick={() => setJournalOpen(true)}
              className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold uppercase tracking-[0.08em] text-[#D8BD8A] underline decoration-[#D8BD8A]/30 underline-offset-[6px] hover:decoration-[#D8BD8A] cursor-pointer"
            >
              <span>Read the story</span>
              <ArrowUpRight className="w-4 h-4" />
            </button>
          </div>
          <div className="lg:col-span-6 lg:border-l lg:border-[#F5F0E6]/10 lg:pl-12 space-y-6">
            <div className="font-serif text-[56px] font-medium leading-[0.5] text-[#D8BD8A]">
              &ldquo;
            </div>
            <blockquote className="font-serif text-[26px] sm:text-[33px] font-medium italic tracking-[-0.015em] leading-[1.22] text-[#D8BD8A]">
              {journal.quote}
            </blockquote>
            <div className="eyebrow text-[11px] text-[#F5F0E6]/55">
              {journal.quoteAttribution}
            </div>
          </div>
        </div>
      </section>

      <section className="border-t border-[#DBD1BF]">
        <div className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16 md:py-24 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-4">
            <div className="eyebrow text-[#2F4A3C]">The Ketaby letter</div>
            <h2 className="font-serif text-[34px] sm:text-[44px] font-semibold tracking-[-0.02em] leading-[1.08] text-[#26231D]">
              A good read,
              <br />
              straight to your inbox.
            </h2>
            <p className="reading-text text-[17px] leading-[1.65] text-[#5A5347] max-w-[420px]">
              The occasional reading list, a new perspective, and books we
              can&apos;t stop talking about. Never more noise.
            </p>
          </div>
          <div className="lg:col-span-6">
            {subscribed ? (
              <div className="flex items-center gap-3 bg-[#D5DED2] border border-[#2F4A3C]/20 rounded-[4px] px-6 py-4 text-[14px] font-medium text-[#26231D]">
                <Check className="w-5 h-5 text-[#2F4A3C]" />
                <span>You&apos;re on the list. Look out for Issue 02 soon.</span>
              </div>
            ) : (
              <form onSubmit={submitNewsletter}>
                <div className="flex items-center bg-[#FCFAF5] border border-[#26231D]/20 rounded-[4px] p-1.5 pl-5 focus-within:border-[#2F4A3C] transition-colors">
                  <input
                    type="email"
                    value={newsletterEmail}
                    onChange={(e) => setNewsletterEmail(e.target.value)}
                    placeholder="Your email address"
                    className="flex-1 text-[14px] bg-transparent outline-none min-w-0"
                  />
                  <button
                    type="submit"
                    disabled={subscribing}
                    className="inline-flex items-center gap-2 px-5 sm:px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] shrink-0 cursor-pointer disabled:opacity-60 transition-colors"
                  >
                    <span>{subscribing ? 'Joining…' : 'Count me in'}</span>
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </div>
                {newsletterError && (
                  <p className="text-[12px] text-[#9B3B30] mt-2 pl-2">{newsletterError}</p>
                )}
              </form>
            )}
            <p className="text-[12px] text-[#8A8072] mt-3 pl-1">
              By subscribing, you agree to our Privacy policy. Unsubscribe anytime.
            </p>
          </div>
        </div>
      </section>
    </>
  );
}
