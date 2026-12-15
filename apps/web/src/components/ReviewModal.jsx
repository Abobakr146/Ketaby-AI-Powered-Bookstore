import { useState } from 'react';
import { X } from 'lucide-react';

export default function ReviewModal({ open, onClose, onSubmit }) {
  const [newReviewText, setNewReviewText] = useState('');
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        className="bg-[#F7F5F0] border-[1.5px] border-[#18181B] rounded-[20px] max-w-[440px] w-full p-6 space-y-4 relative"
        style={{ boxShadow: '5px 6px 0px #18181B' }}
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 w-8 h-8 rounded-full border border-[#18181B] bg-white flex items-center justify-center cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
        <h3 className="text-[20px] font-extrabold">Add your reading note</h3>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const text = newReviewText.trim();
            if (!text) return;
            onSubmit(text);
            setNewReviewText('');
            onClose();
          }}
          className="space-y-3"
        >
          <textarea
            rows={4}
            required
            value={newReviewText}
            onChange={(e) => setNewReviewText(e.target.value)}
            placeholder="Share what stayed with you..."
            className="w-full p-3 rounded-[12px] bg-white border border-[#18181B]/25 text-[14px] outline-none"
          />
          <button
            type="submit"
            className="w-full py-2.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] cursor-pointer"
          >
            Post review
          </button>
        </form>
      </div>
    </div>
  );
}
