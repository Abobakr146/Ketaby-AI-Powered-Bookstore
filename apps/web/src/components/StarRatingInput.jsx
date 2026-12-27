import { useState } from 'react';
import { Star } from 'lucide-react';

// Accessible 1–5 star picker. No rating is preselected — the reader must
// choose a value explicitly.
export default function StarRatingInput({ value, onChange, disabled = false }) {
  const [hovered, setHovered] = useState(0);
  const active = hovered || value || 0;
  const labels = ['1 star', '2 stars', '3 stars', '4 stars', '5 stars'];

  return (
    <div
      role="radiogroup"
      aria-label="Your rating"
      className="flex items-center gap-1.5"
      onMouseLeave={() => setHovered(0)}
    >
      {[1, 2, 3, 4, 5].map((star) => (
        <button
          key={star}
          type="button"
          role="radio"
          aria-checked={value === star}
          aria-label={labels[star - 1]}
          disabled={disabled}
          onMouseEnter={() => setHovered(star)}
          onFocus={() => setHovered(star)}
          onBlur={() => setHovered(0)}
          onClick={() => onChange(star)}
          className="p-1 rounded-[2px] cursor-pointer disabled:cursor-not-allowed focus-visible:outline-2"
        >
          <Star
            className={`w-7 h-7 transition-colors ${
              star <= active
                ? 'fill-[#B08A4F] text-[#B08A4F]'
                : 'text-[#D8CBB4]'
            }`}
          />
        </button>
      ))}
      <span className="text-[12.5px] text-[#5A5347] ml-2">
        {value ? labels[value - 1] : 'Select a rating'}
      </span>
    </div>
  );
}
