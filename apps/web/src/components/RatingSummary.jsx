import Stars from './Stars.jsx';

// Aggregate built strictly from published Ketaby reviews: average, count,
// and an interactive 5→1 star distribution that filters the review list.
export default function RatingSummary({
  summary,
  loading = false,
  activeRating,
  onSelectRating,
}) {
  const total = summary?.total ?? 0;
  const average = summary?.average ?? null;
  const distribution = summary?.distribution ?? [0, 0, 0, 0, 0];

  if (loading) {
    return (
      <div className="text-[13px] text-[#8A8072]">Loading reader ratings…</div>
    );
  }

  if (total === 0) {
    return (
      <div className="text-[13.5px] text-[#8A8072]">
        No reader ratings yet — be the first to review this book.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-12 gap-6 items-center bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-6">
      <div className="sm:col-span-4 flex flex-col items-center justify-center gap-1.5 border-b sm:border-b-0 sm:border-r border-[#DBD1BF] pb-5 sm:pb-0">
        <div className="font-serif text-[42px] leading-none font-semibold text-[#26231D]">
          {average !== null ? average.toFixed(1) : '—'}
        </div>
        <Stars rating={average} sizeClass="w-4 h-4" />
        <div className="text-[12px] text-[#8A8072]">
          {total} {total === 1 ? 'reader review' : 'reader reviews'}
        </div>
      </div>

      <div className="sm:col-span-8 space-y-1.5">
        {[5, 4, 3, 2, 1].map((star) => {
          const count = distribution[star - 1] ?? 0;
          const pct = total > 0 ? Math.round((count / total) * 100) : 0;
          const selected = activeRating === star;
          return (
            <button
              key={star}
              type="button"
              disabled={count === 0}
              onClick={() => onSelectRating(selected ? null : star)}
              aria-pressed={selected}
              className={`w-full flex items-center gap-3 text-[12.5px] rounded-[3px] px-2 py-1 transition-colors ${
                count === 0
                  ? 'cursor-default text-[#8A8072]'
                  : 'cursor-pointer hover:bg-[#EDE5D6]'
              } ${selected ? 'bg-[#D5DED2] font-semibold' : ''}`}
            >
              <span className="w-8 text-right shrink-0">{star} ★</span>
              <span className="flex-1 h-2 bg-[#EDE5D6] rounded-full overflow-hidden">
                <span
                  className="block h-full bg-[#B08A4F] rounded-full transition-all"
                  style={{ width: `${pct}%` }}
                />
              </span>
              <span className="w-11 text-right shrink-0 text-[#5A5347]">
                {count}
              </span>
            </button>
          );
        })}
        {activeRating && (
          <button
            type="button"
            onClick={() => onSelectRating(null)}
            className="text-[11.5px] font-semibold uppercase tracking-[0.06em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[4px] hover:decoration-[#2F4A3C] cursor-pointer mt-1"
          >
            Show all ratings
          </button>
        )}
      </div>
    </div>
  );
}
