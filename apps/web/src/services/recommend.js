// Concierge recommendations over whatever catalogue is loaded (API books or
// the demo fallback). The original App.jsx hard-coded keyword -> book-id
// branches for its six demo titles; this generalizes that behaviour to any
// catalogue via simple keyword scoring. The pgvector semantic-search service
// (services/semantic-search) is the planned upgrade path — see README.

const BOOSTS = [
  {
    keys: ['calm', 'slow', 'quiet', 'weekend', 'relax', 'gentle'],
    reply: 'For a slower, calmer pace, start with these two:',
    terms: ['calm', 'slow', 'quiet', 'philosophy', 'personal growth', 'reflective'],
  },
  {
    keys: ['hope', 'fiction', 'story', 'midnight', 'starting over', 'second chance'],
    reply: 'Stories of renewal, second chances, and quiet connection, picked for you:',
    terms: ['literary fiction', 'fiction', 'hope', 'second chance', 'starting over'],
  },
  {
    keys: ['essay', 'creativity', 'notic', 'attention'],
    reply: 'Warm, observant essays on everyday attention and creativity:',
    terms: ['essay', 'memoir', 'creativity', 'noticing', 'attention'],
  },
  {
    keys: ['tired', 'burnout', 'stress', 'overwhelmed'],
    reply: 'Something restorative — a breath of fresh air for a busy mind:',
    terms: ['calm', 'mindfulness', 'personal growth', 'slow'],
  },
];

function scoreBook(book, queryWords, boostTerms) {
  const title = (book.title || '').toLowerCase();
  const author = (book.author || '').toLowerCase();
  const genre = (book.genre || '').toLowerCase();
  const description = (book.description || '').toLowerCase();
  let score = 0;
  for (const word of queryWords) {
    if (word.length < 3) continue;
    if (title.includes(word)) score += 3;
    if (author.includes(word)) score += 2;
    if (genre.includes(word)) score += 2;
    if (description.includes(word)) score += 1;
  }
  for (const term of boostTerms) {
    if (title.includes(term) || genre.includes(term) || description.includes(term)) {
      score += 3;
    }
  }
  // Mild popularity tie-break so results are stable across catalogues.
  score += (book.rating || 0) * 0.1 + Math.min(book.reviewCount || 0, 200) * 0.001;
  return score;
}

export function recommendBooks(books, message, limit = 2) {
  const text = (message || '').toLowerCase();
  const boost = BOOSTS.find((candidate) =>
    candidate.keys.some((key) => text.includes(key))
  );
  const reply = boost
    ? boost.reply
    : 'Thoughtful choice. Here are two titles from our shelves that fit:';
  const terms = boost ? boost.terms : [];
  const queryWords = text.split(/[^a-z0-9]+/).filter(Boolean);

  const ranked = [...books]
    .map((book) => ({ book, score: scoreBook(book, queryWords, terms) }))
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((entry) => entry.book);

  return { reply, books: ranked, bookIds: ranked.map((book) => book.id) };
}
