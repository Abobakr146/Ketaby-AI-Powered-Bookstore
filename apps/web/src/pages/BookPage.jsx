import { useEffect, useState } from 'react';
import { ArrowUpRight, Heart } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice, isUuid, normalizeReview } from '../lib/books.js';
import * as api from '../services/api.js';
import BookCard from '../components/BookCard.jsx';
import BookCover from '../components/BookCover.jsx';
import QuantitySelector from '../components/QuantitySelector.jsx';
import ReviewModal from '../components/ReviewModal.jsx';
import Stars from '../components/Stars.jsx';

export default function BookPage() {
  const {
    activeBook,
    activeBookId,
    books,
    booksSource,
    navigateTo,
    addToBag,
    toggleWishlist,
    wishlist,
    user,
    showToast,
    setPendingSearch,
    readingByBookId,
    setBookStatus,
    clearBookStatus,
    refreshReviews,
  } = useStore();
  const [detailQty, setDetailQty] = useState(1);
  const [reviews, setReviews] = useState([]);
  const [reviewModalOpen, setReviewModalOpen] = useState(false);

  useEffect(() => {
    setDetailQty(1);
    setReviewModalOpen(false);
    if (!activeBook || !isUuid(activeBook.id)) {
      setReviews([]);
      return undefined;
    }
    let cancelled = false;
    api
      .fetchReviews(activeBook.id)
      .then((apiReviews) => {
        if (!cancelled) setReviews(apiReviews.map(normalizeReview));
      })
      .catch(() => {
        if (!cancelled) setReviews([]);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeBookId]);

  if (!activeBook) {
    return (
      <section className="max-w-[560px] mx-auto px-5 py-16 text-center space-y-4">
        <h1 className="text-[26px] font-extrabold">Book not found</h1>
        <p className="text-[14.5px] text-[#52525B]">
          That title isn&apos;t available in the catalogue right now.
        </p>
        <button
          type="button"
          onClick={() => navigateTo('discover')}
          className="px-6 py-3 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] cursor-pointer"
        >
          Browse the shelves
        </button>
      </section>
    );
  }
  const book = activeBook;
  const isWished = wishlist.includes(book.id);
  const displayName = user
    ? `${user.firstName || ''} ${user.lastName || ''}`.trim() || user.username
    : 'Reader';

  const submitReview = async (text) => {
    // Reviews are real backend records: publishing requires a signed-in
    // session (and an API book). Signed-out clicks go to sign-in instead
    // of faking a local-only review.
    if (!user || !isUuid(book.id)) {
      showToast('Sign in to publish a review.');
      navigateTo('signin');
      return;
    }
    const localReview = {
      id: `r-${Date.now()}`,
      author: displayName,
      badge: 'Verified reader',
      rating: 5,
      quote: text,
    };
    setReviews((prev) => [localReview, ...prev]);
    try {
      await api.createReview(book.id, 5, book.title, text);
      refreshReviews().catch(() => {});
      showToast('Review published');
    } catch {
      setReviews((prev) => prev.filter((r) => r.id !== localReview.id));
      showToast('Could not publish your review — please try again.');
    }
  };

  const STATUS_OPTIONS = [
    { id: 'want_to_read', label: 'Want to read' },
    { id: 'currently_reading', label: 'Currently reading' },
    { id: 'read', label: 'Read' },
  ];
  const myStatus = user ? readingByBookId[book.id]?.status || '' : '';
  const myEntry = user ? readingByBookId[book.id] : null;

  const handleStatusClick = async (status) => {
    if (myStatus === status) {
      await clearBookStatus(book.id);
    } else {
      await setBookStatus(book.id, status, myEntry?.rating ?? null, myEntry?.finishedDate ?? null);
    }
  };

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-8 md:py-12 space-y-12">
      <div className="flex items-center gap-2 text-[12.5px] text-[#71717A]">
        <button
          type="button"
          onClick={() => navigateTo('discover')}
          className="hover:text-[#5E2CED] cursor-pointer"
        >
          Discover
        </button>
        <span>/</span>
        <span>{book.genre}</span>
        <span>/</span>
        <span className="text-[#18181B] font-medium">{book.title}</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
        <div className="lg:col-span-5">
          <div
            className="rounded-[24px] p-10 sm:p-12 flex flex-col items-center justify-center gap-6"
            style={{ backgroundColor: book.cardBg }}
          >
            <BookCover
              titleLines={book.coverTitle}
              author={book.author}
              bgColor={book.coverBg}
              coverUrl={book.coverUrl}
              size="lg"
            />
            <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
              {book.category}
            </div>
          </div>
        </div>

        <div className="lg:col-span-7 space-y-5">
          <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#5E2CED]">
            {(book.genre || '').toUpperCase()} · THE KETABY EDIT
          </div>
          <h1 className="text-[38px] sm:text-[46px] font-extrabold tracking-[-0.03em] leading-[1.06]">
            {book.title}
          </h1>
          <div className="text-[15px] text-[#52525B]">
            by <span className="font-semibold text-[#18181B]">{book.author}</span>
          </div>
          <div className="flex items-center gap-2 text-[13.5px]">
            <Stars rating={book.rating} sizeClass="w-4 h-4" />
            <span className="font-bold">{book.rating ?? '—'}</span>
            <span className="text-[#71717A]">· {book.reviewCount} reader reviews</span>
          </div>

          <p className="text-[15.5px] leading-[1.65] text-[#3F3F46] max-w-[540px]">
            {book.description}
          </p>

          <div className="grid grid-cols-3 gap-4 py-4 border-y border-[#E5E1D8] max-w-[460px]">
            <div>
              <div className="text-[10px] font-bold uppercase text-[#71717A]">LANGUAGE</div>
              <div className="text-[14px] font-semibold mt-0.5">{book.language}</div>
            </div>
            <div>
              <div className="text-[10px] font-bold uppercase text-[#71717A]">FORMAT</div>
              <div className="text-[14px] font-semibold mt-0.5">{book.format}</div>
            </div>
            <div>
              <div className="text-[10px] font-bold uppercase text-[#71717A]">LENGTH</div>
              <div className="text-[14px] font-semibold mt-0.5">
                {book.pages ? `${book.pages} pages` : '—'}
              </div>
            </div>
          </div>

          <div className="text-[28px] font-extrabold">{formatPrice(book.price)}</div>

          <div className="flex flex-wrap items-center gap-4">
            <QuantitySelector
              qty={detailQty}
              onDecrease={() => setDetailQty((q) => Math.max(1, q - 1))}
              onIncrease={() => setDetailQty((q) => q + 1)}
            />
            <button
              type="button"
              onClick={() => addToBag(book.id, detailQty)}
              className="flex-1 sm:flex-initial px-8 py-3.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] inline-flex items-center justify-center gap-2 hover:-translate-y-0.5 transition-transform cursor-pointer"
              style={{ boxShadow: '3px 4px 0px #18181B' }}
            >
              <span>Add to bag</span>
              <ArrowUpRight className="w-4 h-4" />
            </button>
          </div>

          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={(e) => toggleWishlist(book.id, e)}
                aria-pressed={isWished}
                className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-[12.5px] font-semibold border-[1.5px] cursor-pointer transition-colors ${
                  isWished
                    ? 'bg-[#FF7349] text-white border-[#18181B]'
                    : 'bg-white text-[#18181B] border-[#E5E1D8] hover:border-[#5E2CED] hover:text-[#5E2CED]'
                }`}
              >
                <Heart className={`w-4 h-4 ${isWished ? 'fill-white text-white' : ''}`} />
                <span>{isWished ? 'Saved to my shelf' : 'Save to my shelf'}</span>
              </button>

              {!user && (
                <button
                  type="button"
                  onClick={() => navigateTo('signin')}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-[12.5px] font-semibold text-[#5E2CED] bg-[#EBE3FC] border-[1.5px] border-[#5E2CED]/25 hover:border-[#5E2CED] transition-colors cursor-pointer"
                >
                  <span>Sign in to track your reading</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            {user && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-bold tracking-[0.06em] uppercase text-[#71717A] mr-1">
                  My shelf
                </span>
                {STATUS_OPTIONS.map((option) => (
                  <button
                    key={option.id}
                    type="button"
                    onClick={() => handleStatusClick(option.id)}
                    className={`px-3.5 py-1.5 rounded-full text-[12.5px] font-semibold border-[1.5px] cursor-pointer transition-colors ${
                      myStatus === option.id
                        ? 'bg-[#5E2CED] text-white border-[#18181B]'
                        : 'bg-white text-[#18181B] border-[#E5E1D8] hover:border-[#5E2CED]'
                    }`}
                  >
                    {option.label}
                  </button>
                ))}
                {myEntry?.rating && (
                  <span className="text-[12px] text-[#71717A]">your rating {myEntry.rating}/5</span>
                )}
              </div>
            )}
          </div>

          <div className="text-[12px] text-[#71717A] space-y-0.5 pt-1">
            <div>In stock · Ships in 1–2 business days</div>
            <div>Free delivery on orders over $40.</div>
            {booksSource === 'api' && isUuid(book.id) && (
              <div className="text-[#5E2CED]">Live from the Ketaby catalogue API.</div>
            )}
          </div>
        </div>
      </div>

      <div className="bg-[#D6FC51] rounded-[20px] p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-4 border border-[#18181B]/10">
        <div className="font-extrabold text-[18px] leading-snug">
          ✦ A little intelligence.
          <br />A very good match.
        </div>
        <p className="text-[14px] text-[#18181B]/85 max-w-[520px]">
          For readers who love reflective stories, fresh perspectives, and a
          slower pace. Your next small shift in the way you see the world.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        <div className="lg:col-span-7 space-y-3">
          <h2 className="text-[22px] font-extrabold">A closer look.</h2>
          <p className="text-[15px] leading-[1.65] text-[#3F3F46]">{book.closerLook}</p>
          <div className="text-[12px] text-[#71717A] pt-2">
            {book.publisher && <div>{book.publisher}</div>}
            {book.isbn && <div>{book.isbn}</div>}
          </div>
        </div>

        <div className="lg:col-span-5 bg-white rounded-[20px] border border-[#E5E1D8] p-6 space-y-3">
          <h3 className="text-[16px] font-extrabold">About {book.author}</h3>
          <p className="text-[14px] leading-[1.6] text-[#52525B]">
            {book.authorBio || `More from ${book.author} — explore the catalogue to find other titles by this author.`}
          </p>
          <button
            type="button"
            onClick={() => {
              setPendingSearch(book.author);
              navigateTo('discover');
            }}
            className="inline-flex items-center gap-1 text-[13px] font-semibold text-[#5E2CED] hover:underline cursor-pointer"
          >
            <span>Explore all books by {book.author.split(' ')[0]}</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h2 className="text-[24px] font-extrabold">A conversation between readers.</h2>
          <button
            type="button"
            onClick={() => setReviewModalOpen(true)}
            className="px-5 py-2.5 rounded-full bg-[#5E2CED] text-white text-[13px] font-semibold border-[1.5px] border-[#18181B] inline-flex items-center gap-1.5 cursor-pointer"
            style={{ boxShadow: '2px 3px 0px #18181B' }}
          >
            <span>Write a review</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>
        {reviews.length === 0 ? (
          <p className="text-[14px] text-[#71717A]">
            No reader notes yet — be the first to share what stayed with you.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {reviews.map((rev) => (
              <div
                key={rev.id}
                className="bg-white rounded-[18px] border border-[#E5E1D8] p-6 flex flex-col justify-between gap-4"
              >
                <div className="space-y-3">
                  <Stars rating={rev.rating} />
                  <p className="text-[13.5px] leading-[1.6] text-[#3F3F46]">{rev.quote}</p>
                </div>
                <div className="text-[12px] text-[#71717A]">
                  {rev.author} · {rev.badge}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="space-y-5">
        <div>
          <h2 className="text-[24px] font-extrabold">Stay on this shelf.</h2>
          <p className="text-[14px] text-[#52525B]">
            More by {book.author}, plus reflective reads from the same shelf.
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {books
            .filter((b) => b.id !== book.id)
            .slice(0, 4)
            .map((related) => (
              <BookCard key={related.id} book={related} />
            ))}
        </div>
      </div>

      <ReviewModal
        open={reviewModalOpen}
        onClose={() => setReviewModalOpen(false)}
        onSubmit={submitReview}
      />
    </section>
  );
}
