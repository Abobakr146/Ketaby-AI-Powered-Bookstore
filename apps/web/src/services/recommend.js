// Book Finder recommendations over the loaded open-access books. Simple
// subject/keyword scoring keeps replies grounded in real books and metadata;
// the pgvector semantic-search service (services/semantic-search) is the
// planned upgrade path — see README.

import { subjectHaystack } from '../lib/books.js';

const BOOSTS = [
  {
    label: 'thermal modelling',
    keys: ['thermal', 'machine tool', 'heat', 'temperature', 'metrology'],
    reply: 'Here are the closest open-access books on heat and thermal behaviour in machine tools:',
    terms: ['thermal', 'machine tools', 'thermodynamics', 'heat and mass transfer', 'metrology'],
  },
  {
    label: 'additive manufacturing',
    keys: ['additive', '3d print', 'materials science', 'materials characterization'],
    reply: 'Here are the closest open-access books on additive manufacturing and materials:',
    terms: ['additive manufacturing', 'materials science', 'materials characterization'],
  },
  {
    label: 'AI in manufacturing',
    keys: ['artificial intelligence', 'ai', 'machine learning', 'deep learning', 'generative'],
    reply: 'Here are the closest open-access books on AI in manufacturing:',
    terms: ['artificial intelligence', 'machine learning', 'deep learning', 'generative ai', 'robotics'],
  },
  {
    label: 'automotive production',
    keys: ['automotive', 'vehicle', 'logistics', 'supply chain'],
    reply: 'Here are the closest open-access books on automotive production and supply chains:',
    terms: ['automotive', 'supply chain', 'logistics', 'industrial automation'],
  },
  {
    label: 'circular economy',
    keys: ['circular', 'sustainab', 'waste', 'environment'],
    reply: 'Here are the closest open-access books on the circular economy and sustainability:',
    terms: ['circular economy', 'sustainability', 'waste management', 'circular design'],
  },
  {
    label: 'fluid power & energy',
    keys: ['fluid power', 'fluid dynamics', 'energy', 'electrification'],
    reply: 'Here are the closest open-access books on fluid power, energy systems, and electrification:',
    terms: ['fluid power', 'fluid dynamics', 'energy systems', 'electrification'],
  },
  {
    label: 'mechanics & design',
    keys: ['mechanics', 'design engineering', 'cad', 'cae', 'industrial engineering'],
    reply: 'Here are the closest open-access books on mechanics, design engineering, and industrial research:',
    terms: ['mechanics', 'design engineering', 'computer-aided', 'industrial engineering'],
  },
  {
    label: 'open research collections',
    keys: ['open access', 'conference', 'proceedings', 'symposium', 'decennial'],
    reply: 'Here are open-access conference papers and research collections:',
    terms: ['conference proceedings', 'symposium', 'decennial', 'peer-reviewed'],
  },
];

// Prompts are derived from actual catalog topics and verified to return a
// real book, so suggestions never point to books we don't carry.
const TOPIC_HINTS = [
  { match: /thermal|machine tool/i, prompt: 'Open-access books on thermal error in machine tools' },
  { match: /additive manufacturing/i, prompt: 'A practical guide to additive manufacturing' },
  { match: /artificial intelligence/i, prompt: 'AI applications in manufacturing industry' },
  { match: /circular economy/i, prompt: 'Circular economy case studies and business models' },
  { match: /fluid power/i, prompt: 'Sustainability in fluid power technology' },
  { match: /automotive/i, prompt: 'Digital product development in automotive production' },
  { match: /design engineering|mechanics/i, prompt: 'Mechanics, design engineering and manufacturing' },
  { match: /industrial engineering/i, prompt: 'Industrial engineering research collections' },
];

function escaped(key) {
  return key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function matchesKey(text, key) {
  // Word-start boundary avoids matching short keys like "ai" inside "maintain".
  return new RegExp(`\\b${escaped(key)}`).test(text);
}

function scoreBook(book, queryWords, boostTerms) {
  const title = (book.title || '').toLowerCase();
  const author = (book.author || '').toLowerCase();
  const genre = (book.genre || '').toLowerCase();
  const subjects = (book.subjects || []).join(' ').toLowerCase();
  const haystack = subjectHaystack(book);
  let score = 0;

  for (const word of queryWords) {
    if (word.length < 3) continue;
    if (title.includes(word)) score += 3;
    if (author.includes(word)) score += 2;
    if (genre.includes(word) || subjects.includes(word)) score += 2;
    if (haystack.includes(word)) score += 1;
  }
  for (const term of boostTerms) {
    if (title.includes(term) || genre.includes(term) || subjects.includes(term) || haystack.includes(term)) {
      score += 3;
    }
  }
  // Mild popularity tie-break so results are stable across catalogs.
  score += (book.rating || 0) * 0.1 + Math.min(book.reviewCount || 0, 200) * 0.001;
  return score;
}

export function conciergePrompts(books, limit = 4) {
  const list = books || [];
  const prompts = [];
  for (const hint of TOPIC_HINTS) {
    const hasBook = list.some((book) =>
      hint.match.test([book.title, book.genre, ...(book.subjects || []), book.description].join(' '))
    );
    if (!hasBook) continue;
    const { books: matches } = recommendBooks(list, hint.prompt, 1);
    if (matches.length > 0) prompts.push(hint.prompt);
    if (prompts.length >= limit) return prompts;
  }
  // Different catalog: fall back to prompts built from actual book titles.
  for (const book of list) {
    const prompt = `Open-access research on ${book.title}`;
    if (recommendBooks(list, prompt, 1).books.length > 0) prompts.push(prompt);
    if (prompts.length >= limit) break;
  }
  return prompts;
}

export function recommendBooks(books, message, limit = 2) {
  const list = books || [];
  const text = (message || '').toLowerCase();
  const boost = BOOSTS.find((candidate) =>
    candidate.keys.some((key) => matchesKey(text, key))
  );
  const terms = boost ? boost.terms : [];
  const queryWords = text.split(/[^a-z0-9]+/).filter(Boolean);

  const ranked = list
    .map((book) => ({ book, score: scoreBook(book, queryWords, terms) }))
    .sort((a, b) => b.score - a.score)
    .slice(0, limit);
  const matched = ranked.filter((entry) => entry.score > 0);
  const results = ranked.map((entry) => entry.book);

  let reply;
  if (boost) {
    reply = boost.reply;
  } else if (matched.length > 0) {
    reply = 'Here are the closest open-access books in our catalog:';
  } else {
    reply =
      "I don't have an exact match for that in the catalog. These books are the closest starting point:";
  }

  return {
    reply,
    books: results,
    bookIds: results.map((book) => book.id),
    matchedTerm: boost ? boost.label : '',
  };
}
