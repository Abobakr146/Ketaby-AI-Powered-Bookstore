import { Heart } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice } from '../lib/books.js';
import BookCover from './BookCover.jsx';
import Stars from './Stars.jsx';

// Grid card used on Home, Discover, Book-detail "stay on this shelf" and
// the reader shelf. (The original App.jsx inlined four near-identical copies.)
export default function BookCard({ book, showRating = false, subline = null }) {
  const { navigateTo, toggleWishlist, wishlist } = useStore();
  if (!book) return null;
  const isWished = wishlist.includes(book.id);

  return (
    <div
      onClick={() => navigateTo('book', book.id)}
      className="group cursor-pointer flex flex-col"
    >
      <div
        className="relative rounded-[18px] p-7 flex items-center justify-center mb-4 transition-transform duration-200 group-hover:-translate-y-1"
        style={{ backgroundColor: book.cardBg }}
      >
        <button
          type="button"
          onClick={(e) => toggleWishlist(book.id, e)}
          aria-label={`Save ${book.title}`}
          className="absolute top-3.5 right-3.5 w-8 h-8 rounded-full bg-white border border-[#0F1C2E] flex items-center justify-center hover:scale-105 transition-transform cursor-pointer z-10"
        >
          <Heart
            className={`w-4 h-4 ${isWished ? 'fill-[#D97706] text-[#D97706]' : 'text-[#0F1C2E]'}`}
          />
        </button>
        <BookCover titleLines={book.coverTitle} author={book.author} bgColor={book.coverBg} coverUrl={book.coverUrl} />
      </div>
      <div className="text-[10px] font-bold tracking-[0.06em] uppercase text-[#1D4ED8] mb-1">
        {book.category}
      </div>
      <h3 className="text-[17px] font-bold group-hover:text-[#1D4ED8] transition-colors">
        {book.title}
      </h3>
      <div className="flex items-center justify-between mt-1 text-[14px]">
        <span className="text-[#64748B]">{book.author}</span>
        <span className="font-bold">{formatPrice(book.price)}</span>
      </div>
      {showRating && (
        <div className="text-[11.5px] text-[#64748B] mt-1 flex items-center gap-1">
          <Stars rating={book.rating} sizeClass="w-3 h-3" />
          <span>
            {book.rating ?? '—'} · {book.format}
          </span>
        </div>
      )}
      {subline ? (
        <div className="text-[11px] text-[#64748B] mt-1">{subline}</div>
      ) : (
        book.finishedDate && (
          <div className="text-[11px] text-[#64748B] mt-1">Finished {book.finishedDate}</div>
        )
      )}
    </div>
  );
}
