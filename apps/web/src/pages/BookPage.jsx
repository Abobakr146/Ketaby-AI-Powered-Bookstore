import { useEffect, useState } from 'react';
import { ArrowUpRight, BookOpen, Heart, Flag, Pencil, ThumbsUp, Trash2 } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import {
  formatPrice,
  isUuid,
  normalizeReview,
  relatedBooksFor,
  stockState,
  FREE_DELIVERY_THRESHOLD,
} from '../lib/books.js';
import * as api from '../services/api.js';
import { describeRecommendationReason } from '../lib/recommendations.js';
import {
  filterReviewsByKeyword,
  normalizeReviewSummary,
} from '../lib/reviewSummary.js';
import BookCard from '../components/BookCard.jsx';
import BookCover from '../components/BookCover.jsx';
import QuantitySelector from '../components/QuantitySelector.jsx';
import RatingSummary from '../components/RatingSummary.jsx';
import ReviewModal from '../components/ReviewModal.jsx';
import ReviewSummaryCard from '../components/ReviewSummaryCard.jsx';
import Stars from '../components/Stars.jsx';

export default function BookPage() {
  const {
    activeBook,
    activeBookId,
    books,
    navigateTo,
    openReader,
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
    refreshBooks,
    myReviews,
  } = useStore();
  const [detailQty, setDetailQty] = useState(1);
  const [reviews, setReviews] = useState([]);
  const [reviewsLoading, setReviewsLoading] = useState(true);
  const [reviewSummary, setReviewSummary] = useState(null);
  const [reviewSummaryLoading, setReviewSummaryLoading] = useState(false);
  const [reviewSummaryVersion, setReviewSummaryVersion] = useState(0);
  const [activeKeyword, setActiveKeyword] = useState(null);
  const [ratingFilter, setRatingFilter] = useState(null);
  const [reviewSort, setReviewSort] = useState('newest');
  const [reviewModalOpen, setReviewModalOpen] = useState(false);
  const [editingReview, setEditingReview] = useState(null);
  const [reviewError, setReviewError] = useState('');
  const [reviewSubmitting, setReviewSubmitting] = useState(false);
  const [descriptionExpanded, setDescriptionExpanded] = useState(false);
  const [personalPreview, setPersonalPreview] = useState('');
  const [whyRecommended, setWhyRecommended] = useState(null);
  const [forYouLoading, setForYouLoading] = useState(false);

  // Reset per-book UI state when navigating to another title.
  useEffect(() => {
    setDetailQty(1);
    setReviewModalOpen(false);
    setEditingReview(null);
    setReviewError('');
    setDescriptionExpanded(false);
    setRatingFilter(null);
    setReviewSort('newest');
    setReviewSummary(null);
    setActiveKeyword(null);
    setPersonalPreview('');
    setWhyRecommended(null);
    setForYouLoading(false);
  }, [activeBookId]);

  // Personalized preview + "why recommended" for signed-in readers. Both
  // are progressive: the page renders normally if the AI backends are off.
  useEffect(() => {
    if (!user || !activeBookId || !isUuid(activeBookId)) {
      setPersonalPreview('');
      setWhyRecommended(null);
      setForYouLoading(false);
      return undefined;
    }
    let cancelled = false;
    setPersonalPreview('');
    setWhyRecommended(null);
    setForYouLoading(true);
    Promise.allSettled([
      api.fetchPersonalizedPreview(activeBookId),
      api.fetchWhyRecommended(activeBookId),
    ])
      .then(([previewResult, whyResult]) => {
        if (cancelled) return;
        if (previewResult.status === 'fulfilled') {
          setPersonalPreview(previewResult.value?.preview || '');
        }
        if (
          whyResult.status === 'fulfilled' &&
          whyResult.value?.explanation
        ) {
          setWhyRecommended(whyResult.value);
        }
      })
      .finally(() => {
        if (!cancelled) setForYouLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeBookId, user?.id]);

  const loadReviews = async (bookId, options = {}) => {
    const { rating = ratingFilter, sort = reviewSort } = options;
    if (!bookId || !isUuid(bookId)) {
      setReviews([]);
      setReviewsLoading(false);
      return;
    }
    setReviewsLoading(true);
    try {
      const apiReviews = await api.fetchReviews(bookId, { rating, sort });
      setReviews(apiReviews.map((r) => normalizeReview(r, user?.id)));
    } catch {
      setReviews([]);
    } finally {
      setReviewsLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    if (!activeBook || !isUuid(activeBook.id)) {
      setReviews([]);
      setReviewsLoading(false);
      return undefined;
    }
    setReviewsLoading(true);
    api
      .fetchReviews(activeBook.id, { rating: ratingFilter, sort: reviewSort })
      .then((apiReviews) => {
        if (!cancelled) setReviews(apiReviews.map((r) => normalizeReview(r, user?.id)));
      })
      .catch(() => {
        if (!cancelled) setReviews([]);
      })
      .finally(() => {
        if (!cancelled) setReviewsLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeBookId, ratingFilter, reviewSort, user?.id]);

  // AI review summary + keyword themes. Progressive: the page renders fine
  // when summaries are disabled or the request fails.
  useEffect(() => {
    let cancelled = false;
    if (!activeBookId || !isUuid(activeBookId)) {
      setReviewSummary(null);
      setReviewSummaryLoading(false);
      return undefined;
    }
    setReviewSummary(null);
    setReviewSummaryLoading(true);
    api
      .fetchReviewSummary(activeBookId)
      .then((payload) => {
        if (!cancelled) setReviewSummary(normalizeReviewSummary(payload));
      })
      .catch(() => {
        if (!cancelled) setReviewSummary(null);
      })
      .finally(() => {
        if (!cancelled) setReviewSummaryLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeBookId, reviewSummaryVersion]);

  if (!activeBook) {
    return (
      <section className="max-w-[560px] mx-auto px-5 py-20 text-center space-y-5">
        <h1 className="font-serif text-[32px] font-semibold">Book not found</h1>
        <p className="reading-text text-[17px] text-[#5A5347]">
          That book isn&apos;t available in the catalog right now.
        </p>
        <button
          type="button"
          onClick={() => navigateTo('discover')}
          className="px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer"
        >
          Browse the shelves
        </button>
      </section>
    );
  }
  const book = activeBook;
  const isLongDescription = (book.description || '').length > 240;
  const isWished = wishlist.includes(book.id);
  const isEbook = Boolean(book.isEbook);
  const stock = stockState(book);
  const maxQty = isEbook ? 1 : stock.known && stock.available ? book.stock : 1;
  const myReview = user
    ? myReviews.find((r) => String(r.bookId) === String(book.id))
    : null;
  const visibleReviews = filterReviewsByKeyword(reviews, activeKeyword);
  const handleSelectKeyword = (keyword) => {
    setActiveKeyword((current) =>
      current && current.label === keyword.label ? null : keyword
    );
  };

  const openWriteModal = () => {
    if (!user || !isUuid(book.id)) {
      showToast('Sign in to publish a review.');
      navigateTo('signin');
      return;
    }
    setEditingReview(myReview || null);
    setReviewError('');
    setReviewModalOpen(true);
  };

  const submitReview = async ({ rating, title, body }) => {
    if (!user || !isUuid(book.id)) {
      setReviewError('Sign in to publish a review.');
      return;
    }
    const wasEditing = Boolean(editingReview);
    setReviewSubmitting(true);
    setReviewError('');
    try {
      const saved = editingReview
        ? await api.updateReview(editingReview.id, rating, title, body)
        : await api.createReview(book.id, rating, title, body);
      setReviewModalOpen(false);
      setEditingReview(null);
      setRatingFilter(null);
      await Promise.allSettled([refreshBooks(), refreshReviews(), loadReviews(book.id, { rating: null })]);
      setReviewSummaryVersion((version) => version + 1);
      const status = saved?.status || 'PUBLISHED';
      if (status === 'PENDING') {
        showToast(wasEditing ? 'Review updated — sent for moderation' : 'Review sent for moderation');
      } else if (status === 'REJECTED') {
        showToast('Review not published — please revise it');
      } else {
        showToast(wasEditing ? 'Review updated' : 'Review published');
      }
    } catch (err) {
      setReviewError(err.message || 'Could not publish your review — please try again.');
    } finally {
      setReviewSubmitting(false);
    }
  };

  const handleDeleteReview = async () => {
    if (!myReview || !window.confirm('Delete your review of this book?')) return;
    try {
      await api.deleteReview(myReview.id);
      await Promise.allSettled([refreshBooks(), refreshReviews(), loadReviews(book.id)]);
      setReviewSummaryVersion((version) => version + 1);
      showToast('Review deleted');
    } catch (err) {
      showToast(err.message || 'Could not delete your review.');
    }
  };

  const handleReportReview = async (review) => {
    if (!user) {
      showToast('Sign in to report a review.');
      navigateTo('signin');
      return;
    }
    try {
      await api.reportReview(review.id, 'Reported by reader');
      await Promise.allSettled([refreshBooks(), loadReviews(book.id)]);
      setReviewSummaryVersion((version) => version + 1);
      showToast('Review sent to moderation');
    } catch (err) {
      showToast(err.message || 'Could not report this review.');
    }
  };

  const handleToggleHelpful = async (review) => {
    if (!user) {
      showToast('Sign in to mark a review as helpful.');
      navigateTo('signin');
      return;
    }
    try {
      const result = await api.toggleReviewHelpful(review.id);
      setReviews((prev) =>
        prev.map((r) =>
          r.id === review.id
            ? {
                ...r,
                helpfulCount: result.helpfulCount,
                viewerMarkedHelpful: result.markedHelpful,
              }
            : r
        )
      );
    } catch (err) {
      showToast(err.message || 'Could not update your vote.');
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
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-16">
      <div className="flex items-center gap-2 text-[12px] text-[#8A8072]">
        <button
          type="button"
          onClick={() => navigateTo('discover')}
          className="hover:text-[#2F4A3C] cursor-pointer"
        >
          Discover
        </button>
        <span>/</span>
        <span>{book.genre}</span>
        <span>/</span>
        <span className="text-[#26231D] font-medium">{book.title}</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-start">
        <div className="lg:col-span-5">
          <div
            className="rounded-[6px] border border-[#26231D]/10 p-10 sm:p-14 flex flex-col items-center justify-center gap-7"
            style={{ backgroundColor: book.cardBg }}
          >
            <BookCover
              titleLines={book.coverTitle}
              author={book.author}
              bgColor={book.coverBg}
              coverUrl={book.coverUrl}
              size="lg"
            />
            <div className="eyebrow text-[#2F4A3C]">
              {book.category}
            </div>
          </div>
        </div>

        <div className="lg:col-span-7 space-y-6 lg:pl-4">
          <div className="eyebrow text-[#2F4A3C]">
            {(book.genre || '').toUpperCase()} · The Ketaby Edit
          </div>
          <h1 className="font-serif text-[40px] sm:text-[50px] font-semibold tracking-[-0.02em] leading-[1.05]">
            {book.title}
          </h1>
          <div className="reading-text text-[18px] text-[#5A5347]">
            by <span className="font-medium italic text-[#26231D]">{book.author}</span>
          </div>
          <div className="flex items-center gap-2 text-[13px]">
            <Stars rating={book.rating} sizeClass="w-4 h-4" />
            <span className="font-semibold">{book.rating !== null ? book.rating.toFixed(1) : '—'}</span>
            <span className="text-[#8A8072]">· {book.reviewCount} reader {book.reviewCount === 1 ? 'review' : 'reviews'}</span>
          </div>

          <div className="max-w-[560px] space-y-2">
            <p
              className={`reading-text text-[18px] leading-[1.7] text-[#3D372E] ${
                isLongDescription && !descriptionExpanded ? 'line-clamp-3' : ''
              }`}
            >
              {book.description}
            </p>
            {isLongDescription && (
              <button
                type="button"
                onClick={() => setDescriptionExpanded((v) => !v)}
                aria-expanded={descriptionExpanded}
                className="text-[11.5px] font-semibold uppercase tracking-[0.07em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[5px] hover:decoration-[#2F4A3C] cursor-pointer"
              >
                {descriptionExpanded ? 'See less' : 'See more'}
              </button>
            )}
          </div>

          <div className="grid grid-cols-3 gap-4 py-5 border-y border-[#DBD1BF] max-w-[480px]">
            <div>
              <div className="eyebrow text-[9.5px] text-[#8A8072]">Language</div>
              <div className="text-[14px] font-medium mt-1.5">{book.language}</div>
            </div>
            <div>
              <div className="eyebrow text-[9.5px] text-[#8A8072]">Format</div>
              <div className="text-[14px] font-medium mt-1.5">{book.format}</div>
            </div>
            <div>
              <div className="eyebrow text-[9.5px] text-[#8A8072]">Subjects</div>
              <div className="text-[14px] font-medium mt-1.5" title={(book.subjects || []).join(', ')}>
                {book.genre || (book.subjects || [])[0] || '—'}
                {(book.subjects || []).length > 1 && (
                  <span className="text-[12px] text-[#8A8072]">
                    {' '}
                    +{book.subjects.length - 1}
                  </span>
                )}
              </div>
            </div>
          </div>

          {user && (forYouLoading || personalPreview || whyRecommended?.explanation) && (
            <div className="bg-[#EDE5D6] border border-[#DBD1BF] rounded-[5px] p-5 space-y-3 max-w-[560px]">
              <div className="eyebrow text-[10px] text-[#2F4A3C]">A preview for you</div>
              {personalPreview ? (
                <p className="reading-text text-[16px] leading-[1.7] text-[#3D372E]">
                  {personalPreview}
                </p>
              ) : forYouLoading ? (
                <p className="reading-text text-[15px] text-[#8A8072]">
                  Writing your personal preview…
                </p>
              ) : null}
              {whyRecommended?.explanation && (
                <div className="pt-3 border-t border-[#DBD1BF] space-y-2">
                  <div className="eyebrow text-[10px] text-[#2F4A3C]">
                    Why it&apos;s recommended
                  </div>
                  <p className="reading-text text-[15px] leading-[1.65] text-[#3D372E]">
                    {whyRecommended.explanation}
                  </p>
                  {(whyRecommended.reasons || []).length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {whyRecommended.reasons.slice(0, 3).map((reason, index) => {
                        const label = describeRecommendationReason(reason);
                        if (!label) return null;
                        return (
                          <span
                            key={`${reason.reasonType}-${index}`}
                            className="px-2.5 py-1 rounded-[3px] bg-[#FCFAF5] border border-[#DBD1BF] text-[11px] font-medium text-[#5A5347]"
                          >
                            {label}
                          </span>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="font-serif text-[32px] font-semibold">{formatPrice(book.price)}</div>

          {isEbook ? (
            <div className="inline-flex items-center gap-1.5 text-[12px] font-semibold uppercase tracking-[0.06em] text-[#2F4A3C]">
              <BookOpen className="w-3.5 h-3.5" />
              <span>Ebook · Instant access in your library</span>
            </div>
          ) : (
            stock.known && (
              <div
                className={`text-[12px] font-semibold uppercase tracking-[0.06em] ${
                  stock.tone === 'out'
                    ? 'text-[#9B3B30]'
                    : stock.tone === 'low'
                    ? 'text-[#B08A4F]'
                    : 'text-[#3F6650]'
                }`}
              >
                {stock.label}
              </div>
            )
          )}

          <div className="flex flex-wrap items-center gap-4">
            {!isEbook && (
              <QuantitySelector
                qty={detailQty}
                onDecrease={() => setDetailQty((q) => Math.max(1, q - 1))}
                onIncrease={() => setDetailQty((q) => Math.min(maxQty, q + 1))}
              />
            )}
            <button
              type="button"
              onClick={() => addToBag(book.id, isEbook ? 1 : detailQty)}
              disabled={!isEbook && !stock.available}
              className={`flex-1 sm:flex-initial px-8 py-3.5 rounded-[3px] text-[12.5px] font-semibold uppercase tracking-[0.08em] inline-flex items-center justify-center gap-2 transition-colors ${
                isEbook || stock.available
                  ? 'bg-[#2F4A3C] text-[#F5F0E6] hover:bg-[#243A2E] cursor-pointer'
                  : 'bg-[#DBD1BF] text-[#8A8072] cursor-not-allowed'
              }`}
            >
              <span>
                {isEbook ? 'Buy ebook' : stock.available ? 'Add to bag' : 'Out of stock'}
              </span>
              {(isEbook || stock.available) && <ArrowUpRight className="w-4 h-4" />}
            </button>
          </div>

          {book.readerAccess?.canRead ? (
            <button
              type="button"
              onClick={() => openReader(book.id)}
              className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-[3px] bg-[#D8BD8A] text-[#1E2922] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#C9AB74] transition-colors cursor-pointer"
            >
              <BookOpen className="w-4 h-4" />
              <span>
                {book.readerAccess.progressPage
                  ? `Continue reading · page ${book.readerAccess.progressPage}`
                  : book.readerAccess.progressBps > 0
                    ? `Continue reading · ${Math.round(book.readerAccess.progressBps / 100)}%`
                    : 'Read in your library'}
              </span>
            </button>
          ) : book.readerAccess?.owned ? (
            <div className="flex flex-wrap items-center gap-3 text-[12px] text-[#5A5347]">
              <span>In your library — your edition is being prepared.</span>
              <button
                type="button"
                onClick={() => navigateTo('library')}
                className="font-semibold uppercase tracking-[0.06em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[4px] hover:decoration-[#2F4A3C] cursor-pointer"
              >
                Open library
              </button>
            </div>
          ) : isEbook ? (
            <p className="text-[12px] text-[#5A5347]">
              {user
                ? 'Buy once — this ebook is added to your library, ready to read in the browser.'
                : 'Sign in when you buy — your ebook is saved to your library.'}
            </p>
          ) : book.readerAccess?.hasPdf ? (
            <p className="text-[12px] text-[#5A5347]">
              {user
                ? 'This edition includes an in-browser PDF. It unlocks with your purchase.'
                : 'This edition includes an in-browser PDF. Sign in when you buy to read it here.'}
            </p>
          ) : null}

          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={(e) => toggleWishlist(book.id, e)}
                aria-pressed={isWished}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-[3px] text-[12px] font-semibold uppercase tracking-[0.05em] border cursor-pointer transition-colors ${
                  isWished
                    ? 'bg-[#7B3E34] text-[#FCFAF5] border-[#7B3E34]'
                    : 'bg-[#FCFAF5] text-[#26231D] border-[#26231D]/20 hover:border-[#2F4A3C] hover:text-[#2F4A3C]'
                }`}
              >
                <Heart className={`w-3.5 h-3.5 ${isWished ? 'fill-[#FCFAF5] text-[#FCFAF5]' : ''}`} />
                <span>{isWished ? 'Saved to my shelf' : 'Save to my shelf'}</span>
              </button>

              {!user && (
                <button
                  type="button"
                  onClick={() => navigateTo('signin')}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-[3px] text-[12px] font-semibold text-[#2F4A3C] bg-[#EDE5D6] border border-[#2F4A3C]/20 hover:border-[#2F4A3C] transition-colors cursor-pointer"
                >
                  <span>Sign in to track your reading</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            {user && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="eyebrow text-[10px] text-[#8A8072] mr-1">
                  My shelf
                </span>
                {STATUS_OPTIONS.map((option) => (
                  <button
                    key={option.id}
                    type="button"
                    onClick={() => handleStatusClick(option.id)}
                    className={`px-3.5 py-2 rounded-[3px] text-[12px] font-semibold border cursor-pointer transition-colors ${
                      myStatus === option.id
                        ? 'bg-[#2F4A3C] text-[#F5F0E6] border-[#2F4A3C]'
                        : 'bg-[#FCFAF5] text-[#26231D] border-[#26231D]/20 hover:border-[#2F4A3C]'
                    }`}
                  >
                    {option.label}
                  </button>
                ))}
                {myEntry?.rating && (
                  <span className="text-[12px] text-[#8A8072]">your rating {myEntry.rating}/5</span>
                )}
              </div>
            )}

            {user && myStatus === 'read' && !myReview && (
              <div className="flex flex-wrap items-center justify-between gap-3 bg-[#D5DED2] border border-[#2F4A3C]/15 rounded-[4px] px-4 py-3">
                <span className="text-[13px] text-[#3D372E]">
                  Finished this book? Leave a note for the next reader.
                </span>
                <button
                  type="button"
                  onClick={openWriteModal}
                  className="text-[11.5px] font-semibold uppercase tracking-[0.07em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[4px] hover:decoration-[#2F4A3C] cursor-pointer"
                >
                  Write a review ↗
                </button>
              </div>
            )}
          </div>

          <div className="text-[12px] text-[#8A8072] space-y-1 pt-1">
            {isEbook ? (
              <>
                <div>Instant access in your library after checkout.</div>
                <div>Read in the browser — your place is saved automatically.</div>
              </>
            ) : (
              <>
                <div>
                  {stock.available
                    ? `${stock.label} · Ships in 1–2 business days`
                    : 'Currently unavailable · Check back soon'}
                </div>
                <div>Free delivery on orders over {formatPrice(FREE_DELIVERY_THRESHOLD)}.</div>
              </>
            )}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10">
        <div className="lg:col-span-7 space-y-4">
          <h2 className="font-serif text-[28px] font-semibold">A closer look.</h2>
          <p className="reading-text text-[18px] leading-[1.75] text-[#3D372E]">{book.closerLook}</p>
          <div className="text-[12px] text-[#8A8072] pt-2 space-y-1">
            {book.publisher && <div>{book.publisher}</div>}
            {book.isbn && <div>{book.isbn}</div>}
            {book.subjects && book.subjects.length > 0 && (
              <div className="pt-2">
                <div className="eyebrow text-[9.5px] mb-1">Subjects</div>
                <div className="leading-relaxed">{book.subjects.join(' · ')}</div>
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-5 bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-7 space-y-4">
          <h3 className="font-serif text-[20px] font-semibold">About {book.author}</h3>
          <p className="reading-text text-[16px] leading-[1.65] text-[#5A5347]">
            {book.authorBio || `More from ${book.author} — explore the catalog to find other books by this author.`}
          </p>
          <button
            type="button"
            onClick={() => {
              setPendingSearch(book.author);
              navigateTo('discover');
            }}
            className="inline-flex items-center gap-1 text-[12px] font-semibold uppercase tracking-[0.06em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[5px] hover:decoration-[#2F4A3C] cursor-pointer"
          >
            <span>Explore all books by {book.author}</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="space-y-6">
        <div>
          <h2 className="font-serif text-[28px] font-semibold">Related research</h2>
          <p className="reading-text text-[16px] text-[#5A5347] mt-1">
            Other open-access books in related fields.
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-7">
          {relatedBooksFor(book, books).map((related) => (
            <BookCard key={related.id} book={related} />
          ))}
        </div>
      </div>

      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-serif text-[28px] font-semibold">A conversation between readers.</h2>
            <p className="reading-text text-[15px] text-[#5A5347] mt-1">
              Real notes from Ketaby readers. One review per reader per book.
            </p>
          </div>
          <button
            type="button"
            onClick={openWriteModal}
            className="px-5 py-2.5 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12px] font-semibold uppercase tracking-[0.07em] inline-flex items-center gap-1.5 hover:bg-[#243A2E] transition-colors cursor-pointer"
          >
            <span>{myReview ? 'Edit your review' : 'Write a review'}</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <RatingSummary
          summary={book.ratingSummary}
          activeRating={ratingFilter}
          onSelectRating={setRatingFilter}
        />

        <ReviewSummaryCard
          summary={reviewSummary}
          loading={reviewSummaryLoading}
          activeKeyword={activeKeyword}
          onSelectKeyword={handleSelectKeyword}
        />

        {myReview && myReview.status === 'PENDING' && (
          <div className="bg-[#F3E9D2] border border-[#8A6D1F]/25 rounded-[4px] px-5 py-3 text-[13px] text-[#6D5417]">
            Your review is currently in the moderation queue and isn&apos;t publicly visible.
          </div>
        )}
        {myReview && myReview.status === 'REJECTED' && (
          <div className="bg-[#F6E3DC] border border-[#C98B7B]/50 rounded-[4px] px-5 py-3 text-[13px] text-[#9B3B30]">
            Your review wasn&apos;t published because it didn&apos;t meet our community guidelines. You can edit and resubmit it.
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 text-[12.5px]">
          <span className="text-[#5A5347]">
            {ratingFilter ? `Showing ${ratingFilter}★ reviews` : 'All reader reviews'}
            {activeKeyword ? ` mentioning “${activeKeyword.label}”` : ''}
          </span>
          <label className="inline-flex items-center gap-2">
            <span className="text-[#8A8072]">Sort:</span>
            <select
              value={reviewSort}
              onChange={(e) => setReviewSort(e.target.value)}
              className="bg-transparent font-semibold outline-none cursor-pointer"
            >
              <option value="newest">Newest</option>
              <option value="oldest">Oldest</option>
              <option value="highest">Highest rated</option>
              <option value="lowest">Lowest rated</option>
              <option value="helpful">Most helpful</option>
            </select>
          </label>
        </div>

        {reviewsLoading ? (
          <p className="reading-text text-[15px] text-[#8A8072]">Loading reader reviews…</p>
        ) : reviews.length === 0 ? (
          // RatingSummary already displays the zero-review message; only show a
          // separate note when a specific star filter has no matches.
          ratingFilter ? (
            <p className="reading-text text-[16px] text-[#8A8072]">
              No {ratingFilter}★ reviews yet.
            </p>
          ) : null
        ) : visibleReviews.length === 0 ? (
          <div className="reading-text text-[16px] text-[#8A8072] space-y-2">
            <p>
              No reviews match “{activeKeyword?.label}”
              {ratingFilter ? ` at ${ratingFilter}★` : ''}.
            </p>
            <button
              type="button"
              onClick={() => {
                setActiveKeyword(null);
                setRatingFilter(null);
              }}
              className="text-[11.5px] font-semibold uppercase tracking-[0.06em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[4px] hover:decoration-[#2F4A3C] cursor-pointer"
            >
              Show all reviews
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {visibleReviews.map((rev) => (
              <article
                key={rev.id}
                className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-6 flex flex-col justify-between gap-4"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <Stars rating={rev.rating} />
                    {rev.badge && (
                      <span className="text-[10px] font-semibold uppercase tracking-[0.08em] text-[#2F4A3C] bg-[#D5DED2] px-2 py-1 rounded-[3px]">
                        {rev.badge}
                      </span>
                    )}
                  </div>
                  {rev.title && (
                    <h3 className="font-serif text-[17px] font-semibold leading-snug">{rev.title}</h3>
                  )}
                  <p className="reading-text text-[16px] leading-[1.65] text-[#3D372E]">{rev.quote}</p>
                </div>
                <div className="text-[11.5px] text-[#8A8072] space-y-2">
                  <div>
                    {rev.author}
                    {rev.createdAt && ` · ${new Date(rev.createdAt).toLocaleDateString('en-US', { day: 'numeric', month: 'short', year: 'numeric' })}`}
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      onClick={() => handleToggleHelpful(rev)}
                      aria-pressed={rev.viewerMarkedHelpful}
                      className={`inline-flex items-center gap-1 font-semibold cursor-pointer transition-colors ${
                        rev.viewerMarkedHelpful
                          ? 'text-[#2F4A3C]'
                          : 'hover:text-[#2F4A3C]'
                      }`}
                    >
                      <ThumbsUp className={`w-3 h-3 ${rev.viewerMarkedHelpful ? 'fill-[#2F4A3C]' : ''}`} />
                      Helpful{rev.helpfulCount > 0 ? ` (${rev.helpfulCount})` : ''}
                    </button>
                    {rev.isMine && (
                      <>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingReview(rev);
                            setReviewError('');
                            setReviewModalOpen(true);
                          }}
                          className="inline-flex items-center gap-1 font-semibold text-[#2F4A3C] hover:underline cursor-pointer"
                        >
                          <Pencil className="w-3 h-3" /> Edit
                        </button>
                        <button
                          type="button"
                          onClick={handleDeleteReview}
                          className="inline-flex items-center gap-1 font-semibold text-[#9B3B30] hover:underline cursor-pointer"
                        >
                          <Trash2 className="w-3 h-3" /> Delete
                        </button>
                      </>
                    )}
                    {user && !rev.isMine && (
                      <button
                        type="button"
                        onClick={() => handleReportReview(rev)}
                        className="inline-flex items-center gap-1 hover:text-[#9B3B30] cursor-pointer"
                      >
                        <Flag className="w-3 h-3" /> Report
                      </button>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      <ReviewModal
        open={reviewModalOpen}
        bookTitle={book.title}
        initialReview={editingReview}
        onSubmit={submitReview}
        onClose={() => {
          setReviewModalOpen(false);
          setEditingReview(null);
          setReviewError('');
        }}
        error={reviewError}
        submitting={reviewSubmitting}
      />
    </section>
  );
}
