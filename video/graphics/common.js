// Shared timing helpers for the seekable motion-graphics pages.
(function () {
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * clamp(t);
  const easeOutCubic = (t) => 1 - Math.pow(1 - clamp(t), 3);
  const easeInCubic = (t) => Math.pow(clamp(t), 3);
  const easeInOutCubic = (t) =>
    clamp(t) < 0.5 ? 4 * Math.pow(clamp(t), 3) : 1 - Math.pow(-2 * clamp(t) + 2, 3) / 2;
  const easeOutQuint = (t) => 1 - Math.pow(1 - clamp(t), 5);
  const easeOutQuart = (t) => 1 - Math.pow(1 - clamp(t), 4);
  const easeOutBack = (t) => {
    const c1 = 1.70158;
    const c3 = c1 + 1;
    const x = clamp(t);
    return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
  };
  // Normalised progress for a phase starting at `start` and lasting `dur`.
  const phase = (t, start, dur) => clamp((t - start) / dur);
  const mix = (a, b, t) => a + (b - a) * clamp(t);

  function setTransform(el, x = 0, y = 0, { scale = 1, rotate = 0, origin = '' } = {}) {
    if (!el) return;
    el.style.transform = `translate3d(${x}px, ${y}px, 0) rotate(${rotate}deg) scale(${scale})`;
    if (origin) el.style.transformOrigin = origin;
  }

  // Standard entrance: fade + slide up.
  function rise(el, t, start, dur = 0.7, distance = 36) {
    if (!el) return 0;
    const p = easeOutCubic(phase(t, start, dur));
    el.style.opacity = String(p);
    const base = el.dataset.baseTransform || '';
    el.style.transform = `${base} translate3d(0, ${(1 - p) * distance}px, 0)`;
    return p;
  }

  // Per-character / per-word reveal helper: returns eased progress.
  const io = (t, start, dur = 0.7) => easeOutCubic(phase(t, start, dur));
  const s = (t, start, dur = 0.7) => easeInOutCubic(phase(t, start, dur));

  window.G = {
    clamp,
    lerp,
    mix,
    easeOutCubic,
    easeInCubic,
    easeInOutCubic,
    easeOutQuint,
    easeOutQuart,
    easeOutBack,
    phase,
    setTransform,
    rise,
    io,
    s,
  };
})();
