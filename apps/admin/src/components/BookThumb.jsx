import { useEffect, useState } from 'react';

export default function BookThumb({ src, title, className = 'h-14 w-10' }) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (!src || failed) {
    return (
      <div
        className={`${className} flex items-center justify-center rounded-sm border border-line bg-paper-deep text-[10px] text-ink-mute`}
        aria-hidden="true"
        title={title}
      >
        —
      </div>
    );
  }

  return (
    <img
      src={src}
      alt=""
      loading="lazy"
      onError={() => setFailed(true)}
      className={`${className} rounded-sm border border-line bg-paper-deep object-cover`}
    />
  );
}
