import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import ReviewSummaryCard from './ReviewSummaryCard.jsx';
import { normalizeReviewSummary } from '../lib/reviewSummary.js';

const SUMMARY = normalizeReviewSummary({
  summary: 'Readers love the clear examples, though pacing feels slow.',
  source: 'ai',
  reviewCount: 5,
  totalReviews: 8,
  keywords: [
    {
      label: 'clear examples',
      sentiment: 'positive',
      mentionCount: 3,
      reviewIds: ['1', '2', '3'],
    },
    {
      label: 'slow pacing',
      sentiment: 'negative',
      mentionCount: 2,
      reviewIds: ['4', '5'],
    },
  ],
});

describe('ReviewSummaryCard', () => {
  it('renders the AI summary and keyword chips with mention counts', () => {
    render(
      <ReviewSummaryCard summary={SUMMARY} onSelectKeyword={() => {}} />
    );
    expect(screen.getByText('What readers are saying')).toBeInTheDocument();
    expect(
      screen.getByText('AI-generated from 8 reader reviews')
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /clear examples/ })
    ).toBeInTheDocument();
    expect(screen.getByText('(3)')).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /slow pacing/ })
    ).toBeInTheDocument();
  });

  it('calls onSelectKeyword when a chip is clicked', () => {
    const onSelectKeyword = vi.fn();
    render(
      <ReviewSummaryCard
        summary={SUMMARY}
        onSelectKeyword={onSelectKeyword}
      />
    );
    fireEvent.click(screen.getByRole('button', { name: /slow pacing/ }));
    expect(onSelectKeyword).toHaveBeenCalledWith(
      expect.objectContaining({ label: 'slow pacing', sentiment: 'negative' })
    );
  });

  it('shows the active keyword state and clears it', () => {
    const onSelectKeyword = vi.fn();
    render(
      <ReviewSummaryCard
        summary={SUMMARY}
        activeKeyword={SUMMARY.keywords[0]}
        onSelectKeyword={onSelectKeyword}
      />
    );
    expect(
      screen.getByRole('button', { name: /clear examples/ })
    ).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(
      screen.getByRole('button', { name: /clear keyword filter/i })
    );
    expect(onSelectKeyword).toHaveBeenCalledWith(SUMMARY.keywords[0]);
  });

  it('labels fallback summaries without claiming AI generation', () => {
    const fallback = normalizeReviewSummary({
      summary: 'Readers rate this book 4.0 out of 5.',
      source: 'fallback',
      reviewCount: 2,
      totalReviews: 2,
      keywords: [],
    });
    render(<ReviewSummaryCard summary={fallback} onSelectKeyword={() => {}} />);
    expect(
      screen.getByText('Summary from 2 reader reviews')
    ).toBeInTheDocument();
    expect(screen.queryByText(/AI-generated/)).not.toBeInTheDocument();
  });

  it('renders a loading placeholder and nothing when empty', () => {
    const { rerender } = render(
      <ReviewSummaryCard summary={null} loading onSelectKeyword={() => {}} />
    );
    expect(screen.getByText('Summarising reader reviews…')).toBeInTheDocument();

    rerender(
      <ReviewSummaryCard
        summary={null}
        loading={false}
        onSelectKeyword={() => {}}
      />
    );
    expect(screen.queryByText('Summarising reader reviews…')).not.toBeInTheDocument();
  });
});
