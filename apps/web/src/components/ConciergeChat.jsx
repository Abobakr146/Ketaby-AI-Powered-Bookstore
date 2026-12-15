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
      className={`bg-white rounded-[20px] border-[1.5px] border-[#0F1C2E] overflow-hidden ${
        compact ? '' : 'flex flex-col min-h-[540px] rounded-[24px]'
      }`}
      style={{ boxShadow: '6px 7px 0px #0F1C2E' }}
    >
      <div className="px-6 py-4 border-b border-[#DCE3EC] flex items-center gap-2 text-[#1D4ED8] font-bold text-[15px]">
        <Sparkles className="w-4 h-4 fill-[#1D4ED8]" />
        <span>Folio concierge</span>
        {!compact && (
          <span className="ml-auto text-[12px] font-medium text-[#64748B]">
            Thoughtfully matched to your shelf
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
                className={`bg-[#E3ECF9] text-[#0F1C2E] leading-[1.5] px-4 py-3 rounded-[14px] max-w-[85%] ${
                  compact ? 'text-[13.5px] sm:max-w-[75%]' : 'text-[14px] sm:max-w-[72%] rounded-[16px]'
                }`}
              >
                {msg.text}
              </div>
            </div>
          ) : (
            <div key={msg.id} className="space-y-3">
              <p className={`text-[#334155] ${compact ? 'text-[13.5px]' : 'text-[14px] leading-[1.55]'}`}>
                {msg.text}
              </p>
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
                          className="flex items-center gap-3 p-3 rounded-[12px] bg-[#F3F5F8] border border-[#DCE3EC] hover:border-[#1D4ED8] text-left transition-colors cursor-pointer"
                        >
                          <div
                            className="w-9 h-12 rounded-[3px] shrink-0 border border-[#0F1C2E]/20"
                            style={{ backgroundColor: book.coverBg }}
                          />
                          <div className="min-w-0">
                            <div className="text-[13px] font-semibold truncate">{book.title}</div>
                            <div className="text-[12px] text-[#64748B] truncate">{book.author}</div>
                          </div>
                        </button>
                      );
                    }
                    return (
                      <div
                        key={book.id}
                        onClick={() => navigateTo('book', book.id)}
                        className="p-3.5 rounded-[14px] bg-[#F3F5F8] border border-[#DCE3EC] hover:border-[#1D4ED8] transition-colors flex items-center justify-between gap-3 cursor-pointer"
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
                            <div className="text-[13.5px] font-bold text-[#0F1C2E] truncate">
                              {book.title}
                            </div>
                            <div className="text-[12px] text-[#64748B] truncate">
                              {book.author} · {formatPrice(book.price)}
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            onClick={(e) => toggleWishlist(book.id, e)}
                            aria-label={`Save ${book.title}`}
                            className="w-7 h-7 rounded-full bg-white border border-[#0F1C2E]/20 flex items-center justify-center cursor-pointer"
                          >
                            <Heart
                              className={`w-3.5 h-3.5 ${
                                isWished ? 'fill-[#D97706] text-[#D97706]' : 'text-[#0F1C2E]'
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
                            className="px-2.5 py-1 rounded-full bg-[#1D4ED8] text-white text-[11px] font-semibold cursor-pointer"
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
          <div className="text-[13px] text-[#64748B] italic">Folio is browsing the shelves...</div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendConciergeMessage();
        }}
        className="px-6 py-4 border-t border-[#DCE3EC] flex items-center gap-3 bg-white"
      >
        <input
          ref={chatInputRef}
          type="text"
          value={chatInput}
          onChange={(e) => setChatInput(e.target.value)}
          placeholder={
            compact
              ? 'Ask me anything about books...'
              : 'Ask me anything about books, moods, or authors...'
          }
          className="flex-1 text-[14px] bg-transparent outline-none"
        />
        <button
          type="submit"
          aria-label="Send message"
          className={`w-9 h-9 rounded-full flex items-center justify-center cursor-pointer ${
            compact
              ? 'text-[#1D4ED8] hover:bg-[#E3ECF9]'
              : 'bg-[#1D4ED8] text-white hover:bg-[#1E40AF] transition-colors'
          }`}
        >
          <ArrowUp className="w-4 h-4 stroke-[2.25]" />
        </button>
      </form>
    </div>
  );
}
