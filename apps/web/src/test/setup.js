import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

function makeStorage() {
  const data = new Map();
  return {
    get length() {
      return data.size;
    },
    key(index) {
      return Array.from(data.keys())[index] ?? null;
    },
    getItem(key) {
      return data.has(String(key)) ? data.get(String(key)) : null;
    },
    setItem(key, value) {
      data.set(String(key), String(value));
    },
    removeItem(key) {
      data.delete(String(key));
    },
    clear() {
      data.clear();
    },
  };
}

// Node 26 exposes an unconfigured `localStorage` global that can shadow jsdom's
// storage; install deterministic in-memory Storage for unit tests.
for (const name of ['localStorage', 'sessionStorage']) {
  let available = false;
  try {
    available = Boolean(window[name]) && typeof window[name].getItem === 'function';
  } catch {
    available = false;
  }
  if (!available) {
    Object.defineProperty(window, name, {
      value: makeStorage(),
      configurable: true,
      writable: true,
    });
  }
}

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  window.sessionStorage.clear();
});
