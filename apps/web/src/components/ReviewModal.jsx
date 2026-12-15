import { useState } from 'react';
import { X } from 'lucide-react';

export default function ReviewModal({ open, onClose, onSubmit }) {
  const [newReviewText, setNewReviewText] = useState('');
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-[#1E2922]/55 backdrop-blur-[2px] flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        className="bg-[#FCFAF5] border border-[#DBD1BF] rounded-[6px] max-w-[460px] w-full p-7 space-y-5 relative shadow-soft"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-5 right-5 w-8 h-8 rounded-[3px] border border-[#26231D]/20 flex items-center justify-center hover:border-[#2F4A3C] transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
        <h3 className="font-serif text-[24px] font-semibold">Add your reading note</h3>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const text = newReviewText.trim();
            if (!text) return;
            onSubmit(text);
            setNewReviewText('');
            onClose();
          }}
          className="space-y-4"
        >
          <textarea
            rows={4}
            required
            value={newReviewText}
            onChange={(e) => setNewReviewText(e.target.value)}
            placeholder="Share what stayed with you..."
            className="reading-text w-full p-3.5 rounded-[4px] bg-[#FCFAF5] border border-[#26231D]/20 text-[16px] outline-none focus:border-[#2F4A3C]"
          />
          <button
            type="submit"
            className="w-full py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[13px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer"
          >
            Post review
          </button>
        </form>
      </div>
    </div>
  );
}
