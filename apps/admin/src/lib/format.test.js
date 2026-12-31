import { describe, expect, it } from 'vitest';
import {
  formatDate,
  formatDateTime,
  formatMoney,
  pluralize,
  slugify,
  stockLabel,
  stockLevel,
} from './format.js';

describe('format helpers', () => {
  it('formats money and missing amounts', () => {
    expect(formatMoney('39.50')).toBe('$39.50');
    expect(formatMoney(0)).toBe('$0.00');
    expect(formatMoney(null)).toBe('—');
    expect(formatMoney('')).toBe('—');
  });

  it('formats UTC dates', () => {
    expect(formatDate('2024-05-01T23:30:00Z')).toBe('May 1, 2024');
    expect(formatDateTime('2024-05-01T23:30:00Z')).toContain('May 1, 2024');
    expect(formatDate(null)).toBe('—');
  });

  it('classifies stock levels', () => {
    expect(stockLevel(0)).toBe('out');
    expect(stockLevel(5)).toBe('low');
    expect(stockLevel(6)).toBe('ok');
    expect(stockLabel(0)).toBe('Out (0)');
    expect(stockLabel(3)).toBe('Low (3)');
    expect(stockLabel(12)).toBe('12');
  });

  it('slugifies titles and pluralizes counts', () => {
    expect(slugify('  New Book: 2nd Ed! ')).toBe('new-book-2nd-ed');
    expect(pluralize(1, 'book')).toBe('1 book');
    expect(pluralize(2, 'book')).toBe('2 books');
  });
});
