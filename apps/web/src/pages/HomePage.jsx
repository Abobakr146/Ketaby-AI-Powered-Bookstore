import { useState } from 'react';
import { ArrowRight, ArrowUpRight, Check } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { MOODS } from '../data/content.js';
import BookCard from '../components/BookCard.jsx';
import BookCover from '../components/BookCover.jsx';
import ConciergeChat from '../components/ConciergeChat.jsx';
import * as api from '../services/api.js';

export default function HomePage() {
  const { books, booksSource, booksLoading, navigateTo, setJournalOpen, setDiscoverMoodId, journal } =
    useStore();
  const [newsletterEmail, setNewsletterEmail] = useState('');
  const [subscribed, setSubscribed] = useState(false);
  const [newsletterError, setNewsletterError] = useState('');
  const [subscribing, setSubscribing] = useState(false);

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

  const heroBooks = books.slice(0, 2);

  return (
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
                {heroBooks[0] && (
                  <div className="-rotate-[8deg] -mr-5 z-10 hover:rotate-[-5deg] transition-transform duration-300">
                    <BookCover
                      titleLines={heroBooks[0].coverTitle}
                      author={heroBooks[0].author}
                      bgColor={heroBooks[0].coverBg}
                      coverUrl={heroBooks[0].coverUrl}
                      size="hero"
                    />
                  </div>
                )}
                {heroBooks[1] && (
                  <div className="rotate-[6deg] z-20 translate-y-2 hover:rotate-[3deg] transition-transform duration-300">
                    <BookCover
                      titleLines={heroBooks[1].coverTitle}
                      author={heroBooks[1].author}
                      bgColor={heroBooks[1].coverBg}
                      coverUrl={heroBooks[1].coverUrl}
                      size="hero"
                    />
                  </div>
                )}
                {heroBooks.length === 0 && (
                  <div className="text-[13px] font-semibold text-[#18181B]/70 text-center max-w-[240px]">
                    {booksLoading
                      ? 'Loading the shelves…'
                      : booksSource === 'offline'
                        ? 'Catalogue unavailable — start the API to browse books.'
                        : 'No books published yet.'}
                  </div>
                )}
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

      <section id="shelves" className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16 md:py-20">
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

        {books.length === 0 ? (
          <div className="bg-white rounded-[18px] border border-[#E5E1D8] p-8 text-[14px] text-[#52525B]">
            {booksLoading
              ? 'Loading the shelves…'
              : booksSource === 'offline'
                ? 'Could not reach the Ketaby API — the catalogue is unavailable right now.'
                : 'No books published yet.'}
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {books.slice(0, 4).map((book) => (
              <BookCard key={book.id} book={book} />
            ))}
          </div>
        )}
      </section>

      <section id="concierge" className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-20">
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
            <ConciergeChat variant="compact" />
          </div>
        </div>
      </section>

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
                setDiscoverMoodId(mood.id);
                navigateTo('discover');
              }}
              className="text-left rounded-[16px] border-[1.5px] border-[#18181B] p-6 flex flex-col justify-between min-h-[168px] transition-transform hover:-translate-y-1 cursor-pointer"
              style={{ backgroundColor: mood.bg, boxShadow: '4px 5px 0px #18181B' }}
            >
              <div className="flex items-center justify-between w-full">
                <span className="text-[12px] font-bold">{mood.number}</span>
                <ArrowUpRight className="w-4 h-4" />
              </div>
              <div className="mt-8">
                <div className="text-[20px] font-extrabold tracking-tight">{mood.title}</div>
                <div className="text-[13px] text-[#18181B]/80 mt-1">{mood.subtitle}</div>
              </div>
            </button>
          ))}
        </div>
      </section>

      <section id="journal" className="max-w-[1220px] mx-auto px-5 sm:px-8 pb-16 md:pb-20">
        <div className="bg-[#141418] text-white rounded-[28px] p-8 sm:p-12 lg:p-14 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-5">
            <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#D6FC51]">
              {journal.issueLabel}
            </div>
            <h2 className="text-[34px] sm:text-[42px] font-extrabold tracking-[-0.025em] leading-[1.08]">
              {journal.headline}
            </h2>
            <p className="text-[15px] leading-[1.6] text-[#A1A1AA] max-w-[420px]">{journal.dek}</p>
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
              {journal.quote}
            </blockquote>
            <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#C8BAFA]">
              {journal.quoteAttribution}
            </div>
          </div>
        </div>
      </section>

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
              <form onSubmit={submitNewsletter}>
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
                    disabled={subscribing}
                    className="inline-flex items-center gap-2 px-5 sm:px-6 py-3 rounded-full bg-[#5E2CED] text-white text-[13.5px] font-semibold hover:bg-[#4E1FD8] shrink-0 cursor-pointer disabled:opacity-60"
                  >
                    <span>{subscribing ? 'Joining…' : 'Count me in'}</span>
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </div>
                {newsletterError && (
                  <p className="text-[12px] text-red-600 mt-2 pl-3">{newsletterError}</p>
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
  );
}
