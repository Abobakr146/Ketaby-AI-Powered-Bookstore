import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import {
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  ADMIN_URL,
  BOOK_IDS,
  CLIPS_DIR,
  PYTHON,
  RAW_DIR,
  ROOT,
  STORE_URL,
  ClipRecorder,
  applyZoom,
  encodeFrames,
  ensureDir,
  installOverlay,
  launchBrowser,
  newPage,
  prepareReaderPage,
  prepareStorePage,
  probeDuration,
  seedDemo,
  signInStore,
  sleep,
  waitForAppReady,
} from '../lib/recorder.mjs';
import {
  callout,
  clearOverlays,
  clickAndType,
  clickEl,
  highlightEl,
  hoverEl,
  initCursor,
  moveTo,
  moveToEl,
  rectOf,
  scrollBy,
  scrollToEl,
  scrollTop,
  smoothScrollTo,
  typeText,
  waitForGone,
  waitForText,
} from '../lib/actions.mjs';

const SCRIPT = JSON.parse(fs.readFileSync(path.join(ROOT, 'script.json'), 'utf8'));
const VO_DURATION = Object.fromEntries(
  SCRIPT.segments.map((segment) => [segment.id, probeDuration(path.join(ROOT, 'audio', 'vo', `${segment.id}.mp3`))])
);

const BOOK = {
  circularTitle: 'Advances in Circular Economy',
  fluidTitle: 'Fluid Power Technology',
  circularFull: 'Advances in Circular Economy: Bridging Research and Practice',
  fluidFull: 'Advancements in Fluid Power Technology: Sustainability, Electrification, and Digitalization',
};

// --- Shared setup helpers (not recorded) ------------------------------------

async function markByText(page, text, selector = 'div') {
  return page.evaluate(
    ([needle, sel]) => {
      const nodes = [...document.querySelectorAll(sel)];
      const matches = nodes.filter((node) => (node.innerText || node.textContent || '').includes(needle));
      // Choose the deepest / smallest matching element that still contains the text.
      const target = matches
        .filter((node) => !matches.some((other) => other !== node && node.contains(other)))
        .sort((a, b) => a.textContent.length - b.textContent.length)[0];
      if (!target) return null;
      target.setAttribute('data-demo-mark', '1');
      return true;
    },
    [text, selector]
  );
}

async function waitBookPage(page, titlePart) {
  await page.waitForFunction(
    (needle) => {
      const h1 = document.querySelector('main h1');
      return Boolean(h1 && h1.textContent.includes(needle));
    },
    titlePart,
    { timeout: 12000 }
  );
  await sleep(450);
}

async function waitHomeRecs(page) {
  await page.waitForSelector('#for-you', { timeout: 15000 });
  await page.waitForFunction(
    () => {
      const el = document.querySelector('#for-you');
      return el && !el.innerText.includes('Curating your next reads') && el.querySelectorAll('.group').length > 0;
    },
    { timeout: 15000 }
  );
  await sleep(400);
}

async function gotoDiscoverFresh(page) {
  await page.getByRole('button', { name: 'Browse the catalog', exact: true }).click();
  await page.getByRole('heading', { name: /Peer-reviewed books/ }).waitFor({ timeout: 10000 });
  await sleep(550);
}

async function gotoCircularBookFromDiscover(page) {
  await gotoDiscoverFresh(page);
  const card = page.locator('h3').filter({ hasText: BOOK.circularTitle }).first();
  await card.scrollIntoViewIfNeeded();
  await card.click();
  await waitBookPage(page, BOOK.circularTitle);
}

async function goToReviewsSection(page) {
  const heading = page.getByRole('heading', { name: 'A conversation between readers.' });
  await scrollToEl(page, heading, { top: 110, duration: 850 });
  await sleep(650);
}

async function setupCheckout(page) {
  await page.getByRole('button', { name: 'Browse the catalog', exact: true }).click();
  await page.getByRole('heading', { name: /Peer-reviewed books/ }).waitFor({ timeout: 10000 });
  await sleep(350);
  const card = page.locator('h3').filter({ hasText: BOOK.circularTitle }).first();
  await card.click();
  await waitBookPage(page, BOOK.circularTitle);
  const buy = page.getByRole('button', { name: /Buy ebook/i }).first();
  await buy.scrollIntoViewIfNeeded();
  await buy.click();
  await sleep(500);
  await page.getByRole('button', { name: /Bag \(/ }).click();
  await page.getByRole('heading', { name: /Your next chapter, in the bag/ }).waitFor({ timeout: 8000 });
  await page.locator('input[placeholder="Promo code"]').fill('FOLIO10');
  await page.getByRole('button', { name: 'Apply', exact: true }).click();
  await sleep(400);
  await page.getByRole('button', { name: 'Continue to checkout' }).click();
  await page.getByRole('heading', { name: 'Almost in your library.' }).waitFor({ timeout: 8000 });
  await sleep(600);
}

async function setupDiscoverSemantic(page, queryText) {
  await page.getByRole('button', { name: 'Discover', exact: true }).click();
  await page.getByRole('heading', { name: /Peer-reviewed books/ }).waitFor({ timeout: 8000 });
  await sleep(400);
  const input = page.locator('input[placeholder^="Search by title"]');
  await input.fill(queryText);
  await sleep(500);
  await page.waitForFunction(
    () => {
      const body = document.body.innerText;
      return body.includes('matching book') && !body.includes('Searching semantically…') && !body.includes('Searching the shelves by meaning');
    },
    { timeout: 25000 }
  );
  await sleep(600);
}

async function openLibrary(page) {
  await page.getByRole('button', { name: 'My library' }).click();
  await page.getByRole('heading', { name: 'The books you own.' }).waitFor({ timeout: 8000 });
  await page.waitForFunction(() => !document.body.innerText.includes('Opening your library'), { timeout: 8000 });
  await sleep(900);
}

async function gotoCircularReviews(page) {
  await openLibrary(page);
  const article = page.locator('article').filter({ hasText: BOOK.circularTitle }).first();
  await article.waitFor({ timeout: 8000 });
  await article.getByRole('button', { name: 'Book details' }).click();
  await waitBookPage(page, BOOK.circularTitle);
  await goToReviewsSection(page);
}

async function openReviewModal(page) {
  const writeBtn = page.getByRole('button', { name: 'Write a review' }).first();
  await writeBtn.scrollIntoViewIfNeeded();
  await writeBtn.click();
  await page.getByRole('dialog').waitFor({ timeout: 6000 });
  await sleep(350);
}

async function fillReviewModal(page) {
  const dialog = page.locator('[role="dialog"]');
  await dialog.getByRole('radio', { name: '5 stars' }).click();
  await dialog.locator('#review-title').fill('A clear, practical guide to circular design');
  await dialog.locator('#review-body').fill(
    'The case studies make the circular economy tangible. I really valued the practical frameworks for redesigning products and keeping materials in use for longer.'
  );
  await sleep(350);
}

async function prepareAdminClip(page, { login = true } = {}) {
  await page.goto(ADMIN_URL, { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('input[autocomplete="username"]', { timeout: 15000 });
  await waitForAppReady(page);
  await sleep(400);
  await applyZoom(page);
  if (login) {
    await page.locator('input[autocomplete="username"]').fill(ADMIN_EMAIL);
    await page.locator('input[autocomplete="current-password"]').fill(ADMIN_PASSWORD);
    await page.getByRole('button', { name: /Sign in/i }).click();
    await page.getByRole('heading', { name: 'Dashboard' }).waitFor({ timeout: 15000 });
    await page.waitForFunction(() => !document.body.innerText.includes('Loading dashboard'), { timeout: 15000 });
    await sleep(900);
  }
  await installOverlay(page);
}

async function waitStorefrontPageReady(page) {
  // SPA pages keep the overlay when only React state changes. If a full
  // navigation happened, re-install the layer.
  const has = await page.evaluate(() => Boolean(window.__demo));
  if (!has) await installOverlay(page);
}

// Load the moderation models and Gemini client inside the running API process
// before the take, so the on-camera "Submitting…" wait stays short. The
// throwaway review is removed immediately afterwards.
let moderationWarmed = false;
async function warmModeration(page) {
  if (moderationWarmed) return;
  console.log('  … warming moderation pipeline');
  const result = await page.evaluate(
    async ({ bookId }) => {
      const csrfRes = await fetch('/api/csrf/', { credentials: 'include' });
      const csrf = (await csrfRes.json()).csrfToken;
      const res = await fetch('/graphql/', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          query: `mutation ($bookId: UUID!, $rating: Int!, $title: String, $body: String) {
            createReview(bookId: $bookId, rating: $rating, title: $title, body: $body) {
              review { id status }
            }
          }`,
          variables: {
            bookId,
            rating: 5,
            title: 'Warm-up screening check',
            body: 'A harmless warm-up note used to load the moderation pipeline before recording.',
          },
        }),
      });
      return res.json().catch(() => null);
    },
    { bookId: BOOK_IDS.circular }
  );
  console.log('  … moderation warm-up response:', JSON.stringify(result).slice(0, 180));
  await sleep(300);
  execFileSync(
    PYTHON,
    [
      'manage.py',
      'shell',
      '-c',
      "from apps.reviews.models import Review; Review.objects.filter(title='Warm-up screening check').delete()",
    ],
    { cwd: path.resolve(ROOT, '..', 'apps', 'api'), stdio: 'pipe' }
  );
  moderationWarmed = true;
}

// --- Clips ------------------------------------------------------------------

const CLIPS = {
  // ===== Chapter 1: purchasing → reading ==================================
  s1_discover: {
    section: 1,
    async setup(page) {
      await prepareStorePage(page);
      await initCursor(page, 1640, 760);
    },
    async run(page, rec) {
      await sleep(450);
      await clickEl(page, page.getByRole('button', { name: 'Browse the catalog', exact: true }), {
        duration: 780,
        waitAfter: 700,
      });
      await page.getByRole('heading', { name: /Peer-reviewed books/ }).waitFor();
      await sleep(450);
      const circularCard = page.locator('main h3').filter({ hasText: BOOK.circularTitle }).first();
      await scrollToEl(page, circularCard, { top: 560, duration: 1200 });
      await sleep(350);
      await hoverEl(page, circularCard, { duration: 700, dx: -50, dy: 5 });
      await sleep(650);
      await moveTo(page, 1650, 820, { duration: 550 });
      await sleep(450);
    },
  },

  s1_book: {
    section: 1,
    async setup(page) {
      await prepareStorePage(page);
      await gotoDiscoverFresh(page);
      const circularCard = page.locator('main h3').filter({ hasText: BOOK.circularTitle }).first();
      await scrollToEl(page, circularCard, { top: 560, duration: 400 });
      await sleep(400);
      await initCursor(page, 1650, 800);
    },
    async run(page, rec) {
      const card = page.locator('main h3').filter({ hasText: BOOK.circularTitle }).first();
      await clickEl(page, card, { duration: 700, settle: 100, dx: -40, dy: 0 });
      await waitBookPage(page, BOOK.circularTitle);
      await sleep(700);
      await moveToEl(page, page.getByText('4 reader reviews').first(), { duration: 700 });
      await sleep(500);
      await smoothScrollTo(page, 400, { duration: 900 });
      await sleep(800);
      await moveTo(page, 1580, 720, { duration: 600 });
      await sleep(500);
    },
  },

  s1_buy: {
    section: 1,
    async setup(page) {
      await prepareStorePage(page);
      await gotoCircularBookFromDiscover(page);
      const buy = page.getByRole('button', { name: /Buy ebook/i }).first();
      await scrollToEl(page, buy, { top: 515, duration: 500 });
      await sleep(400);
      await initCursor(page, 1620, 740);
    },
    async run(page, rec) {
      await sleep(300);
      const buy = page.getByRole('button', { name: /Buy ebook/i }).first();
      await clickEl(page, buy, { duration: 620, waitAfter: 450 });
      await sleep(300);
      await clickEl(page, page.getByRole('button', { name: /Bag \(/ }), { duration: 620, waitAfter: 350 });
      await page.getByRole('heading', { name: /Your next chapter, in the bag/ }).waitFor();
      await sleep(350);
      const promo = page.locator('input[placeholder="Promo code"]');
      await clickAndType(page, promo, 'FOLIO10', { delay: 50, duration: 500 });
      await sleep(180);
      await clickEl(page, page.getByRole('button', { name: 'Apply', exact: true }), {
        duration: 420,
        waitAfter: 350,
      });
      const promoRow = page.getByText('Promo (FOLIO10)');
      await highlightEl(page, promoRow, { duration: 1500, padding: 9, radius: 6 });
      await sleep(300);
      await clickEl(page, page.getByRole('button', { name: 'Continue to checkout' }), {
        duration: 520,
        waitAfter: 350,
      });
      await page.getByRole('heading', { name: 'Almost in your library.' }).waitFor();
      await smoothScrollTo(page, 0, { duration: 550 });
      await moveTo(page, 1580, 760, { duration: 500 });
      await sleep(350);
    },
  },

  s1_checkout: {
    section: 1,
    async setup(page) {
      await prepareStorePage(page);
      await setupCheckout(page);
      await smoothScrollTo(page, 0, { duration: 300 });
      await waitStorefrontPageReady(page);
      await sleep(300);
      await initCursor(page, 1600, 800);
    },
    async run(page, rec) {
      await sleep(300);
      const email = page.locator('input[type="email"]').first();
      await moveToEl(page, email, { duration: 550 });
      await sleep(300);
      const paySection = page.getByRole('heading', { name: 'Payment method' }).first();
      await scrollToEl(page, paySection, { top: 170, duration: 780 });
      await sleep(350);
      await callout(page, {
        label: 'Secure by design',
        text: 'Card fields stay in the browser — never sent or stored.',
        mark: '✦',
        duration: 2900,
      });
      await sleep(250);
      const payBtn = page.getByRole('button', { name: /Pay .* add to library/i }).first();
      await scrollToEl(page, payBtn, { top: 620, duration: 720 });
      await sleep(350);
      await clickEl(page, payBtn, { duration: 620, waitAfter: 320 });
      await page.getByRole('heading', { name: 'Your ebooks are in your library.' }).waitFor({ timeout: 10000 });
      await sleep(550);
      await smoothScrollTo(page, 0, { duration: 550 });
      await moveTo(page, 1560, 760, { duration: 480 });
      await sleep(450);
    },
  },

  s1_library: {
    section: 1,
    async setup(page) {
      await prepareStorePage(page);
      await openLibrary(page);
      await initCursor(page, 1620, 760);
    },
    async run(page, rec) {
      await sleep(450);
      const article = page.locator('article').filter({ hasText: BOOK.circularTitle }).first();
      await article.scrollIntoViewIfNeeded().catch(() => {});
      await sleep(300);
      await highlightEl(page, article, { duration: 2800, padding: 7, radius: 9 });
      await callout(page, {
        label: 'Your digital library',
        text: 'Every owned ebook, with progress saved automatically.',
        mark: '✦',
        duration: 3000,
      });
      const startBtn = article.getByRole('button', { name: /Start reading/i });
      await moveToEl(page, startBtn, { duration: 800 });
      await sleep(900);
    },
  },

  s1_reader: {
    section: 1,
    async setup(page) {
      await prepareReaderPage(page, BOOK_IDS.circular);
      await page.waitForSelector('.reader-scroll canvas, .reader-scroll img', { timeout: 20000 }).catch(() => {});
      await sleep(1100);
      await initCursor(page, 1690, 880);
    },
    async run(page, rec) {
      await sleep(250);
      // Fit whole page.
      await clickEl(page, page.getByRole('button', { name: 'Page', exact: true }), {
        duration: 420,
        settle: 90,
        waitAfter: 600,
      });
      await sleep(250);
      // Jump to page 24.
      const pageInput = page.locator('#reader-page-input');
      await clickEl(page, pageInput, { duration: 450, settle: 90, waitAfter: 100 });
      await page.keyboard.press('Meta+A');
      await sleep(50);
      await page.keyboard.type('24', { delay: 95 });
      await sleep(80);
      await page.keyboard.press('Enter');
      await sleep(950);
      await moveTo(page, 1610, 870, { duration: 380 });
      await sleep(150);
      // Full-text search.
      await clickEl(page, page.getByRole('button', { name: 'Search in book' }), {
        duration: 460,
        settle: 90,
        waitAfter: 260,
      });
      const searchInput = page.locator('.reader-search-input');
      await clickAndType(page, searchInput, 'circular design', {
        delay: 38,
        duration: 420,
        waitBefore: 60,
      });
      await sleep(80);
      await page.keyboard.press('Enter');
      await page.waitForFunction(
        () => document.querySelectorAll('.reader-search-results li').length >= 3,
        { timeout: 12000 }
      );
      await sleep(300);
      await callout(page, {
        label: 'Full-text search',
        text: 'Find ideas across every page — jump straight to the source.',
        mark: '⌕',
        duration: 3000,
      });
      const firstResult = page.locator('.reader-search-results li').first();
      await highlightEl(page, firstResult, { duration: 1800, padding: 6, radius: 6 });
      await sleep(350);
      await clickEl(page, firstResult.locator('button'), {
        duration: 400,
        settle: 90,
        waitAfter: 950,
      });
      // Selecting a result closes the panel; clean the callout before bookmarks.
      await clearOverlays(page);
      await moveTo(page, 1590, 720, { duration: 360 });
      await sleep(180);
      await clickEl(page, page.getByRole('button', { name: /^Bookmarks/ }), {
        duration: 450,
        settle: 90,
        waitAfter: 300,
      });
      const addBookmark = page.getByRole('button', { name: /Bookmark page \d+/ });
      await clickEl(page, addBookmark, { duration: 450, settle: 90, waitAfter: 450 });
      const bookmarkItem = page.locator('.reader-bookmark-item').first();
      await highlightEl(page, bookmarkItem, { duration: 2200, padding: 5, radius: 6 });
      await callout(page, {
        label: 'Bookmarks',
        text: 'Saved to your account — synced across devices.',
        mark: '✦',
        duration: 2600,
      });
      await sleep(450);
    },
  },

  s1_resume: {
    section: 1,
    async setup(page) {
      await prepareStorePage(page);
      await openLibrary(page);
      await initCursor(page, 1640, 780);
    },
    async run(page, rec) {
      await sleep(450);
      const article = page.locator('article').filter({ hasText: BOOK.circularTitle }).first();
      await article.waitFor({ timeout: 8000 });
      const status = article.getByText(/Page \d+ · \d+%/).first();
      await highlightEl(page, article, { duration: 2700, padding: 7, radius: 9 });
      await callout(page, {
        label: 'Resume instantly',
        text: 'Your page, zoom, and place sync to the library.',
        mark: '↻',
        duration: 2900,
      });
      const cont = article.getByRole('button', { name: /Continue reading|Start reading|Read again/i }).first();
      await moveToEl(page, cont, { duration: 750 });
      await sleep(900);
    },
  },

  // ===== Chapter 2: recommendations ========================================
  s2_shelf: {
    section: 2,
    async setup(page) {
      await prepareStorePage(page);
      const heading = page.getByRole('heading', { name: 'Recommended for you' });
      await waitHomeRecs(page);
      await scrollToEl(page, heading, { top: 165, duration: 500 });
      await sleep(500);
      await initCursor(page, 1630, 770);
    },
    async run(page, rec) {
      await sleep(450);
      const cards = page.locator('#for-you .group');
      const first = cards.nth(0);
      await hoverEl(page, first, { duration: 720, dx: -30, dy: 30 });
      await sleep(500);
      const third = cards.nth(2);
      await moveToEl(page, third, { duration: 850, dx: -20, dy: 40 });
      await sleep(450);
      const fourth = cards.nth(3);
      await moveToEl(page, fourth, { duration: 760, dx: -20, dy: 40 });
      await sleep(450);
      await highlightEl(page, page.locator('#for-you .grid').first(), {
        duration: 2500,
        padding: 16,
        radius: 10,
      });
      await sleep(500);
      await moveTo(page, 1620, 820, { duration: 600 });
      await sleep(450);
    },
  },

  s2_prefs: {
    section: 2,
    async setup(page) {
      await prepareStorePage(page);
      const heading = page.getByRole('heading', { name: 'Recommended for you' });
      await waitHomeRecs(page);
      await scrollToEl(page, heading, { top: 165, duration: 500 });
      await page.getByRole('button', { name: /Tune your preferences/i }).click();
      await page.getByRole('heading', { name: /Hello, Nora/ }).waitFor({ timeout: 8000 });
      await sleep(700);
      await page.getByRole('button', { name: 'Reading preferences', exact: true }).click();
      const personalize = page.getByText('Personalize your recommendations', { exact: true });
      await personalize.waitFor({ timeout: 5000 });
      await scrollToEl(page, personalize, { top: 130, duration: 450 });
      await sleep(450);
      await initCursor(page, 1560, 800);
    },
    async run(page, rec) {
      await sleep(350);
      // Inside this form: input[0]=yearly goal, [1]=topics, [2]=authors.
      const form = page.locator('form').filter({ hasText: 'Personalize your recommendations' }).first();
      const topicField = form.locator('input').nth(1);
      const authorField = form.locator('input').nth(2);
      await clickAndType(page, topicField, ', Engineering Design, Mechanical Engineering', {
        delay: 26,
        duration: 680,
      });
      await sleep(250);
      await clickAndType(page, authorField, ', Liselott Ericson', { delay: 28, duration: 650 });
      await sleep(350);
      await highlightEl(page, topicField, { duration: 1400, padding: 5, radius: 5 });
      const saveBtn = form.getByRole('button', { name: 'Save preferences' });
      await sleep(200);
      await clickEl(page, saveBtn, { duration: 520, settle: 100, waitAfter: 700 });
      await sleep(450);
      await callout(page, {
        label: 'Reading preferences',
        text: 'Your topics and authors feed straight into recommendations.',
        mark: '✦',
        duration: 3000,
      });
      await moveTo(page, 1600, 800, { duration: 500 });
      await sleep(500);
    },
  },

  s2_rerank: {
    section: 2,
    async setup(page) {
      await prepareStorePage(page);
      const heading = page.getByRole('heading', { name: 'Recommended for you' });
      await waitHomeRecs(page);
      await scrollToEl(page, heading, { top: 165, duration: 500 });
      await sleep(500);
      await initCursor(page, 1580, 810);
    },
    async run(page, rec) {
      await sleep(350);
      const fluidCard = page.locator('#for-you .group').filter({ hasText: BOOK.fluidTitle }).first();
      await fluidCard.waitFor({ timeout: 6000 });
      await highlightEl(page, fluidCard, { duration: 3200, padding: 10, radius: 8 });
      await callout(page, {
        label: 'Re-ranked for you',
        text: 'Fluid Power now rises to #3 after your preference update.',
        mark: '↑',
        duration: 3300,
      });
      await moveToEl(page, fluidCard.locator('h3'), { duration: 800, dx: -20, dy: 0 });
      await sleep(800);
      await clickEl(page, fluidCard.locator('h3'), { duration: 600, waitAfter: 350 });
      await waitBookPage(page, BOOK.fluidTitle);
      await smoothScrollTo(page, 160, { duration: 650 });
      await moveTo(page, 1560, 760, { duration: 550 });
      await sleep(500);
    },
  },

  s2_why: {
    section: 2,
    async setup(page) {
      await prepareStorePage(page);
      await waitHomeRecs(page);
      const fluidCard = page.locator('#for-you .group').filter({ hasText: BOOK.fluidTitle }).first();
      await fluidCard.scrollIntoViewIfNeeded();
      await fluidCard.locator('h3').click();
      await waitBookPage(page, BOOK.fluidTitle);
      // Wait for why-recommended explanation, then scroll it into view.
      await page.getByText("Why it's recommended").first().waitFor({ timeout: 12000 });
      const explanation = page.getByText('We think you will enjoy this book').first();
      await explanation.waitFor({ timeout: 12000 });
      await scrollToEl(page, explanation, { top: 360, duration: 500 });
      await sleep(550);
      await initCursor(page, 1640, 780);
    },
    async run(page, rec) {
      await sleep(400);
      const explanation = page.getByText('We think you will enjoy this book').first();
      const marked = await markByText(page, "Why it's recommended", 'div');
      const whyCard = page.locator('[data-demo-mark="1"]').first();
      // The marked node is the inner block; walk up to the whole amber card.
      const card = page.locator('main div.bg-\\[\\#EDE5D6\\]').filter({ hasText: "Why it's recommended" }).first();
      await highlightEl(page, card, { duration: 3300, padding: 7, radius: 8 });
      await callout(page, {
        label: "Why it's recommended",
        text: 'Matched on author Liselott Ericson and Mechanical Engineering.',
        mark: '✦',
        duration: 3400,
      });
      await moveToEl(page, explanation, { duration: 800, dx: -80, dy: 4 });
      await sleep(700);
      const chips = card.locator('span').filter({ hasText: /Liselott Ericson|Mechanical Engineering/ });
      if ((await chips.count()) > 0) {
        await moveToEl(page, chips.first(), { duration: 550, dx: 20, dy: 0 });
      }
      await sleep(900);
    },
  },

  // ===== Chapter 3: semantic search =======================================
  s3_search: {
    section: 3,
    async setup(page) {
      await prepareStorePage(page);
      await page.getByRole('button', { name: 'Discover', exact: true }).click();
      await page.getByRole('heading', { name: /Peer-reviewed books/ }).waitFor({ timeout: 8000 });
      await sleep(600);
      await initCursor(page, 1580, 780);
    },
    async run(page, rec) {
      const input = page.locator('input[placeholder^="Search by title"]');
      await clickEl(page, input, { duration: 760, waitAfter: 150 });
      await typeText(page, 'How do we reuse materials and cut waste in manufacturing?', { delay: 24 });
      await sleep(350);
      await page.keyboard.press('Enter');
      await page.waitForFunction(
        () => {
          const body = document.body.innerText;
          return (
            !body.includes('Searching semantically…') &&
            !body.includes('Searching the shelves by meaning') &&
            body.includes('matching book')
          );
        },
        { timeout: 25000 }
      );
      await sleep(500);
      await smoothScrollTo(page, 282, { duration: 850 });
      const badge = page.getByText('Semantic', { exact: true }).first();
      await highlightEl(page, badge, { duration: 3000, padding: 6, radius: 5 });
      await callout(page, {
        label: 'Semantic search',
        text: 'Your question is embedded and matched by meaning.',
        mark: '⌕',
        duration: 3200,
      });
      const topCard = page.locator('main h3').filter({ hasText: BOOK.circularTitle }).first();
      await moveToEl(page, topCard, { duration: 820, dx: -20, dy: 15 });
      await sleep(900);
      await moveTo(page, 1570, 780, { duration: 550 });
      await sleep(500);
    },
  },

  s3_results: {
    section: 3,
    async setup(page) {
      await prepareStorePage(page);
      await setupDiscoverSemantic(page, 'How do we reuse materials and cut waste in manufacturing?');
      await smoothScrollTo(page, 282, { duration: 450 });
      await sleep(450);
      await initCursor(page, 1620, 800);
    },
    async run(page, rec) {
      await sleep(350);
      const badge = page.getByText('Semantic', { exact: true }).first();
      await highlightEl(page, badge, { duration: 2800, padding: 6, radius: 5 });
      await callout(page, {
        label: 'Ranked by relevance',
        text: 'pgvector matches over book-chunk embeddings — no keywords needed.',
        mark: '✦',
        duration: 3600,
      });
      const topCard = page.locator('main h3').filter({ hasText: BOOK.circularTitle }).first();
      await moveToEl(page, topCard, { duration: 700, dx: -20, dy: -20 });
      await sleep(650);
      await smoothScrollTo(page, 800, { duration: 900 });
      await sleep(750);
      await smoothScrollTo(page, 282, { duration: 900 });
      await sleep(450);
      await clickEl(page, topCard, { duration: 650, waitAfter: 350 });
      await waitBookPage(page, BOOK.circularTitle);
      await moveTo(page, 1590, 770, { duration: 600 });
      await sleep(550);
    },
  },

  // ===== Chapter 4: reviews + moderation + admin ==========================
  s4_write: {
    section: 4,
    async setup(page) {
      await prepareStorePage(page);
      await gotoCircularReviews(page);
      await initCursor(page, 1620, 760);
    },
    async run(page, rec) {
      await sleep(250);
      const writeBtn = page.getByRole('button', { name: 'Write a review' }).first();
      await clickEl(page, writeBtn, { duration: 520, settle: 90, waitAfter: 380 });
      const dialog = page.locator('[role="dialog"]');
      await dialog.waitFor({ timeout: 6000 });
      await sleep(250);
      const star = dialog.getByRole('radio', { name: '5 stars' });
      await clickEl(page, star, { duration: 430, settle: 80, waitAfter: 180 });
      const title = dialog.locator('#review-title');
      await clickAndType(page, title, 'A clear, practical guide to circular design', {
        delay: 12,
        duration: 420,
        waitBefore: 50,
      });
      await sleep(100);
      const body = dialog.locator('#review-body');
      await clickAndType(
        page,
        body,
        'The case studies make the circular economy tangible. I really valued the practical frameworks for redesigning products and keeping materials in use for longer.',
        { delay: 5, duration: 430, waitBefore: 50 }
      );
      await sleep(250);
      const submit = dialog.getByRole('button', { name: 'Submit review' });
      await moveToEl(page, submit, { duration: 480 });
      await sleep(650);
    },
  },

  s4_publish: {
    section: 4,
    async setup(page) {
      await prepareStorePage(page);
      await warmModeration(page);
      await gotoCircularReviews(page);
      await openReviewModal(page);
      await fillReviewModal(page);
      await initCursor(page, 1020, 760);
    },
    async run(page, rec) {
      await sleep(300);
      const dialog = page.locator('[role="dialog"]');
      const submit = dialog.getByRole('button', { name: 'Submit review' });
      await clickEl(page, submit, { duration: 640, waitAfter: 220 });
      // AI moderation runs live on submit; wait for the modal to close.
      await dialog.waitFor({ state: 'hidden', timeout: 45000 });
      await sleep(700);
      await waitForText(page, /Review published|Review sent for moderation/, { timeout: 4000 }).catch(() => {});
      await sleep(500);
      // Show the freshly published review at the top of the list.
      const reviewHeading = page.getByRole('heading', { name: 'A clear, practical guide to circular design' }).first();
      if ((await reviewHeading.count()) > 0) {
        await scrollToEl(page, reviewHeading, { top: 430, duration: 650 });
        await sleep(350);
        const card = page.locator('article').filter({ hasText: 'A clear, practical guide to circular design' }).first();
        await highlightEl(page, card, { duration: 3300, padding: 7, radius: 8 });
        await callout(page, {
          label: 'AI moderation',
          text: 'Clear, genuine feedback is screened and published instantly.',
          mark: '✓',
          duration: 3400,
        });
        await moveToEl(page, card.getByText('Helpful').first(), { duration: 650, dx: 30, dy: 10 });
      } else {
        await callout(page, {
          label: 'AI moderation',
          text: 'Clear feedback publishes instantly; uncertain reviews wait for a human.',
          mark: '✓',
          duration: 3400,
        });
      }
      await sleep(900);
    },
  },

  s4_admin: {
    section: 4,
    async setup(page) {
      await page.goto(ADMIN_URL, { waitUntil: 'domcontentloaded' });
      await page.waitForSelector('input[autocomplete="username"]', { timeout: 15000 });
      await waitForAppReady(page);
      await sleep(500);
      await applyZoom(page);
      await installOverlay(page);
      await initCursor(page, 1480, 800);
    },
    async run(page, rec) {
      await sleep(500);
      const userInput = page.locator('input[autocomplete="username"]');
      const passInput = page.locator('input[autocomplete="current-password"]');
      await clickAndType(page, userInput, ADMIN_EMAIL, { delay: 28, duration: 700 });
      await sleep(150);
      await clickAndType(page, passInput, ADMIN_PASSWORD, { delay: 35, duration: 600 });
      await sleep(200);
      await clickEl(page, page.getByRole('button', { name: /Sign in/i }), {
        duration: 650,
        waitAfter: 500,
      });
      await page.getByRole('heading', { name: 'Dashboard' }).waitFor({ timeout: 15000 });
      await page.waitForFunction(() => !document.body.innerText.includes('Loading dashboard'), {
        timeout: 15000,
      });
      await sleep(1000);
      // Highlight the pending reviews KPI (the operational queue we visit next).
      const pendingCard = page.locator('section[aria-label="Key metrics"] > div').filter({ hasText: 'Pending reviews' }).first();
      await highlightEl(page, pendingCard, { duration: 2600, padding: 5, radius: 8 });
      await moveToEl(page, pendingCard, { duration: 750, dx: -20, dy: 15 });
      await callout(page, {
        label: 'Operations console',
        text: 'Orders, revenue, catalogue health, and reviews in one live view.',
        mark: '✦',
        duration: 3300,
      });
      await sleep(700);
      await smoothScrollTo(page, 250, { duration: 800 });
      await sleep(700);
    },
  },

  s4_moderation: {
    section: 4,
    async setup(page) {
      await prepareAdminClip(page, { login: true });
      await initCursor(page, 1550, 790);
    },
    async run(page, rec) {
      await sleep(220);
      await clickEl(page, page.locator('nav a[href="/admin/reviews"]'), {
        duration: 450,
        settle: 90,
        waitAfter: 260,
      });
      await page.getByRole('heading', { name: 'Reviews', exact: true }).waitFor({ timeout: 8000 });
      await page.waitForFunction(() => !document.body.innerText.includes('Loading'), { timeout: 8000 });
      await sleep(320);
      // Pause on the queue with the AI moderation note.
      const firstRow = page.locator('main tbody tr').first();
      const note = firstRow.getByText('Spam detected').first();
      await highlightEl(page, note, { duration: 2300, padding: 7, radius: 6 });
      await callout(page, {
        label: 'Moderation queue',
        text: 'AI-screened. Pending first. A human makes the final call.',
        mark: '⚑',
        duration: 2700,
      });
      const reviewLink = firstRow.getByRole('link').filter({ hasText: 'Best essay writing service' }).first();
      await moveToEl(page, reviewLink, { duration: 500, dx: -20, dy: 0 });
      await sleep(300);
      await clickEl(page, reviewLink, { duration: 380, settle: 90, waitAfter: 260 });
      await page.waitForFunction(() => /Review #\d+/.test(document.querySelector('main h1')?.textContent || ''), {
        timeout: 8000,
      });
      await sleep(380);
      // Highlight the AI note in the detail card.
      const detailNote = page.locator('dd').filter({ hasText: 'Spam detected' }).first();
      await highlightEl(page, detailNote, { duration: 1500, padding: 7, radius: 6 });
      const rejectBtn = page.getByRole('button', { name: 'Reject', exact: true }).first();
      await clickEl(page, rejectBtn, { duration: 480, settle: 90, waitAfter: 260 });
      const dialog = page.locator('[role="dialog"]');
      await dialog.waitFor({ timeout: 5000 });
      await sleep(280);
      await highlightEl(page, dialog, { duration: 1400, padding: 4, radius: 10 });
      await sleep(180);
      await clickEl(page, dialog.getByRole('button', { name: 'Reject', exact: true }), {
        duration: 420,
        settle: 90,
        waitAfter: 380,
      });
      await dialog.waitFor({ state: 'hidden', timeout: 8000 });
      await waitForText(page, /Rejected: review #\d+ updated/, { timeout: 4000 }).catch(() => {});
      await sleep(420);
      const statusPill = page.locator('main').getByText('REJECTED', { exact: true }).first();
      if ((await statusPill.count()) > 0) {
        await highlightEl(page, statusPill, { duration: 1900, padding: 7, radius: 6 });
      }
      await callout(page, {
        label: 'Audited & instant',
        text: 'Human decision applied. Storefront ratings update immediately.',
        mark: '✓',
        duration: 2800,
      });
      await moveTo(page, 1540, 800, { duration: 420 });
      await sleep(650);
    },
  },

  s4_orders: {
    section: 4,
    async setup(page) {
      await prepareAdminClip(page, { login: true });
      await initCursor(page, 1560, 790);
    },
    async run(page, rec) {
      await sleep(220);
      await clickEl(page, page.locator('nav a[href="/admin/orders"]'), {
        duration: 450,
        settle: 90,
        waitAfter: 260,
      });
      await page.getByRole('heading', { name: 'Orders', exact: true }).waitFor({ timeout: 8000 });
      await page.waitForFunction(() => !document.body.innerText.includes('Loading'), { timeout: 8000 });
      await sleep(320);
      const firstRow = page.locator('main tbody tr').first();
      const orderLink = firstRow.getByRole('link').first();
      await highlightEl(page, firstRow, { duration: 1700, padding: 4, radius: 6 });
      await moveToEl(page, orderLink, { duration: 450, dx: -10, dy: 0 });
      await sleep(260);
      await clickEl(page, orderLink, { duration: 380, settle: 90, waitAfter: 260 });
      await page.waitForFunction(() => /Order #\d+/.test(document.querySelector('main h1')?.textContent || ''), {
        timeout: 8000,
      });
      await sleep(380);
      // Mark the order fulfilled.
      const fulfillBtn = page.getByRole('button', { name: 'Mark fulfilled', exact: true }).first();
      await clickEl(page, fulfillBtn, { duration: 480, settle: 90, waitAfter: 260 });
      const dialog = page.locator('[role="dialog"]');
      await dialog.waitFor({ timeout: 5000 });
      await sleep(260);
      await highlightEl(page, dialog, { duration: 1400, padding: 4, radius: 10 });
      await sleep(160);
      await clickEl(page, dialog.getByRole('button', { name: 'Mark fulfilled', exact: true }), {
        duration: 420,
        settle: 90,
        waitAfter: 380,
      });
      await dialog.waitFor({ state: 'hidden', timeout: 8000 });
      await waitForText(page, /Order #\d+ moved to fulfilled/, { timeout: 4000 }).catch(() => {});
      await sleep(420);
      const fulfilledPill = page.locator('main').getByText('FULFILLED', { exact: true }).first();
      if ((await fulfilledPill.count()) > 0) {
        await highlightEl(page, fulfilledPill, { duration: 1600, padding: 7, radius: 6 });
      }
      await sleep(320);
      // Jump to the catalog table.
      await clickEl(page, page.locator('nav a[href="/admin/books"]'), {
        duration: 450,
        settle: 90,
        waitAfter: 260,
      });
      await page.getByRole('heading', { name: 'Books', exact: true }).waitFor({ timeout: 8000 });
      await page.waitForFunction(() => !document.body.innerText.includes('Loading'), { timeout: 8000 });
      await sleep(350);
      await callout(page, {
        label: 'Operations & catalog',
        text: 'Orders, pricing, stock, and publishing — one console.',
        mark: '✦',
        duration: 3000,
      });
      await smoothScrollTo(page, 170, { duration: 520 });
      await moveTo(page, 1600, 800, { duration: 420 });
      await sleep(650);
    },
  },
};

// --- Runner -----------------------------------------------------------------

function parseArgs(argv) {
  const out = { clips: [], section: 0, seed: false, encode: true };
  for (const arg of argv.slice(2)) {
    if (arg === '--seed') out.seed = true;
    else if (arg === '--no-encode') out.encode = false;
    else if (arg.startsWith('--section=')) out.section = Number(arg.split('=')[1]);
    else if (arg.startsWith('--clips=')) out.clips = arg.split('=')[1].split(',').map((s) => s.trim()).filter(Boolean);
  }
  return out;
}

async function main() {
  const args = parseArgs(process.argv);
  const allIds = Object.keys(CLIPS);
  let selected = args.clips.length ? args.clips : allIds;
  if (args.section) selected = selected.filter((id) => CLIPS[id].section === args.section);
  if (args.seed) {
    console.log('Seeding demo data…');
    seedDemo();
  }
  ensureDir(CLIPS_DIR);
  ensureDir(RAW_DIR);
  const browser = await launchBrowser();
  const metaLog = [];
  try {
    for (const id of selected) {
      const clip = CLIPS[id];
      if (!clip) {
        console.error(`Unknown clip ${id}`);
        continue;
      }
      console.log(`\n▶ Recording ${id} (VO ${VO_DURATION[id]?.toFixed(2) ?? '?'}s)`);
      const { context, page } = await newPage(browser);
      const rec = new ClipRecorder(id);
      try {
        await clip.setup(page);
        await waitStorefrontPageReady(page);
        // Give fonts / images a beat before the first frame.
        await page.evaluate(() => document.fonts?.ready).catch(() => {});
        await sleep(250);
        await rec.start(page);
        await clip.run(page, rec);
        const elapsed = (performance.now() - rec.startedAt) / 1000;
        const target = (VO_DURATION[id] ?? 0) + 0.45;
        if (elapsed < target) await sleep((target - elapsed) * 1000);
        await sleep(300);
        const meta = await rec.stop(280);
        const encoded = args.encode
          ? encodeFrames(rec.dir, path.join(CLIPS_DIR, `${id}.mp4`))
          : { duration: meta.duration };
        metaLog.push({
          id,
          vo: VO_DURATION[id],
          rawFrames: meta.frames.length,
          rawDuration: Number(meta.duration.toFixed(2)),
          duration: Number(encoded.duration.toFixed(2)),
        });
        console.log(
          `  ✓ ${id}: ${meta.frames.length} frames, ${encoded.duration.toFixed(2)}s (VO ${VO_DURATION[id]?.toFixed(2)}s)`
        );
        fs.writeFileSync(path.join(RAW_DIR, 'capture-log.json'), JSON.stringify(metaLog, null, 2));
      } finally {
        await context.close();
      }
    }
  } finally {
    await browser.close();
  }
  console.log('\nDone.');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
