import { Star } from 'lucide-react';

export default function Stars({ rating, sizeClass = 'w-3.5 h-3.5' }) {
  const filled = rating === null || rating === undefined ? 0 : Math.round(rating);
  return (
    <span className="flex text-[#1D4ED8]" aria-label={rating ? `${rating} out of 5` : undefined}>
      {Array.from({ length: 5 }).map((_, i) => (
        <Star
          key={i}
          className={`${sizeClass} ${i < filled ? 'fill-[#1D4ED8]' : 'text-[#C9D9EE]'}`}
        />
      ))}
    </span>
  );
}
