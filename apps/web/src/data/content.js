// Static UI content that is NOT book data:
// - MOODS: the four "What are you in the mood for?" shelves on the home page.
// - DEFAULT_JOURNAL: offline fallback for the Issue 01 article; with the API
//   running the journal comes from JournalArticle (`python manage.py seed_journal`).

export const MOODS = [
  {
    id: 'little-escape',
    number: '01',
    title: 'A little escape',
    subtitle: 'Fiction that takes you elsewhere',
    bg: '#D5DED2',
  },
  {
    id: 'fresh-perspective',
    number: '02',
    title: 'A fresh perspective',
    subtitle: 'Ideas that stay with you',
    bg: '#D8BD8A',
  },
  {
    id: 'true-story',
    number: '03',
    title: 'A true story',
    subtitle: 'Lives worth getting to know',
    bg: '#E3C8B4',
  },
  {
    id: 'slower-moment',
    number: '04',
    title: 'A slower moment',
    subtitle: 'Make a little room for yourself',
    bg: '#D3DDD6',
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
