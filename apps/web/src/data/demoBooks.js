// Fallback catalogue used when the Django GraphQL API (apps/api) is
// unreachable or has no published books. These are the six books hard-coded
// in the original aliragy-patch-2 App.jsx; the same books can be seeded into
// Postgres with `python manage.py seed_demo_books`, in which case the API
// versions (UUID ids) are used instead.

export const DEMO_BOOKS = [
  {
    id: 'art-of-noticing',
    title: 'The art of noticing',
    coverTitle: ['The art of', 'noticing'],
    author: 'Elena Marsh',
    price: 24,
    category: 'A FRESH PERSPECTIVE',
    genre: 'Personal growth',
    language: 'English',
    format: 'Paperback',
    pages: 256,
    rating: 4.8,
    reviewCount: 128,
    moodId: 'fresh-perspective',
    cardBg: '#EBE3FC',
    coverBg: '#FF7349',
    description:
      'A small invitation to pay attention. Through thoughtful essays and everyday observations, Elena Marsh helps us rediscover the extraordinary hiding in ordinary moments.',
    closerLook:
      'What if a more meaningful life begins not with doing more, but with noticing more? This warm, practical collection explores attention, creativity, and the beauty of being present.',
    publisher: 'Published by Field Notes Press · 2025',
    isbn: 'ISBN 978-1-4028-9462-6',
    authorBio:
      'Elena writes about everyday creativity and the quiet art of paying attention. This is her third collection of essays.',
    finishedDate: '12 May 2026',
  },
  {
    id: 'space-between',
    title: 'The space between',
    coverTitle: ['The space', 'between'],
    author: 'Nora Ellis',
    price: 22,
    category: 'FOR THE THOUGHTFUL SOUL',
    genre: 'Literary fiction',
    language: 'English',
    format: 'Paperback',
    pages: 312,
    rating: 4.6,
    reviewCount: 94,
    moodId: 'little-escape',
    cardBg: '#EDE9DF',
    coverBg: '#C6B7FA',
    description:
      'A warm, grounded novel about second chances, unexpected friendships, and the quiet turning points that reshape a life.',
    closerLook:
      'Set across two seasons in a quiet bookshop by the river, Nora Ellis crafts an intimate story about the pauses between chapters.',
    publisher: 'Published by Harbor & Ink · 2026',
    isbn: 'ISBN 978-1-4028-9510-4',
    authorBio:
      'Nora Ellis is a novelist whose work explores memory, community, and the small kindnesses that hold people together.',
    finishedDate: '28 Apr 2026',
  },
  {
    id: 'quieter-kind-of-life',
    title: 'A quieter kind of life',
    coverTitle: ['A quieter', 'kind of life'],
    author: 'James Holloway',
    price: 26,
    category: 'A MOMENT OF CALM',
    genre: 'Philosophy',
    language: 'English',
    format: 'Paperback',
    pages: 224,
    rating: 4.9,
    reviewCount: 162,
    moodId: 'slower-moment',
    cardBg: '#E3DDFB',
    coverBg: '#D6FC51',
    description:
      'Reflections on stepping off the treadmill of constant urgency, building intentional mornings, and making room for deep reading.',
    closerLook:
      'Part memoir, part field guide, James Holloway shows how small shifts in daily rhythm create space for clarity and calm.',
    publisher: 'Published by Stillwater Press · 2025',
    isbn: 'ISBN 978-1-4028-9488-6',
    authorBio:
      'James Holloway is an essayist and cultural observer writing on slow living, architecture, and attention.',
    finishedDate: '19 Apr 2026',
  },
  {
    id: 'where-we-begin-again',
    title: 'Where we begin again',
    coverTitle: ['Where we', 'begin', 'again'],
    author: 'Clara Bennett',
    price: 19,
    category: 'A STORY TO GET LOST IN',
    genre: 'Literary fiction',
    language: 'English',
    format: 'Paperback',
    pages: 286,
    rating: 4.7,
    reviewCount: 83,
    moodId: 'true-story',
    cardBg: '#F4E1D6',
    coverBg: '#E6C9FF',
    description:
      'An intimate portrait of starting over in a coastal town, woven with letters, memory, and the books that carry us through.',
    closerLook:
      'Told through found letters and late-night conversations, Clara Bennett captures the tender courage of beginning anew.',
    publisher: 'Published by Tidewater Books · 2026',
    isbn: 'ISBN 978-1-4028-9533-3',
    authorBio:
      'Clara Bennett writes lyrical fiction rooted in coastal towns, family history, and second acts.',
    finishedDate: '10 Apr 2026',
  },
  {
    id: 'small-wonders',
    title: 'Small wonders',
    coverTitle: ['Small', 'wonders'],
    author: 'Elena Marsh',
    price: 20,
    category: 'A FRESH PERSPECTIVE',
    genre: 'Memoir & essays',
    language: 'English',
    format: 'Paperback',
    pages: 204,
    rating: 4.5,
    reviewCount: 71,
    moodId: 'fresh-perspective',
    cardBg: '#EBE3FC',
    coverBg: '#FF7349',
    description:
      'Short, luminous essays celebrating morning walks, handwritten marginalia, and the quiet rituals that anchor our weeks.',
    closerLook:
      'A companion volume to The art of noticing, perfect for keeping on a bedside table and reading a few pages at a time.',
    publisher: 'Published by Field Notes Press · 2024',
    isbn: 'ISBN 978-1-4028-9401-5',
    authorBio:
      'Elena writes about everyday creativity and the quiet art of paying attention.',
    finishedDate: '02 Mar 2026',
  },
  {
    id: 'room-to-breathe',
    title: 'Room to breathe',
    coverTitle: ['Room to', 'breathe'],
    author: 'James Holloway',
    price: 23,
    category: 'A MOMENT OF CALM',
    genre: 'Personal growth',
    language: 'English',
    format: 'Hardcover',
    pages: 240,
    rating: 4.6,
    reviewCount: 64,
    moodId: 'slower-moment',
    cardBg: '#E3DDFB',
    coverBg: '#D6FC51',
    description:
      'An invitation to clear mental clutter, honor unhurried afternoons, and design a life with generous margins.',
    closerLook:
      'With calm, grounded prose, Holloway examines why boredom and stillness are essential ingredients for original thought.',
    publisher: 'Published by Stillwater Press · 2025',
    isbn: 'ISBN 978-1-4028-9499-2',
    authorBio:
      'James Holloway is an essayist and cultural observer writing on slow living, architecture, and attention.',
    finishedDate: '18 Feb 2026',
  },
];

export const MOODS = [
  {
    id: 'little-escape',
    number: '01',
    title: 'A little escape',
    subtitle: 'Fiction that takes you elsewhere',
    bg: '#C8BAFA',
  },
  {
    id: 'fresh-perspective',
    number: '02',
    title: 'A fresh perspective',
    subtitle: 'Ideas that stay with you',
    bg: '#D6FC51',
  },
  {
    id: 'true-story',
    number: '03',
    title: 'A true story',
    subtitle: 'Lives worth getting to know',
    bg: '#FF8B6A',
  },
  {
    id: 'slower-moment',
    number: '04',
    title: 'A slower moment',
    subtitle: 'Make a little room for yourself',
    bg: '#E4C6FF',
  },
];

export const DEMO_REVIEWS = [
  {
    id: 'r1',
    author: 'Alex Morgan',
    badge: 'Verified reader',
    rating: 5,
    quote:
      'A lovely reminder to slow down. I found myself noticing the little things long after the last page.',
  },
  {
    id: 'r2',
    author: 'Sam Taylor',
    badge: 'Verified reader',
    rating: 5,
    quote:
      'Thoughtful without being heavy. The kind of book you underline and pass to a friend.',
  },
  {
    id: 'r3',
    author: 'Jamie Lee',
    badge: 'Verified reader',
    rating: 5,
    quote:
      'Beautiful little essays. Best enjoyed a few pages at a time, with your morning coffee.',
  },
];

// Offline fallback for the journal section/modal — the same Issue 01 that
// seed_demo_books creates in the database (served via GraphQL when the API
// is reachable, which is the normal path).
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
