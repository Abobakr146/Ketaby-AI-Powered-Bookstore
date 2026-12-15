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
    md: 'w-[148px] h-[206px] p-4',
    lg: 'w-[220px] sm:w-[250px] h-[310px] sm:h-[350px] p-6',
    hero: 'w-[170px] sm:w-[200px] h-[245px] sm:h-[285px] p-5',
  };

  const titleSizes = {
    xs: 'text-[6px]',
    sm: 'text-[8px]',
    md: 'text-[18px]',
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

  const shadowStyle =
    size === 'xs' || size === 'sm'
      ? '2px 2px 0px #0F1C2E'
      : size === 'lg' || size === 'hero'
      ? '6px 7px 0px #0F1C2E'
      : '4px 5px 0px #0F1C2E';

  if (showImage) {
    return (
      <div
        className={`relative select-none border-[1.5px] border-[#0F1C2E] rounded-[3px] overflow-hidden shrink-0 bg-[#E6ECF3] transition-transform duration-300 ${sizes[size]} ${className}`}
        style={{ boxShadow: shadowStyle }}
      >
        <img
          src={coverUrl}
          alt={`${(titleLines || []).join(' ')} cover`}
          loading="lazy"
          onError={() => setFailedUrl(coverUrl)}
          className="absolute inset-0 w-full h-full object-cover"
        />
      </div>
    );
  }

  return (
    <div
      className={`relative select-none border-[1.5px] border-[#0F1C2E] rounded-[3px] flex flex-col justify-between transition-transform duration-300 shrink-0 ${sizes[size]} ${className}`}
      style={{ backgroundColor: bgColor, boxShadow: shadowStyle }}
    >
      <div className="absolute left-2 top-0 bottom-0 w-[1px] bg-[#0F1C2E]/15 pointer-events-none" />
      <div className={size === 'xs' || size === 'sm' ? 'pl-1' : 'pl-2'}>
        <div
          className={`font-bold tracking-tight text-[#0F1C2E] leading-[1.05] ${titleSizes[size]}`}
        >
          {(titleLines || []).map((line, i) => (
            <div key={i}>{line}</div>
          ))}
        </div>
      </div>

      {size !== 'xs' && (
        <div className={size === 'sm' ? 'pl-1 space-y-1' : 'pl-2 space-y-2.5'}>
          <div className="h-[1.5px] w-full bg-[#0F1C2E]/75" />
          <div
            className={`uppercase font-semibold tracking-[0.06em] text-[#0F1C2E] truncate ${authorSizes[size]}`}
          >
            {author}
          </div>
        </div>
      )}
    </div>
  );
}
