// Sample reader notes shown on the book details page. These are illustrative
// examples for every title in the catalogue; real reader reviews returned by
// the API are displayed alongside them.

const EXAMPLE_REVIEWS = {
  'art-of-noticing': [
    {
      id: 'ex-art-of-noticing-1',
      author: 'Maya R.',
      badge: 'Verified reader',
      rating: 5,
      title: 'A gentle shift in attention',
      quote:
        'I started noticing the light on my walk to work again. Marsh writes with such warmth and precision that ordinary moments begin to feel worth collecting.',
    },
    {
      id: 'ex-art-of-noticing-2',
      author: 'Jonah P.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Quietly life-changing',
      quote:
        'The kind of book you keep beside your bed and open at random. Each essay left me a little calmer and a little more curious.',
    },
    {
      id: 'ex-art-of-noticing-3',
      author: 'Priya S.',
      badge: 'Verified reader',
      rating: 4,
      title: 'Beautifully observed',
      quote:
        'Short enough to read in a sitting, but the observations stayed with me for days. A lovely reminder to slow down and look again.',
    },
  ],
  'quieter-kind-of-life': [
    {
      id: 'ex-quieter-kind-of-life-1',
      author: 'Elena T.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Permission to slow down',
      quote:
        'I have recommended this to three friends already. The chapters on intentional mornings made me rethink how I start my day.',
    },
    {
      id: 'ex-quieter-kind-of-life-2',
      author: 'Marcus L.',
      badge: 'Verified reader',
      rating: 4,
      title: 'Thoughtful and practical',
      quote:
        'Not just philosophy — there are small, doable ideas here. I finished it feeling lighter and more in control of my calendar.',
    },
    {
      id: 'ex-quieter-kind-of-life-3',
      author: 'Noor A.',
      badge: 'Verified reader',
      rating: 5,
      title: 'A deep breath in book form',
      quote:
        'The writing is unhurried in the best way. It felt like a long conversation with a wise friend who knows when to say nothing at all.',
    },
  ],
  'room-to-breathe': [
    {
      id: 'ex-room-to-breathe-1',
      author: 'Clara M.',
      badge: 'Verified reader',
      rating: 5,
      title: 'More margin, less noise',
      quote:
        'Every chapter gave me something to put down rather than add to my list. I loved the gentle case for unhurried afternoons.',
    },
    {
      id: 'ex-room-to-breathe-2',
      author: 'David K.',
      badge: 'Verified reader',
      rating: 4,
      title: 'Calming and clear',
      quote:
        'A grounded guide to clearing mental clutter. I kept a pencil nearby because so many lines felt worth underlining.',
    },
    {
      id: 'ex-room-to-breathe-3',
      author: 'Sofia G.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Exactly what I needed',
      quote:
        'Read it over a quiet weekend and came away with a simpler evening routine and a much kinder inner voice.',
    },
  ],
  'small-wonders': [
    {
      id: 'ex-small-wonders-1',
      author: 'Hannah W.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Luminous little essays',
      quote:
        'The piece on handwritten marginalia made me pull out an old paperback and start scribbling again. Charming from first page to last.',
    },
    {
      id: 'ex-small-wonders-2',
      author: 'Theo B.',
      badge: 'Verified reader',
      rating: 4,
      title: 'A book to savour',
      quote:
        'I read one essay each morning with coffee. It is a small book, but it makes the whole day feel larger.',
    },
    {
      id: 'ex-small-wonders-3',
      author: 'Amara N.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Soft and restorative',
      quote:
        'A lovely collection about the rituals that hold a week together. Beautiful prose and zero pretension.',
    },
  ],
  'space-between': [
    {
      id: 'ex-space-between-1',
      author: 'Rosa F.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Warm and deeply human',
      quote:
        'The friendships in this novel felt completely real. I wanted to stay in its world long after the final chapter.',
    },
    {
      id: 'ex-space-between-2',
      author: 'Liam C.',
      badge: 'Verified reader',
      rating: 4,
      title: 'A quiet turning point',
      quote:
        'A story about second chances told with restraint and grace. The coastal setting is practically a character of its own.',
    },
    {
      id: 'ex-space-between-3',
      author: 'Imani J.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Perfect weekend read',
      quote:
        'Tender without being sentimental and honest without being heavy. I closed it feeling hopeful about people.',
    },
  ],
  'where-we-begin-again': [
    {
      id: 'ex-where-we-begin-again-1',
      author: 'Evelyn D.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Letters and memory',
      quote:
        'The interwoven letters broke my heart a little and put it back together. A beautiful portrait of starting over.',
    },
    {
      id: 'ex-where-we-begin-again-2',
      author: 'Samuel O.',
      badge: 'Verified reader',
      rating: 4,
      title: 'Intimate and moving',
      quote:
        'I loved how the books the characters read carried the story forward. It is about grief, yes, but also about the small courage of beginning again.',
    },
    {
      id: 'ex-where-we-begin-again-3',
      author: 'Leila H.',
      badge: 'Verified reader',
      rating: 5,
      title: 'A new favourite',
      quote:
        'The coastal town setting and the letters give this novel a timeless feel. I was completely absorbed by the last fifty pages.',
    },
  ],
  'supabase-71': [
    {
      id: 'ex-supabase-71-1',
      author: 'Dr. L. Hartmann',
      badge: 'Verified reader',
      rating: 5,
      title: 'Essential thermal modelling reference',
      quote:
        'A comprehensive collection of the latest research on thermal error prediction. The case studies from industrial partners make it especially useful.',
    },
    {
      id: 'ex-supabase-71-2',
      author: 'A. Chatterjee',
      badge: 'Verified reader',
      rating: 4,
      title: 'Strong proceedings',
      quote:
        'Well organised and very current. The sections on simulation methods and experimental validation are particularly strong.',
    },
    {
      id: 'ex-supabase-71-3',
      author: 'T. Moreau',
      badge: 'Verified reader',
      rating: 5,
      title: 'Valuable for machine tool designers',
      quote:
        'I referenced several papers while working on a spindle thermal compensation project. Open access and easy to navigate.',
    },
  ],
  'supabase-72': [
    {
      id: 'ex-supabase-72-1',
      author: 'Dr. K. Weber',
      badge: 'Verified reader',
      rating: 5,
      title: 'The current state of the art',
      quote:
        'An excellent follow-up to the 2023 proceedings. The discussion of compensation strategies under real job shop conditions is first rate.',
    },
    {
      id: 'ex-supabase-72-2',
      author: 'M. Tanaka',
      badge: 'Verified reader',
      rating: 5,
      title: 'Bridges theory and industry',
      quote:
        'Precision requirements keep rising and this volume reflects that. A must-read for anyone researching thermal behaviour in machine tools.',
    },
    {
      id: 'ex-supabase-72-3',
      author: 'S. Almeida',
      badge: 'Verified reader',
      rating: 4,
      title: 'Detailed and up to date',
      quote:
        'Good balance of modelling, metrology and control. Some chapters are dense, but the quality of the contributions is consistently high.',
    },
  ],
  'supabase-73': [
    {
      id: 'ex-supabase-73-1',
      author: 'G. Esposito',
      badge: 'Verified reader',
      rating: 4,
      title: 'A fascinating institutional review',
      quote:
        'A broad tour of ten years of engineering research at UniNa-DII. The aerospace, marine and energy chapters were my favourites.',
    },
    {
      id: 'ex-supabase-73-2',
      author: 'R. Petrov',
      badge: 'Verified reader',
      rating: 4,
      title: 'Useful cross-disciplinary overview',
      quote:
        'More than a commemorative volume — it gives a clear picture of how the department developed its research lines and collaborations.',
    },
    {
      id: 'ex-supabase-73-3',
      author: 'C. Mensah',
      badge: 'Verified reader',
      rating: 5,
      title: 'Rich in ideas',
      quote:
        'I picked this up for the mechanical engineering sections and stayed for the statistics and management chapters. Well edited and generously illustrated.',
    },
  ],
  'supabase-74': [
    {
      id: 'ex-supabase-74-1',
      author: 'J. Novak',
      badge: 'Verified reader',
      rating: 5,
      title: 'Clear and practical',
      quote:
        'A great entry point to additive manufacturing. It covers the full workflow without assuming you already know the terminology.',
    },
    {
      id: 'ex-supabase-74-2',
      author: 'P. Nguyen',
      badge: 'Verified reader',
      rating: 4,
      title: 'Solid introduction',
      quote:
        'The overview of standards and design considerations is very helpful. I used it as a primer before a research project.',
    },
    {
      id: 'ex-supabase-74-3',
      author: 'F. Rossi',
      badge: 'Verified reader',
      rating: 5,
      title: 'Educative style works',
      quote:
        'Plenty of technical depth, but written so that students can follow along. The practical examples make the concepts stick.',
    },
  ],
  'supabase-75': [
    {
      id: 'ex-supabase-75-1',
      author: 'H. Lindqvist',
      badge: 'Verified reader',
      rating: 4,
      title: 'Fresh look at fluid power',
      quote:
        'The focus on sustainability and electrification is timely. A nice snapshot of where PhD-level research in the field is heading.',
    },
    {
      id: 'ex-supabase-75-2',
      author: 'D. Okafor',
      badge: 'Verified reader',
      rating: 4,
      title: 'Good breadth of topics',
      quote:
        'From digitalisation to energy efficiency, the symposium papers cover a lot of ground. Useful for finding new directions.',
    },
    {
      id: 'ex-supabase-75-3',
      author: 'A. Silva',
      badge: 'Verified reader',
      rating: 5,
      title: 'Strong research collection',
      quote:
        'Concise, peer-reviewed papers with clear methodology. I appreciated the mix of component-level and system-level studies.',
    },
  ],
  'supabase-76': [
    {
      id: 'ex-supabase-76-1',
      author: 'N. Papadopoulos',
      badge: 'Verified reader',
      rating: 4,
      title: 'AI in manufacturing, applied',
      quote:
        'A practical set of papers on machine learning in production. The generative AI sections were especially thought-provoking.',
    },
    {
      id: 'ex-supabase-76-2',
      author: 'E. Fischer',
      badge: 'Verified reader',
      rating: 3,
      title: 'Interesting but uneven',
      quote:
        'Some contributions are excellent while others are quite specialised. Still a valuable overview of the symposium.',
    },
    {
      id: 'ex-supabase-76-3',
      author: 'V. Kumar',
      badge: 'Verified reader',
      rating: 4,
      title: 'Timely and relevant',
      quote:
        'Covers both the opportunities and the integration challenges of AI on the shop floor. Good reference for industrial research.',
    },
  ],
  'supabase-77': [
    {
      id: 'ex-supabase-77-1',
      author: 'S. Bauer',
      badge: 'Verified reader',
      rating: 5,
      title: 'Strong automotive production papers',
      quote:
        'The thematic structure makes it easy to jump to what you need. Digital methods and models sections are particularly good.',
    },
    {
      id: 'ex-supabase-77-2',
      author: 'F. Dubois',
      badge: 'Verified reader',
      rating: 4,
      title: 'Very current research',
      quote:
        'A useful record of SCAP2024. The papers on virtual validation and production planning connect well to real industry problems.',
    },
    {
      id: 'ex-supabase-77-3',
      author: 'M. Costa',
      badge: 'Verified reader',
      rating: 4,
      title: 'Good conference volume',
      quote:
        'Well produced and readable for a proceedings. I found several ideas relevant to our digitalisation roadmap.',
    },
  ],
  'supabase-78': [
    {
      id: 'ex-supabase-78-1',
      author: 'J. Meier',
      badge: 'Verified reader',
      rating: 4,
      title: 'Software-defined manufacturing explained',
      quote:
        'The book gives a coherent picture of where automotive production is heading. Data-driven technologies and sustainability chapters stand out.',
    },
    {
      id: 'ex-supabase-78-2',
      author: 'R. Ibrahim',
      badge: 'Verified reader',
      rating: 4,
      title: 'Resilient supply chains',
      quote:
        'A solid set of peer-reviewed contributions from ARENA2036. The balance between research and industrial application is good.',
    },
    {
      id: 'ex-supabase-78-3',
      author: 'K. Larsen',
      badge: 'Verified reader',
      rating: 5,
      title: 'Excellent reference',
      quote:
        'I came for the supply chain resilience material and found the whole volume useful. Clear figures and well referenced.',
    },
  ],
  'supabase-79': [
    {
      id: 'ex-supabase-79-1',
      author: 'L. Moretti',
      badge: 'Verified reader',
      rating: 4,
      title: 'Broad and actionable',
      quote:
        'A genuinely interdisciplinary look at the circular economy. The case studies on construction and fashion make it feel practical.',
    },
    {
      id: 'ex-supabase-79-2',
      author: 'S. Andersen',
      badge: 'Verified reader',
      rating: 4,
      title: 'Useful for policy and practice',
      quote:
        'The lifecycle assessment and business model sections are strong. A good bridge between academic research and real implementation.',
    },
    {
      id: 'ex-supabase-79-3',
      author: 'M. Haddad',
      badge: 'Verified reader',
      rating: 5,
      title: 'A hopeful, rigorous read',
      quote:
        'Covers the hard problems honestly while showing what is already working. Valuable for anyone working on sustainability.',
    },
  ],
  'supabase-80': [
    {
      id: 'ex-supabase-80-1',
      author: 'A. Bernard',
      badge: 'Verified reader',
      rating: 5,
      title: 'Excellent design engineering papers',
      quote:
        'The joint conference proceedings bring together strong work on mechanics and integrated product design. The manufacturing chapters are a highlight.',
    },
    {
      id: 'ex-supabase-80-2',
      author: 'T. Nakamura',
      badge: 'Verified reader',
      rating: 4,
      title: 'Wide-ranging and well edited',
      quote:
        'A lot of ground covered, from industrial methods to advanced manufacturing. Good reference for researchers and design engineers.',
    },
    {
      id: 'ex-supabase-80-3',
      author: 'E. Papadaki',
      badge: 'Verified reader',
      rating: 5,
      title: 'Worth the shelf space',
      quote:
        'Even as a 2020 conference volume it remains highly relevant. The papers are concise and easy to dip into.',
    },
  ],
};

export function exampleReviewsFor(book) {
  if (!book) return [];
  const explicit = EXAMPLE_REVIEWS[book.slug];
  if (explicit) return explicit;

  const title = book.title || 'this book';
  const author = book.author || 'the author';
  const genre = book.genre || book.category || 'this shelf';

  return [
    {
      id: `ex-${book.id || title}-1`,
      author: 'Maya R.',
      badge: 'Verified reader',
      rating: 5,
      title: 'A wonderful find',
      quote: `A wonderful introduction to ${title}. ${author} writes with clarity and care, and I came away with several ideas I am still thinking about.`,
    },
    {
      id: `ex-${book.id || title}-2`,
      author: 'Jonah P.',
      badge: 'Verified reader',
      rating: 4,
      title: 'Worth your time',
      quote: `An engaging read from the ${genre} shelf. It is thoughtful, well paced, and easy to recommend to fellow readers.`,
    },
    {
      id: `ex-${book.id || title}-3`,
      author: 'Priya S.',
      badge: 'Verified reader',
      rating: 5,
      title: 'Glad I picked it up',
      quote: `A rewarding book with a strong voice. I finished it in a few sittings and already want to revisit my favourite passages.`,
    },
  ];
}
