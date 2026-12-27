import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import StarRatingInput from './StarRatingInput.jsx';

const MIN_BODY_LENGTH = 10;
const MAX_BODY_LENGTH = 2000;

export default function ReviewModal({
  open,
  bookTitle,
  initialReview = null,
  onSubmit,
  onClose,
  error = '',
  submitting = false,
}) {
  const [rating, setRating] = useState(0);
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [localError, setLocalError] = useState('');

  useEffect(() => {
    if (!open) return;
    setRating(initialReview?.rating ?? 0);
    setTitle(initialReview?.title ?? '');
    setBody(initialReview?.quote ?? '');
    setLocalError('');
  }, [open, initialReview]);

  if (!open) return null;

  const trimmedBody = body.trim();
  const canSubmit =
    !submitting &&
    rating >= 1 &&
    rating <= 5 &&
    trimmedBody.length >= MIN_BODY_LENGTH &&
    trimmedBody.length <= MAX_BODY_LENGTH;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!rating) {
      setLocalError('Choose a star rating first.');
      return;
    }
    if (trimmedBody.length < MIN_BODY_LENGTH) {
      setLocalError(`Write at least ${MIN_BODY_LENGTH} characters about the book.`);
      return;
    }
    setLocalError('');
    onSubmit({ rating, title: title.trim(), body: trimmedBody });
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-[#1E2922]/55 backdrop-blur-[2px] flex items-center justify-center p-4"
      onClick={submitting ? undefined : onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="review-modal-title"
        className="bg-[#FCFAF5] border border-[#DBD1BF] rounded-[6px] max-w-[500px] w-full p-7 space-y-5 relative shadow-soft"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          disabled={submitting}
          aria-label="Close"
          className="absolute top-5 right-5 w-8 h-8 rounded-[3px] border border-[#26231D]/20 flex items-center justify-center hover:border-[#2F4A3C] transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
        <div className="space-y-1 pr-10">
          <div className="eyebrow text-[#2F4A3C]">
            {initialReview ? 'Edit your review' : 'Add your reading note'}
          </div>
          <h3 id="review-modal-title" className="font-serif text-[24px] font-semibold">
            {bookTitle}
          </h3>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-[0.06em] text-[#5A5347] mb-2">
              Your rating <span className="text-[#7B3E34]">*</span>
            </label>
            <StarRatingInput
              value={rating}
              onChange={(value) => {
                setRating(value);
                setLocalError('');
              }}
              disabled={submitting}
            />
          </div>

          <div>
            <label
              htmlFor="review-title"
              className="block text-[11px] font-semibold uppercase tracking-[0.06em] text-[#5A5347] mb-1.5"
            >
              Headline (optional)
            </label>
            <input
              id="review-title"
              type="text"
              maxLength={127}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="A few words to sum it up"
              disabled={submitting}
              className="w-full px-3.5 py-2.5 rounded-[4px] bg-[#FCFAF5] border border-[#26231D]/20 text-[14px] outline-none focus:border-[#2F4A3C] transition-colors"
            />
          </div>

          <div>
            <label
              htmlFor="review-body"
              className="block text-[11px] font-semibold uppercase tracking-[0.06em] text-[#5A5347] mb-1.5"
            >
              Your review <span className="text-[#7B3E34]">*</span>
            </label>
            <textarea
              id="review-body"
              rows={4}
              required
              maxLength={MAX_BODY_LENGTH}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Share what stayed with you..."
              disabled={submitting}
              className="reading-text w-full p-3.5 rounded-[4px] bg-[#FCFAF5] border border-[#26231D]/20 text-[16px] outline-none focus:border-[#2F4A3C]"
            />
            <div className="text-[11.5px] text-[#8A8072] mt-1 flex justify-between">
              <span>
                {trimmedBody.length < MIN_BODY_LENGTH
                  ? `At least ${MIN_BODY_LENGTH} characters`
                  : 'Looks good'}
              </span>
              <span>{trimmedBody.length} / {MAX_BODY_LENGTH}</span>
            </div>
          </div>

          {(localError || error) && (
            <p role="alert" className="text-[12.5px] text-[#9B3B30] bg-[#F6E3DC] border border-[#C98B7B]/50 rounded-[4px] px-3.5 py-2.5">
              {error || localError}
            </p>
          )}

          <button
            type="submit"
            disabled={!canSubmit}
            className="w-full py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[13px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"
          >
            {submitting
              ? 'Submitting…'
              : initialReview
                ? 'Save changes'
                : 'Submit review'}
          </button>
        </form>
      </div>
    </div>
  );
}
