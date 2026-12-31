// Normalization/filter helpers for the AI review summary + Amazon-style
// keyword chips returned by the GraphQL `reviewSummary` query.

const SENTIMENTS = new Set(['positive', 'negative', 'mixed', 'neutral']);

export function normalizeReviewSummary(payload) {
  if (!payload || !payload.summary) return null;
  const keywords = (payload.keywords || [])
    .map((keyword, index) => {
      const label = String(keyword?.label || '').trim();
      const reviewIds = (keyword?.reviewIds || []).map((id) => String(id));
      return {
        key: `${label || 'keyword'}-${index}`,
        label,
        sentiment: SENTIMENTS.has(keyword?.sentiment)
          ? keyword.sentiment
          : 'neutral',
        mentionCount:
          typeof keyword?.mentionCount === 'number'
            ? keyword.mentionCount
            : reviewIds.length,
        reviewIds,
      };
    })
    .filter((keyword) => keyword.label);

  const reviewCount = Number(payload.reviewCount) || 0;
  return {
    summary: String(payload.summary).trim(),
    source: payload.source === 'ai' ? 'ai' : 'fallback',
    reviewCount,
    totalReviews: Number(payload.totalReviews) || reviewCount,
    averageRating:
      typeof payload.averageRating === 'number' ? payload.averageRating : null,
    generatedAt: payload.generatedAt || null,
    keywords,
  };
}

// Keep only the reviews that support the selected keyword. Keyword review IDs
// are matched as strings because GraphQL returns review IDs as strings.
export function filterReviewsByKeyword(reviews, keyword) {
  if (!keyword) return reviews;
  const ids = new Set((keyword.reviewIds || []).map((id) => String(id)));
  return (reviews || []).filter((review) => ids.has(String(review.id)));
}

export function isSameKeyword(activeKeyword, keyword) {
  if (!activeKeyword || !keyword) return false;
  return activeKeyword.label === keyword.label;
}
