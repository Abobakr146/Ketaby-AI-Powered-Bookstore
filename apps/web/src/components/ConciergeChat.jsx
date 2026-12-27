import { ArrowUp, Heart, Sparkles } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice } from '../lib/books.js';
import BookCover from './BookCover.jsx';

// Shared Folio concierge chat (home preview = 'compact', concierge page = 'full').
export default function ConciergeChat({ variant = 'full' }) {
  const {
    messages,
    chatInput,
    setChatInput,
    isTyping,
    chatInputRef,
    sendConciergeMessage,
    navigateTo,
    toggleWishlist,
    addToBag,
    wishlist,
  } = useStore();
  const compact = variant === 'compact';

  return (
    <div
      className={`bg-[#FCFAF5] rounded-[6px] border border-[#26231D]/15 overflow-hidden shadow-soft ${
        compact ? '' : 'flex flex-col min-h-[540px]'
      }`}
    >
      <div className="px-6 py-4 border-b border-[#DBD1BF] flex items-center gap-2.5 text-[#26231D]">
        <Sparkles className="w-4 h-4 text-[#2F4A3C]" />
        <span className="font-serif text-[17px] font-semibold">Folio concierge</span>
        {!compact && (
          <span className="ml-auto text-[11px] uppercase tracking-[0.12em] font-medium text-[#8A8072]">
            Matched to the catalogue
          </span>
        )}
      </div>

      <div
        className={
          compact
            ? 'p-5 sm:p-6 space-y-5 max-h-[340px] overflow-y-auto'
            : 'flex-1 p-6 space-y-6 overflow-y-auto max-h-[480px]'
        }
      >
        {messages.map((msg) =>
          msg.role === 'user' ? (
            <div key={msg.id} className="flex justify-end">
              <div
                className={`bg-[#EDE5D6] text-[#26231D] leading-[1.55] px-4 py-3 rounded-[6px] rounded-br-[2px] max-w-[85%] ${
                  compact ? 'text-[13.5px] sm:max-w-[75%]' : 'text-[14px] sm:max-w-[72%]'
                }`}
              >
                {msg.text}
              </div>
            </div>
          ) : (
            <div key={msg.id} className="space-y-3">
              <p className={`text-[#3D372E] ${compact ? 'text-[13.5px]' : 'text-[14px] leading-[1.6]'}`}>
                {msg.text}
              </p>
              {!compact && msg.matchedTerm && (
                <div className="inline-flex items-center px-2.5 py-1 rounded-[3px] bg-[#EDE5D6] text-[11px] font-medium text-[#2F4A3C]">
                  Matched: {msg.matchedTerm}
                </div>
              )}
              {msg.books && msg.books.length > 0 && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {msg.books.map((book) => {
                    const isWished = wishlist.includes(book.id);
                    if (compact) {
                      return (
                        <button
                          key={book.id}
                          type="button"
                          onClick={() => navigateTo('book', book.id)}
                          className="flex items-center gap-3 p-3 rounded-[4px] bg-[#F5F0E6] border border-[#DBD1BF] hover:border-[#2F4A3C] text-left transition-colors cursor-pointer"
                        >
                          <div
                            className="w-9 h-12 rounded-[2px] shrink-0 border border-[#26231D]/20 shadow-book-sm"
                            style={{ backgroundColor: book.coverBg }}
                          />
                          <div className="min-w-0">
                            <div className="font-serif text-[13.5px] font-semibold truncate">{book.title}</div>
                            <div className="text-[11.5px] text-[#8A8072] truncate">{book.author}</div>
                          </div>
                        </button>
                      );
                    }
                    return (
                      <div
                        key={book.id}
                        onClick={() => navigateTo('book', book.id)}
                        className="p-3.5 rounded-[4px] bg-[#F5F0E6] border border-[#DBD1BF] hover:border-[#2F4A3C] transition-colors flex items-center justify-between gap-3 cursor-pointer"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <BookCover
                            titleLines={book.coverTitle}
                            author={book.author}
                            bgColor={book.coverBg}
                            coverUrl={book.coverUrl}
                            size="xs"
                          />
                          <div className="min-w-0">
                            <div className="font-serif text-[14px] font-semibold text-[#26231D] truncate">
                              {book.title}
                            </div>
                            <div className="text-[11.5px] text-[#8A8072] truncate">
                              {book.author} · {formatPrice(book.price)}
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            onClick={(e) => toggleWishlist(book.id, e)}
                            aria-label={`Save ${book.title}`}
                            className="w-7 h-7 rounded-[3px] bg-[#FCFAF5] border border-[#26231D]/15 flex items-center justify-center hover:border-[#7B3E34] cursor-pointer"
                          >
                            <Heart
                              className={`w-3.5 h-3.5 ${
                                isWished ? 'fill-[#7B3E34] text-[#7B3E34]' : 'text-[#26231D]'
                              }`}
                            />
                          </button>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              addToBag(book.id, 1);
                            }}
                            aria-label={`Add ${book.title} to bag`}
                            className="px-2.5 py-1.5 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[10.5px] font-semibold uppercase tracking-[0.05em] hover:bg-[#243A2E] cursor-pointer"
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
          <div className="reading-text text-[14px] text-[#8A8072] italic">
            Folio is browsing the shelves...
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendConciergeMessage();
        }}
        className="px-6 py-4 border-t border-[#DBD1BF] flex items-center gap-3 bg-[#FCFAF5]"
      >
        <input
          ref={chatInputRef}
          type="text"
          value={chatInput}
          onChange={(e) => setChatInput(e.target.value)}
          placeholder={
            compact
              ? 'Ask about a subject, method, or field...'
              : 'Ask about a subject, method, or research question...'
          }
          className="flex-1 text-[14px] bg-transparent outline-none placeholder:text-[#8A8072]"
        />
        <button
          type="submit"
          aria-label="Send message"
          className="w-9 h-9 rounded-[3px] flex items-center justify-center cursor-pointer bg-[#2F4A3C] text-[#F5F0E6] hover:bg-[#243A2E] transition-colors"
        >
          <ArrowUp className="w-4 h-4 stroke-[2]" />
        </button>
      </form>
    </div>
  );
}
