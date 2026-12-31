import { Heart } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice, stockState } from '../lib/books.js';
import BookCover from './BookCover.jsx';
import Stars from './Stars.jsx';

// Grid card used on Home, Discover, Book-detail "stay on this shelf" and
// the reader shelf. (The original App.jsx inlined four near-identical copies.)
export default function BookCard({ book, showRating = false, subline = null }) {
  const { navigateTo, toggleWishlist, wishlist } = useStore();
  if (!book) return null;
  const isWished = wishlist.includes(book.id);
  const stock = stockState(book);

  return (
    <div
      onClick={() => navigateTo('book', book.id)}
      className="group cursor-pointer flex flex-col"
    >
      <div className="relative self-center mb-5 transition-transform duration-300 group-hover:-translate-y-1">
        <BookCover titleLines={book.coverTitle} author={book.author} bgColor={book.coverBg} coverUrl={book.coverUrl} />
        <button
          type="button"
          onClick={(e) => toggleWishlist(book.id, e)}
          aria-label={`Save ${book.title}`}
          className="absolute top-2 right-2 w-8 h-8 rounded-[3px] bg-[#FCFAF5] border border-[#26231D]/15 flex items-center justify-center hover:border-[#7B3E34] transition-colors cursor-pointer z-10"
        >
          <Heart
            className={`w-3.5 h-3.5 ${isWished ? 'fill-[#7B3E34] text-[#7B3E34]' : 'text-[#26231D]'}`}
          />
        </button>
      </div>
      <div className="eyebrow text-[#2F4A3C] mb-1.5">{book.category}</div>
      <h3 className="font-serif text-[19px] font-semibold leading-snug group-hover:text-[#2F4A3C] transition-colors">
        {book.title}
      </h3>
      <div className="flex items-center justify-between mt-1.5 text-[13.5px]">
        <span className="text-[#8A8072]">{book.author}</span>
        <span className="font-semibold text-[#26231D]">{formatPrice(book.price)}</span>
      </div>
      {!book.isEbook && stock.known && stock.tone !== 'ok' && (
        <div
          className={`text-[11px] font-semibold uppercase tracking-[0.06em] mt-1 ${
            stock.tone === 'out' ? 'text-[#9B3B30]' : 'text-[#B08A4F]'
          }`}
        >
          {stock.label}
        </div>
      )}
      {showRating && (
        <div className="text-[11.5px] text-[#8A8072] mt-1.5 flex items-center gap-1.5">
          <Stars rating={book.rating} sizeClass="w-3 h-3" />
          <span>
            {book.rating ?? '—'} · {book.format}
          </span>
        </div>
      )}
      {subline ? (
        <div className="text-[11px] text-[#8A8072] mt-1">{subline}</div>
      ) : (
        book.finishedDate && (
          <div className="text-[11px] text-[#8A8072] mt-1">Finished {book.finishedDate}</div>
        )
      )}
    </div>
  );
}
