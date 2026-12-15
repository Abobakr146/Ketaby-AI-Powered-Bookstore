import { useState } from 'react';

export default function BookCover({
  titleLines,
  author,
  bgColor,
  coverUrl = '',
  size = 'md',
  className = '',
}) {
  // If an image cover fails to load (or no URL is known), fall back to the
  // generated text cover so books without a cover and offline images still look right.
  const [failedUrl, setFailedUrl] = useState(null);
  const showImage = Boolean(coverUrl) && failedUrl !== coverUrl;

  const sizes = {
    xs: 'w-9 h-12 p-1.5',
    sm: 'w-14 h-20 p-2',
    md: 'w-[176px] h-[244px] p-5',
    lg: 'w-[220px] sm:w-[250px] h-[310px] sm:h-[350px] p-6',
    hero: 'w-[170px] sm:w-[200px] h-[245px] sm:h-[285px] p-5',
  };

  const titleSizes = {
    xs: 'text-[6px]',
    sm: 'text-[8px]',
    md: 'text-[20px]',
    lg: 'text-[28px] sm:text-[32px]',
    hero: 'text-[22px] sm:text-[25px]',
  };

  const authorSizes = {
    xs: 'text-[4px]',
    sm: 'text-[5px]',
    md: 'text-[8.5px]',
    lg: 'text-[11px]',
    hero: 'text-[9.5px]',
  };

  const shadowClass =
    size === 'xs' || size === 'sm'
      ? 'shadow-book-sm'
      : size === 'lg' || size === 'hero'
        ? 'shadow-book'
        : 'shadow-book-sm';

  const spine =
    'absolute left-0 top-0 bottom-0 w-[5px] bg-gradient-to-r from-black/20 via-black/5 to-transparent pointer-events-none';

  if (showImage) {
    return (
      <div
        className={`relative select-none border border-[#26231D]/30 rounded-l-[1px] rounded-r-[4px] overflow-hidden shrink-0 bg-[#EDE5D6] transition-transform duration-300 ${sizes[size]} ${shadowClass} ${className}`}
      >
        <img
          src={coverUrl}
          alt={`${(titleLines || []).join(' ')} cover`}
          loading="lazy"
          onError={() => setFailedUrl(coverUrl)}
          className="absolute inset-0 w-full h-full object-cover"
        />
        <div className={spine} />
      </div>
    );
  }

  return (
    <div
      className={`relative select-none border border-[#26231D]/30 rounded-l-[1px] rounded-r-[4px] flex flex-col justify-between transition-transform duration-300 shrink-0 ${sizes[size]} ${shadowClass} ${className}`}
      style={{ backgroundColor: bgColor }}
    >
      <div className={spine} />
      <div className={size === 'xs' || size === 'sm' ? 'pl-1' : 'pl-2.5'}>
        <div
          className={`font-serif font-semibold tracking-[-0.01em] text-[#26231D] leading-[1.08] ${titleSizes[size]}`}
        >
          {(titleLines || []).map((line, i) => (
            <div key={i}>{line}</div>
          ))}
        </div>
      </div>

      {size !== 'xs' && (
        <div className={size === 'sm' ? 'pl-1 space-y-1' : 'pl-2.5 space-y-2'}>
          <div className="h-px w-full bg-[#26231D]/50" />
          <div
            className={`uppercase font-medium tracking-[0.12em] text-[#26231D]/80 truncate ${authorSizes[size]}`}
          >
            {author}
          </div>
        </div>
      )}
    </div>
  );
}
