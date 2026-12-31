// UI helpers for the backend recommendation engine + personalized preview
// responses (apps/api/apps/graphql/recommendations.py and
// apps/recommendations/). Keeps reason wording human-friendly in one place.

import { normalizeBook } from './books.js';

function joinPhrases(items) {
  const list = (items || []).filter(Boolean);
  if (list.length === 0) return '';
  if (list.length === 1) return list[0];
  return `${list.slice(0, -1).join(', ')} and ${list[list.length - 1]}`;
}

export function normalizeRecommendationItem(item) {
  if (!item || !item.book) return null;
  return {
    ...item,
    book: normalizeBook(item.book),
    reasons: item.reasons || [],
  };
}

export function describeRecommendationReason(reason) {
  if (!reason) return '';
  switch (reason.reasonType) {
    case 'metadata_match': {
      const matches = [
        ...(reason.matchedTopics || []),
        ...(reason.matchedRelatedSubjects || []),
      ];
      return matches.length > 0
        ? `Because you like ${joinPhrases(matches.slice(0, 2))}`
        : 'Matches your reading interests';
    }
    case 'author_match': {
      const authors = reason.matchedAuthors || [];
      return authors.length > 0
        ? `By ${joinPhrases(authors.slice(0, 2))}, an author you follow`
        : 'By an author you follow';
    }
    case 'goals_match': {
      const goals = reason.matchedGoals || [];
      return goals.length > 0
        ? `Supports your goal: ${goals[0]}`
        : 'Matches your reading goals';
    }
    case 'behavior_match':
      return reason.relatedBookTitle
        ? `In the vein of ${reason.relatedBookTitle}`
        : 'Similar to books you have enjoyed';
    case 'top_rated':
      return 'Loved by other readers';
    default:
      return '';
  }
}

export function describeRecommendationSource(source) {
  switch (source) {
    case 'fallback':
      return 'A top-rated pick from the catalog';
    case 'exploration':
      return 'A fresh direction for your shelf';
    case 'random':
      return 'Something new to explore';
    default:
      return '';
  }
}

export function recommendationSubline(item) {
  if (!item) return '';
  const reason = (item.reasons || []).map(describeRecommendationReason).find(Boolean);
  return reason || describeRecommendationSource(item.source);
}
