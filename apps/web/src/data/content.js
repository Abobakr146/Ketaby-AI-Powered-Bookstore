// Static UI content that is NOT book data:
// - SHELVES: the four subject shelves on the home page, matched against live
//   catalogue metadata (genre, subjects, title, description).
// - DEFAULT_JOURNAL: offline fallback for the Issue 01 article; with the API
//   running the journal comes from JournalArticle (`python manage.py seed_journal`).

export const SHELVES = [
  {
    id: 'manufacturing-systems',
    number: '01',
    title: 'Manufacturing & machines',
    subtitle: 'Thermal issues, machine tools, mechanics & industrial engineering',
    bg: '#D5DED2',
    keywords: [
      'thermal',
      'machine tool',
      'machines, tools, processes',
      'mechanics, design',
      'mechanical engineering',
      'industrial engineering',
      'production engineering',
      'manufacturing systems',
      'simulation and modeling',
      'metrology',
    ],
  },
  {
    id: 'additive-automation',
    number: '02',
    title: 'Additive & intelligent production',
    subtitle: 'Additive manufacturing, AI, robotics & automation',
    bg: '#D8BD8A',
    keywords: [
      'additive manufacturing',
      'artificial intelligence',
      'machine learning',
      'deep learning',
      'robotics',
      'automation',
      'mechatronics',
      'cyber-physical',
      'digital product',
      'software-defined',
      'data-driven',
      'computer-aided',
    ],
  },
  {
    id: 'sustainable-engineering',
    number: '03',
    title: 'Sustainability & circular economy',
    subtitle: 'Circular design, fluid power & energy transition',
    bg: '#E3C8B4',
    keywords: [
      'circular economy',
      'circular design',
      'sustainability',
      'sustainable',
      'waste management',
      'electrification',
      'energy systems',
      'fluid power',
      'environmental monitoring',
      'resilient supply chains',
    ],
  },
  {
    id: 'open-research',
    number: '04',
    title: 'Open research collections',
    subtitle: 'Conference proceedings, symposia & decennial volumes',
    bg: '#D3DDD6',
    keywords: [
      'conference proceedings',
      'international conference',
      'symposium',
      'decennial',
      'a decade of research',
      'peer-reviewed contributions',
    ],
  },
];

export const DEFAULT_JOURNAL = {
  issueLabel: 'THE FOLIO JOURNAL / ISSUE 01',
  headline: 'In praise of the unfinished shelf.',
  dek:
    "Why the books we haven't read yet are a beautiful reminder of everything still waiting to be discovered.",
  body:
    'We often treat unread books on our nightstand as quiet obligations. Yet every spine waiting its turn is an invitation for a future version of you—a map of possibility rather than a to-do list.',
  quote: 'A bookshelf is not a to-do list. It is a map of possibility.',
  quoteAttribution: 'A NOTE FROM OUR EDITORS',
};
