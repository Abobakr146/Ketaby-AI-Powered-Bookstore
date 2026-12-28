import { describe, expect, it } from 'vitest';
import {
  filterReviewsByKeyword,
  isSameKeyword,
  normalizeReviewSummary,
} from './reviewSummary.js';

describe('normalizeReviewSummary', () => {
  it('returns null for empty payloads', () => {
    expect(normalizeReviewSummary(null)).toBeNull();
    expect(normalizeReviewSummary({})).toBeNull();
    expect(normalizeReviewSummary({ summary: '' })).toBeNull();
  });

  it('normalizes keywords, counts, and sentiment fallbacks', () => {
    const summary = normalizeReviewSummary({
      summary: '  Readers enjoy the clear examples.  ',
      source: 'ai',
      reviewCount: 6,
      totalReviews: 12,
      averageRating: 4.25,
      generatedAt: '2026-12-28T10:00:00Z',
      keywords: [
        {
          label: ' clear examples ',
          sentiment: 'positive',
          mentionCount: 4,
          reviewIds: [1, '2'],
        },
        { label: 'slow pacing', sentiment: 'unexpected', reviewIds: [3] },
        { label: '' },
      ],
    });

    expect(summary).toMatchObject({
      summary: 'Readers enjoy the clear examples.',
      source: 'ai',
      reviewCount: 6,
      totalReviews: 12,
      averageRating: 4.25,
      generatedAt: '2026-12-28T10:00:00Z',
    });
    expect(summary.keywords).toHaveLength(2);
    expect(summary.keywords[0]).toMatchObject({
      label: 'clear examples',
      sentiment: 'positive',
      mentionCount: 4,
      reviewIds: ['1', '2'],
    });
    expect(summary.keywords[1]).toMatchObject({
      label: 'slow pacing',
      sentiment: 'neutral',
      mentionCount: 1,
      reviewIds: ['3'],
    });
  });

  it('defaults unknown sources to fallback and totals to review count', () => {
    const summary = normalizeReviewSummary({
      summary: 'A summary.',
      source: 'something-else',
      reviewCount: 3,
    });
    expect(summary.source).toBe('fallback');
    expect(summary.totalReviews).toBe(3);
    expect(summary.keywords).toEqual([]);
  });
});

describe('filterReviewsByKeyword', () => {
  const reviews = [
    { id: '1', quote: 'one' },
    { id: 2, quote: 'two' },
    { id: '3', quote: 'three' },
  ];

  it('returns all reviews when no keyword is selected', () => {
    expect(filterReviewsByKeyword(reviews, null)).toBe(reviews);
  });

  it('keeps only reviews supported by the keyword, matching ids as strings', () => {
    const keyword = { label: 'examples', reviewIds: [1, '3'] };
    expect(filterReviewsByKeyword(reviews, keyword).map((r) => r.id)).toEqual([
      '1',
      '3',
    ]);
  });

  it('returns an empty list when no reviews support the keyword', () => {
    expect(
      filterReviewsByKeyword(reviews, { label: 'missing', reviewIds: [] })
    ).toEqual([]);
  });
});

describe('isSameKeyword', () => {
  it('compares keyword labels', () => {
    expect(
      isSameKeyword({ label: 'clear examples' }, { label: 'clear examples' })
    ).toBe(true);
    expect(
      isSameKeyword({ label: 'clear examples' }, { label: 'slow pacing' })
    ).toBe(false);
    expect(isSameKeyword(null, { label: 'slow pacing' })).toBe(false);
  });
});
