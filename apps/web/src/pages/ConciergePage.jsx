import { useMemo } from 'react';
import { ArrowUpRight, Sparkles } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { readingDNA } from '../lib/books.js';
import { conciergePrompts } from '../services/recommend.js';
import ConciergeChat from '../components/ConciergeChat.jsx';

export default function ConciergePage() {
  const {
    books,
    navigateTo,
    sendConciergeMessage,
    setMessages,
    user,
    readingByBookId,
    booksById,
  } = useStore();

  // Suggested questions come from the actual loaded catalogue and are verified
  // to return real books, so they never promise titles we don't carry.
  const prompts = useMemo(() => conciergePrompts(books, 4), [books]);

  const dnaTags = useMemo(() => {
    const tracked = Object.keys(readingByBookId)
      .map((id) => booksById[id])
      .filter(Boolean);
    const dna = readingDNA(tracked);
    return [...dna.genres, ...dna.shelves].slice(0, 4);
  }, [readingByBookId, booksById]);

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16 space-y-9">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-5">
        <div>
          <div className="inline-flex items-center gap-2.5 eyebrow text-[#2F4A3C] mb-3">
            <Sparkles className="w-3.5 h-3.5 fill-[#2F4A3C]" />
            <span>Meet your research concierge</span>
          </div>
          <h1 className="font-serif text-[38px] sm:text-[48px] font-semibold tracking-[-0.02em] leading-[1.06]">
            Describe a topic, method, or field.
          </h1>
          <p className="reading-text text-[17px] text-[#5A5347] mt-3 max-w-[560px] leading-[1.6]">
            Tell Folio what you&apos;re researching and we&apos;ll shortlist the closest
            open-access titles from our catalogue.
          </p>
        </div>

        <button
          type="button"
          onClick={() =>
            setMessages([
              {
                id: 'm1',
                role: 'assistant',
                text:
                  "A fresh conversation. Tell me a field, method, or research problem — thermal modelling, additive manufacturing, AI in production, circular economy — and I will shortlist the closest titles.",
                books: [],
              },
            ])
          }
          className="self-start sm:self-auto px-4 py-2.5 rounded-[3px] border border-[#26231D]/20 bg-[#FCFAF5] text-[12px] font-semibold uppercase tracking-[0.07em] hover:border-[#2F4A3C] hover:text-[#2F4A3C] transition-colors cursor-pointer"
        >
          New conversation
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-9 items-start">
        <aside className="lg:col-span-4 space-y-5">
          <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-6 space-y-4">
            <div className="eyebrow text-[#2F4A3C]">Try asking Folio</div>
            <div className="space-y-2.5">
              {prompts.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => sendConciergeMessage(prompt)}
                  className="w-full text-left px-4 py-3 rounded-[4px] bg-[#F5F0E6] hover:bg-[#EDE5D6] border border-[#DBD1BF] hover:border-[#2F4A3C] text-[13px] font-medium transition-colors flex items-center justify-between gap-2 cursor-pointer"
                >
                  <span>{prompt}</span>
                  <ArrowUpRight className="w-3.5 h-3.5 text-[#2F4A3C] shrink-0" />
                </button>
              ))}
            </div>
          </div>

          <div className="bg-[#EDE5D6] rounded-[6px] border border-[#DBD1BF] p-6 space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-serif text-[17px] font-semibold">Your research DNA</span>
              <button
                type="button"
                onClick={() => navigateTo(user ? 'shelf' : 'signin')}
                className="text-[12px] font-semibold text-[#2F4A3C] hover:underline cursor-pointer"
              >
                {user ? 'View shelf ↗' : 'Sign in ↗'}
              </button>
            </div>
            {dnaTags.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {dnaTags.map((tag) => (
                  <span key={tag} className="px-3 py-1 rounded-[3px] bg-[#FCFAF5] border border-[#DBD1BF] text-[12px] font-medium">
                    {tag}
                  </span>
                ))}
              </div>
            ) : (
              <p className="reading-text text-[15px] text-[#5A5347]">
                {user
                  ? 'Track a few titles on your shelf and your research DNA will appear here.'
                  : 'Sign in and track some titles to build your research DNA.'}
              </p>
            )}
          </div>

          <div className="bg-[#D5DED2] rounded-[6px] border border-[#2F4A3C]/15 p-6 space-y-2">
            <div className="font-serif text-[17px] font-semibold">✦ Better with every chat</div>
            <p className="reading-text text-[15px] text-[#3D372E] leading-[1.55]">
              Click any recommended book to explore its details, save it to your
              shelf, or add it straight to your bag.
            </p>
          </div>
        </aside>

        <div className="lg:col-span-8">
          <ConciergeChat variant="full" />
        </div>
      </div>
    </section>
  );
}
