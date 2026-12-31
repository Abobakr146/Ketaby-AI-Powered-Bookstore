import { sleep } from './recorder.mjs';

export { sleep };

export async function initCursor(page, x = 1500, y = 860) {
  await page.evaluate(([px, py]) => window.__demo.showCursor(px, py), [x, y]);
  await sleep(260);
}

export async function rectOf(locator, timeout = 5000) {
  const start = Date.now();
  let box = null;
  while (Date.now() - start < timeout) {
    if ((await locator.count()) > 0) {
      const visible = await locator.isVisible().catch(() => false);
      if (visible) {
        box = await locator.boundingBox();
        if (box && box.width > 0 && box.height > 0) break;
      }
    }
    await sleep(80);
  }
  if (!box) throw new Error('Element not visible / no bounding box');
  return box;
}

export async function moveTo(page, x, y, opts = {}) {
  await page.evaluate(([px, py, o]) => window.__demo.moveCursor(px, py, o), [x, y, opts]);
}

export async function moveToEl(page, locator, { dx = 0, dy = 0, duration = 620, arc = 0.08 } = {}) {
  const box = await rectOf(locator);
  const x = box.x + box.width / 2 + dx;
  const y = box.y + box.height / 2 + dy;
  await moveTo(page, x, y, { duration, arc });
  return { x, y, box };
}

export async function clickEl(page, locator, { duration = 640, settle = 140, dx = 0, dy = 0, arc = 0.08, waitAfter = 0 } = {}) {
  // Ensure element is in view before moving the pointer; Playwright's click also
  // scrolls if necessary, but our pointer should land on the settled position.
  await locator.scrollIntoViewIfNeeded().catch(() => {});
  const box = await rectOf(locator);
  const x = box.x + box.width / 2 + dx;
  const y = box.y + box.height / 2 + dy;
  await moveTo(page, x, y, { duration, arc });
  await sleep(settle);
  await page.evaluate(([px, py]) => window.__demo.ripple(px, py), [x, y]);
  await sleep(90);
  await locator.click();
  if (waitAfter) await sleep(waitAfter);
}

export async function hoverEl(page, locator, { duration = 620, dx = 0, dy = 0 } = {}) {
  const box = await rectOf(locator);
  const x = box.x + box.width / 2 + dx;
  const y = box.y + box.height / 2 + dy;
  await moveTo(page, x, y, { duration });
  await sleep(150);
  return { x, y };
}

export async function typeText(page, text, { delay = 26 } = {}) {
  await page.keyboard.type(text, { delay });
}

export async function clickAndType(page, locator, text, { replace = false, delay = 24, duration = 560, waitBefore = 100 } = {}) {
  await locator.scrollIntoViewIfNeeded().catch(() => {});
  const box = await rectOf(locator);
  await moveTo(page, box.x + box.width * 0.55, box.y + box.height / 2, { duration });
  await sleep(120);
  await page.evaluate(([px, py]) => window.__demo.ripple(px, py), [box.x + box.width * 0.55, box.y + box.height / 2]);
  await sleep(70);
  await locator.click();
  await sleep(waitBefore);
  if (replace) {
    await page.keyboard.press('Meta+A');
    await sleep(60);
  } else {
    // Move the caret to the end of the current value (works on macOS for
    // both single-line inputs and textareas, unlike the End key).
    await locator.evaluate((el) => {
      const length = typeof el.value === 'string' ? el.value.length : 0;
      if (typeof el.setSelectionRange === 'function') {
        el.setSelectionRange(length, length);
      }
    });
    await sleep(60);
  }
  await page.keyboard.type(text, { delay });
}

export async function smoothScrollTo(page, y, { duration = 760 } = {}) {
  await page.evaluate(
    ([targetY, dur]) =>
      new Promise((resolve) => {
        const max = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
        const start = window.scrollY;
        const end = Math.min(max, Math.max(0, targetY));
        if (Math.abs(end - start) < 1) return resolve();
        const t0 = performance.now();
        const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
        function step(now) {
          const p = Math.min(1, (now - t0) / dur);
          window.scrollTo({ top: start + (end - start) * ease(p), behavior: 'instant' });
          if (p < 1) requestAnimationFrame(step);
          else resolve();
        }
        requestAnimationFrame(step);
      }),
    [y, duration]
  );
  await sleep(120);
}

export async function scrollToEl(page, locator, { top = 230, duration = 760, settle = 220 } = {}) {
  const box = await rectOf(locator);
  const current = await page.evaluate(() => window.scrollY);
  const target = current + box.y - top;
  await smoothScrollTo(page, target, { duration });
  await sleep(settle);
}

export async function scrollBy(page, delta, { duration = 760 } = {}) {
  const current = await page.evaluate(() => window.scrollY);
  await smoothScrollTo(page, current + delta, { duration });
}

export async function scrollTop(page, { duration = 650 } = {}) {
  await smoothScrollTo(page, 0, { duration });
}

export async function highlightEl(page, locator, { duration = 2400, padding = 8, radius = 8 } = {}) {
  const box = await rectOf(locator);
  await page.evaluate(
    ([rect, opts]) => window.__demo.highlight(rect, opts),
    [{ left: box.x, top: box.y, width: box.width, height: box.height }, { duration, padding, radius }]
  );
  return box;
}

export async function callout(page, { label = '', text = '', mark = '', duration = 2600, bottom = 28 } = {}) {
  await page.evaluate((opts) => window.__demo.callout(opts), {
    label,
    text,
    mark,
    duration,
    bottom,
  });
  await sleep(80);
}

export async function clearOverlays(page) {
  await page.evaluate(() => {
    window.__demo.clearHighlights();
    window.__demo.clearCallouts();
  });
}

export async function waitForText(page, text, { timeout = 15000, exact = false } = {}) {
  await page.getByText(text, { exact }).first().waitFor({ state: 'visible', timeout });
}

export async function waitForGone(page, text, { timeout = 20000 } = {}) {
  await page
    .getByText(text)
    .first()
    .waitFor({ state: 'hidden', timeout })
    .catch(() => {});
}
