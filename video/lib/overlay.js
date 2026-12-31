// Visual demo layer injected into recorded pages: animated cursor, click
// ripples, element highlights, and editorial callouts. Coordinates passed to
// the API are visual pixels; the layer compensates for the page CSS zoom.
(() => {
  if (window.__demo) return;

  const ZOOM = 4 / 3;
  const STYLE_ID = '__demo_layer_style';
  const ROOT_ID = '__demo_layer';

  const style = document.createElement('style');
  style.id = STYLE_ID;
  style.textContent = `
    #${ROOT_ID} { position: fixed; inset: 0; z-index: 2147483646; pointer-events: none; overflow: hidden;
      font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif; }
    #__demo_cursor { position: fixed; left: 0; top: 0; width: 36px; height: 36px; z-index: 2147483647;
      pointer-events: none; will-change: transform; opacity: 0;
      filter: drop-shadow(0 4px 6px rgba(20, 18, 14, .32)); transform-origin: 4px 3px; }
    #__demo_cursor svg { display: block; width: 100%; height: 100%; }
    .__demo_ripple { position: fixed; width: 40px; height: 40px; border-radius: 999px;
      border: 2.5px solid #D8BD8A; box-shadow: 0 0 0 2px rgba(255,255,255,.7), inset 0 0 0 1px rgba(30,41,34,.18);
      pointer-events: none; z-index: 2147483645; opacity: 0; }
    @keyframes __demo_rip {
      0% { transform: scale(.35); opacity: .95; }
      100% { transform: scale(2.1); opacity: 0; }
    }
    .__demo_highlight { position: fixed; border: 2px solid #C9A45C; border-radius: 8px;
      box-shadow: 0 0 0 5px rgba(216, 189, 138, .22), 0 0 0 9999px rgba(20, 28, 24, .04);
      pointer-events: none; z-index: 2147483640; opacity: 0; transition: opacity .3s ease; }
    .__demo_highlight.is-on { opacity: 1; }
    .__demo_callout { position: fixed; left: 34px; bottom: 28px; z-index: 2147483644;
      display: flex; align-items: center; gap: 13px; max-width: 620px;
      background: #1E2922; color: #F5F0E6; padding: 12px 20px 12px 15px;
      border: 1px solid rgba(216, 189, 138, .38); border-radius: 4px;
      box-shadow: 0 18px 40px -16px rgba(15, 22, 18, .65), 0 3px 8px rgba(15,22,18,.2);
      opacity: 0; transform: translateY(12px); transition: opacity .35s ease, transform .35s cubic-bezier(.2,.7,.2,1); }
    .__demo_callout.is-on { opacity: 1; transform: translateY(0); }
    .__demo_callout .dot { width: 26px; height: 26px; border-radius: 999px; flex: none;
      display: flex; align-items: center; justify-content: center;
      background: rgba(216,189,138,.16); color: #D8BD8A; font: 600 14px Georgia, serif; }
    .__demo_callout .copy { display: flex; flex-direction: column; gap: 2px; line-height: 1.25; }
    .__demo_callout .label { font-size: 9.5px; font-weight: 700; letter-spacing: .16em;
      text-transform: uppercase; color: #D8BD8A; }
    .__demo_callout .text { font-size: 14.5px; font-weight: 500; letter-spacing: .005em; color: #F5F0E6; }
  `;

  function install() {
    if (!document.getElementById(STYLE_ID)) {
      (document.head || document.documentElement).appendChild(style);
    }
    if (document.getElementById(ROOT_ID)) return;
    const root = document.createElement('div');
    root.id = ROOT_ID;
    root.innerHTML = `
      <div id="__demo_cursor" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none">
          <path d="M4.2 2.4 L4.2 20.2 L9.3 15.4 L12.8 22.1 L15.5 20.65 L12.05 14.05 L19.0 14.05 Z"
            fill="#1E2922" stroke="#FFFFFF" stroke-width="1.7" stroke-linejoin="round"/>
        </svg>
      </div>
    `;
    document.body.appendChild(root);
  }

  if (document.body) install();
  else window.addEventListener('DOMContentLoaded', install, { once: true });

  const state = {
    x: 0,
    y: 0,
    anim: 0,
    callouts: new Set(),
    highlights: new Set(),
  };

  function cursorEl() {
    return document.getElementById('__demo_cursor');
  }

  function applyCursor(x, y) {
    state.x = x;
    state.y = y;
    const el = cursorEl();
    if (el) el.style.transform = `translate(${x / ZOOM - 4}px, ${y / ZOOM - 3}px)`;
  }

  function easeInOutCubic(t) {
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  }

  function showCursor(x, y) {
    install();
    applyCursor(x, y);
    const el = cursorEl();
    if (el) {
      el.style.transition = 'opacity .25s ease';
      el.style.opacity = '1';
    }
  }

  function moveCursor(x, y, { duration = 620, arc = 0.08 } = {}) {
    install();
    return new Promise((resolve) => {
      const el = cursorEl();
      if (el && el.style.opacity === '0') {
        applyCursor(x, y);
        el.style.opacity = '1';
        resolve();
        return;
      }
      const startX = state.x;
      const startY = state.y;
      const dx = x - startX;
      const dy = y - startY;
      const dist = Math.hypot(dx, dy);
      // Gentle perpendicular bow so the pointer follows a natural arc.
      const nx = dist > 1 ? -dy / dist : 0;
      const ny = dist > 1 ? dx / dist : 0;
      const bow = Math.min(dist * arc, 46) * (dx >= 0 ? 1 : -1);
      const cx = (startX + x) / 2 + nx * bow;
      const cy = (startY + y) / 2 + ny * bow;
      const t0 = performance.now();
      const token = ++state.anim;
      function frame(now) {
        if (state.anim !== token) return resolve();
        const p = Math.min(1, (now - t0) / Math.max(1, duration));
        const e = easeInOutCubic(p);
        const inv = 1 - e;
        const px = inv * inv * startX + 2 * inv * e * cx + e * e * x;
        const py = inv * inv * startY + 2 * inv * e * cy + e * e * y;
        applyCursor(px, py);
        if (p < 1) requestAnimationFrame(frame);
        else resolve();
      }
      requestAnimationFrame(frame);
    });
  }

  function ripple(x, y) {
    install();
    const el = document.createElement('div');
    el.className = '__demo_ripple';
    el.style.left = `${(x - 20) / ZOOM}px`;
    el.style.top = `${(y - 20) / ZOOM}px`;
    document.getElementById(ROOT_ID).appendChild(el);
    el.style.animation = '__demo_rip .52s cubic-bezier(.16,.7,.3,1) forwards';
    const c = cursorEl();
    if (c) {
      c.animate(
        [{ transform: c.style.transform + ' scale(1)' }, { transform: c.style.transform + ' scale(.82)', offset: 0.35 }, { transform: c.style.transform + ' scale(1)' }],
        { duration: 360, easing: 'ease-out' }
      );
    }
    setTimeout(() => el.remove(), 650);
  }

  function highlight(rect, { padding = 8, radius = 8, duration = 2400 } = {}) {
    install();
    const el = document.createElement('div');
    el.className = '__demo_highlight';
    el.style.left = `${(rect.left - padding) / ZOOM}px`;
    el.style.top = `${(rect.top - padding) / ZOOM}px`;
    el.style.width = `${(rect.width + padding * 2) / ZOOM}px`;
    el.style.height = `${(rect.height + padding * 2) / ZOOM}px`;
    el.style.borderRadius = `${radius / ZOOM}px`;
    document.getElementById(ROOT_ID).appendChild(el);
    requestAnimationFrame(() => el.classList.add('is-on'));
    state.highlights.add(el);
    const off = () => {
      el.classList.remove('is-on');
      setTimeout(() => { el.remove(); state.highlights.delete(el); }, 320);
    };
    if (duration > 0) setTimeout(off, duration);
    return off;
  }

  function clearHighlights() {
    for (const el of [...state.highlights]) {
      el.classList.remove('is-on');
      setTimeout(() => el.remove(), 320);
    }
    state.highlights.clear();
  }

  function callout({ label = '', text = '', mark = '', duration = 0, bottom = 28 } = {}) {
    install();
    const el = document.createElement('div');
    el.className = '__demo_callout';
    el.style.bottom = `${bottom}px`;
    el.innerHTML = `
      <span class="dot">${mark || '✦'}</span>
      <span class="copy">
        ${label ? `<span class="label">${label}</span>` : ''}
        <span class="text">${text}</span>
      </span>
    `;
    document.getElementById(ROOT_ID).appendChild(el);
    requestAnimationFrame(() => el.classList.add('is-on'));
    state.callouts.add(el);
    const off = () => {
      el.classList.remove('is-on');
      setTimeout(() => { el.remove(); state.callouts.delete(el); }, 380);
    };
    if (duration > 0) setTimeout(off, duration);
    return off;
  }

  function clearCallouts() {
    for (const el of [...state.callouts]) {
      el.classList.remove('is-on');
      setTimeout(() => el.remove(), 380);
    }
    state.callouts.clear();
  }

  window.__demo = {
    zoom: ZOOM,
    showCursor,
    moveCursor,
    ripple,
    highlight,
    clearHighlights,
    callout,
    clearCallouts,
    cursorPosition: () => ({ x: state.x, y: state.y }),
  };
})();
