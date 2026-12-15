import { useMemo } from 'react';
import { ArrowUpRight, Sparkles } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { readingDNA } from '../lib/books.js';
import ConciergeChat from '../components/ConciergeChat.jsx';

const PROMPTS = [
  'Something hopeful like The Midnight Library',
  'A quiet, slow-paced weekend read',
  'Essays on creativity & noticing',
  'A character-driven story about starting over',
];

export default function ConciergePage() {
  const { navigateTo, sendConciergeMessage, setMessages, user, readingByBookId, booksById } =
    useStore();

  const dnaTags = useMemo(() => {
    const tracked = Object.keys(readingByBookId)
      .map((id) => booksById[id])
      .filter(Boolean);
    const dna = readingDNA(tracked);
    return [...dna.genres, ...dna.moods].slice(0, 4);
  }, [readingByBookId, booksById]);

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8] mb-2">
            <Sparkles className="w-3.5 h-3.5 fill-[#1D4ED8]" />
            <span>MEET YOUR AI BOOK CONCIERGE</span>
          </div>
          <h1 className="text-[36px] sm:text-[44px] font-extrabold tracking-[-0.03em] leading-[1.06]">
            Tell Folio what you&apos;re in the mood for.
          </h1>
          <p className="text-[15px] text-[#475569] mt-2 max-w-[540px]">
            A feeling, a favorite book, a rainy afternoon—describe what you&apos;re
            looking for and we&apos;ll curate a shelf just for you.
          </p>
        </div>

        <button
          type="button"
          onClick={() =>
            setMessages([
              {
                id: 'm1',
                role: 'assistant',
                text: 'A fresh conversation. Tell me a mood, a favourite author, or a book you loved — and I will find your next read.',
                books: [],
              },
            ])
          }
          className="self-start sm:self-auto px-4 py-2 rounded-full border border-[#0F1C2E] bg-white text-[13px] font-semibold hover:bg-[#E6ECF3] transition-colors cursor-pointer"
        >
          New conversation
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <aside className="lg:col-span-4 space-y-5">
          <div className="bg-white rounded-[20px] border border-[#DCE3EC] p-6 space-y-4">
            <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8]">
              TRY ASKING FOLIO
            </div>
            <div className="space-y-2.5">
              {PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => sendConciergeMessage(prompt)}
                  className="w-full text-left px-4 py-3 rounded-[12px] bg-[#F3F5F8] hover:bg-[#E3ECF9] border border-[#DCE3EC] hover:border-[#1D4ED8] text-[13px] font-medium transition-colors flex items-center justify-between gap-2 cursor-pointer"
                >
                  <span>{prompt}</span>
                  <ArrowUpRight className="w-3.5 h-3.5 text-[#1D4ED8] shrink-0" />
                </button>
              ))}
            </div>
          </div>

          <div className="bg-[#E3ECF9] rounded-[20px] border border-[#0F1C2E]/10 p-6 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[14px] font-extrabold">Your reading DNA</span>
              <button
                type="button"
                onClick={() => navigateTo(user ? 'shelf' : 'signin')}
                className="text-[12px] font-semibold text-[#1D4ED8] hover:underline cursor-pointer"
              >
                {user ? 'View shelf ↗' : 'Sign in ↗'}
              </button>
            </div>
            {dnaTags.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {dnaTags.map((tag) => (
                  <span key={tag} className="px-3 py-1 rounded-full bg-white text-[12px] font-medium">
                    {tag}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-[12.5px] text-[#475569]">
                {user
                  ? 'Track a few books on your shelf and your DNA will appear here.'
                  : 'Sign in and track some books to build your reading DNA.'}
              </p>
            )}
          </div>

          <div className="bg-[#F5C451] rounded-[20px] border border-[#0F1C2E]/15 p-6 space-y-2">
            <div className="font-extrabold text-[15px]">✦ Better with every chat</div>
            <p className="text-[13px] text-[#0F1C2E]/85 leading-[1.5]">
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
