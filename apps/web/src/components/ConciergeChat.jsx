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
      className={`bg-white rounded-[20px] border-[1.5px] border-[#18181B] overflow-hidden ${
        compact ? '' : 'flex flex-col min-h-[540px] rounded-[24px]'
      }`}
      style={{ boxShadow: '6px 7px 0px #18181B' }}
    >
      <div className="px-6 py-4 border-b border-[#E5E1D8] flex items-center gap-2 text-[#5E2CED] font-bold text-[15px]">
        <Sparkles className="w-4 h-4 fill-[#5E2CED]" />
        <span>Folio concierge</span>
        {!compact && (
          <span className="ml-auto text-[12px] font-medium text-[#71717A]">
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
                className={`bg-[#EBE3FC] text-[#18181B] leading-[1.5] px-4 py-3 rounded-[14px] max-w-[85%] ${
                  compact ? 'text-[13.5px] sm:max-w-[75%]' : 'text-[14px] sm:max-w-[72%] rounded-[16px]'
                }`}
              >
                {msg.text}
              </div>
            </div>
          ) : (
            <div key={msg.id} className="space-y-3">
              <p className={`text-[#3F3F46] ${compact ? 'text-[13.5px]' : 'text-[14px] leading-[1.55]'}`}>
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
                          className="flex items-center gap-3 p-3 rounded-[12px] bg-[#F7F5F0] border border-[#E5E1D8] hover:border-[#5E2CED] text-left transition-colors cursor-pointer"
                        >
                          <div
                            className="w-9 h-12 rounded-[3px] shrink-0 border border-[#18181B]/20"
                            style={{ backgroundColor: book.coverBg }}
                          />
                          <div className="min-w-0">
                            <div className="text-[13px] font-semibold truncate">{book.title}</div>
                            <div className="text-[12px] text-[#71717A] truncate">{book.author}</div>
                          </div>
                        </button>
                      );
                    }
                    return (
                      <div
                        key={book.id}
                        onClick={() => navigateTo('book', book.id)}
                        className="p-3.5 rounded-[14px] bg-[#F7F5F0] border border-[#E5E1D8] hover:border-[#5E2CED] transition-colors flex items-center justify-between gap-3 cursor-pointer"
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
                            <div className="text-[13.5px] font-bold text-[#18181B] truncate">
                              {book.title}
                            </div>
                            <div className="text-[12px] text-[#71717A] truncate">
                              {book.author} · {formatPrice(book.price)}
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            onClick={(e) => toggleWishlist(book.id, e)}
                            aria-label={`Save ${book.title}`}
                            className="w-7 h-7 rounded-full bg-white border border-[#18181B]/20 flex items-center justify-center cursor-pointer"
                          >
                            <Heart
                              className={`w-3.5 h-3.5 ${
                                isWished ? 'fill-[#FF7349] text-[#FF7349]' : 'text-[#18181B]'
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
                            className="px-2.5 py-1 rounded-full bg-[#5E2CED] text-white text-[11px] font-semibold cursor-pointer"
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
          <div className="text-[13px] text-[#71717A] italic">Folio is browsing the shelves...</div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendConciergeMessage();
        }}
        className="px-6 py-4 border-t border-[#E5E1D8] flex items-center gap-3 bg-white"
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
              ? 'text-[#5E2CED] hover:bg-[#EBE3FC]'
              : 'bg-[#5E2CED] text-white hover:bg-[#4E1FD8] transition-colors'
          }`}
        >
          <ArrowUp className="w-4 h-4 stroke-[2.25]" />
        </button>
      </form>
    </div>
  );
}
