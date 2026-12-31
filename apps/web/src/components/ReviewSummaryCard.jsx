import { Sparkles } from 'lucide-react';
import { isSameKeyword } from '../lib/reviewSummary.js';

const KEYWORD_TONES = {
  positive: 'bg-[#D5DED2] text-[#2F4A3C] border-[#2F4A3C]/20',
  negative: 'bg-[#F6E3DC] text-[#9B3B30] border-[#9B3B30]/20',
  mixed: 'bg-[#F3E9D2] text-[#6D5417] border-[#8A6D1F]/25',
  neutral: 'bg-[#EDE5D6] text-[#5A5347] border-[#DBD1BF]',
};

const KEYWORD_DOTS = {
  positive: 'bg-[#3F6650]',
  negative: 'bg-[#9B3B30]',
  mixed: 'bg-[#B08A4F]',
  neutral: 'bg-[#8A8072]',
};

const SENTIMENT_LABELS = {
  positive: 'positive mentions',
  negative: 'negative mentions',
  mixed: 'mixed mentions',
  neutral: 'neutral mentions',
};

// Amazon-style AI review summary card: a short synthesized paragraph plus
// clickable keyword chips that filter the review list below.
export default function ReviewSummaryCard({
  summary,
  loading = false,
  activeKeyword,
  onSelectKeyword,
}) {
  if (!summary) {
    if (!loading) return null;
    return (
      <div
        className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-6"
        aria-live="polite"
      >
        <div className="flex items-center gap-2 text-[#8A8072]">
          <Sparkles className="w-4 h-4 text-[#B08A4F]" />
          <span className="text-[13px]">Summarising reader reviews…</span>
        </div>
      </div>
    );
  }

  const total = summary.totalReviews || summary.reviewCount;
  const reviewWord = total === 1 ? 'review' : 'reviews';
  const keywords = summary.keywords || [];

  return (
    <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-6 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-[#EDE5D6]">
            <Sparkles className="w-4 h-4 text-[#B08A4F]" />
          </span>
          <div>
            <h3 className="font-serif text-[20px] font-semibold leading-tight">
              What readers are saying
            </h3>
            <p className="text-[11.5px] text-[#8A8072]">
              {summary.source === 'ai'
                ? `AI-generated from ${total} reader ${reviewWord}`
                : `Summary from ${total} reader ${reviewWord}`}
            </p>
          </div>
        </div>
        {activeKeyword && (
          <button
            type="button"
            onClick={() => onSelectKeyword(activeKeyword)}
            className="text-[11px] font-semibold uppercase tracking-[0.07em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[4px] hover:decoration-[#2F4A3C] cursor-pointer"
          >
            Clear keyword filter
          </button>
        )}
      </div>

      <p className="reading-text text-[16.5px] leading-[1.7] text-[#3D372E]">
        {summary.summary}
      </p>

      {keywords.length > 0 && (
        <div className="space-y-2 border-t border-[#DBD1BF] pt-4">
          <div className="text-[10.5px] font-semibold uppercase tracking-[0.07em] text-[#8A8072]">
            {activeKeyword
              ? `Showing reviews about “${activeKeyword.label}”`
              : 'Common themes · select a keyword to filter reviews'}
          </div>
          <div className="flex flex-wrap gap-2">
            {keywords.map((keyword) => {
              const selected = isSameKeyword(activeKeyword, keyword);
              const tone = KEYWORD_TONES[keyword.sentiment] || KEYWORD_TONES.neutral;
              const dot = KEYWORD_DOTS[keyword.sentiment] || KEYWORD_DOTS.neutral;
              return (
                <button
                  key={keyword.key}
                  type="button"
                  onClick={() => onSelectKeyword(keyword)}
                  aria-pressed={selected}
                  title={SENTIMENT_LABELS[keyword.sentiment] || ''}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border text-[12px] font-medium cursor-pointer transition-all ${
                    selected
                      ? 'bg-[#2F4A3C] text-[#F5F0E6] border-[#2F4A3C] shadow-sm'
                      : `${tone} hover:border-[#2F4A3C]/50`
                  }`}
                >
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      selected ? 'bg-[#F5F0E6]' : dot
                    }`}
                    aria-hidden="true"
                  />
                  <span>{keyword.label}</span>
                  {keyword.mentionCount > 0 && (
                    <span className={selected ? 'text-[#F5F0E6]/80' : 'opacity-70'}>
                      ({keyword.mentionCount})
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
