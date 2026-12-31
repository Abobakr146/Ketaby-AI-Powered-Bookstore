import { describe, expect, it } from 'vitest';
import {
  describeRecommendationReason,
  normalizeRecommendationItem,
  recommendationSubline,
} from './recommendations.js';

describe('recommendation helpers', () => {
  it('labels preference and behavior reasons in plain language', () => {
    expect(
      describeRecommendationReason({
        reasonType: 'metadata_match',
        matchedTopics: ['Artificial intelligence'],
      })
    ).toBe('Because you like Artificial intelligence');
    expect(
      describeRecommendationReason({
        reasonType: 'behavior_match',
        relatedBookTitle: 'Thermal Issues in Machine Tools',
      })
    ).toBe('In the vein of Thermal Issues in Machine Tools');
    expect(
      describeRecommendationReason({ reasonType: 'top_rated' })
    ).toBe('Loved by other readers');
  });

  it('uses fallback wording when a recommendation has no reasons', () => {
    expect(
      recommendationSubline({ source: 'fallback', reasons: [] })
    ).toBe('A top-rated pick from the catalog');
  });

  it('normalizes recommendation book payloads for the storefront', () => {
    const item = normalizeRecommendationItem({
      rank: 1,
      score: 0.9,
      source: 'personalized',
      book: {
        id: 'book-1',
        title: 'A Book',
        author: [{ name: 'Ada Author' }],
        category: [{ name: 'Thermal issues' }],
        format: 'ebook',
      },
      reasons: [{ reasonType: 'top_rated' }],
    });
    expect(item.book.title).toBe('A Book');
    expect(item.book.author).toBe('Ada Author');
    expect(item.reasons).toHaveLength(1);
  });
});
