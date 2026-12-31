// Reading-progress helpers shared by the reader UI and unit tests.

export const PROGRESS_STORAGE_KEY = 'ketaby-reader-progress-v1';

// Local progress must be scoped to the signed-in account as well as the asset:
// two accounts sharing a browser must never inherit each other's unsynced page.
export function progressStorageId(userId, assetId) {
  if (!assetId) return null;
  return `${userId || 'anon'}:${assetId}`;
}

export function clampPage(page, totalPages) {
  const total = Math.max(1, Number(totalPages) || 1);
  const value = Math.round(Number(page) || 1);
  return Math.min(total, Math.max(1, value));
}

export function computeProgressBps(page, totalPages) {
  const total = Math.max(1, Number(totalPages) || 1);
  const current = clampPage(page, total);
  if (total === 1) return 10000;
  return Math.round(((current - 1) / (total - 1)) * 10000);
}

function safeStorageGet() {
  try {
    if (typeof window === 'undefined') return {};
    const raw = window.localStorage.getItem(PROGRESS_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

function safeStorageSet(map) {
  try {
    if (typeof window === 'undefined') return;
    window.localStorage.setItem(PROGRESS_STORAGE_KEY, JSON.stringify(map));
  } catch {
    // Private mode / quota errors: in-memory progress still works for the session.
  }
}

function validPage(value) {
  return Number.isInteger(value) && value > 0 ? value : null;
}

export function readLocalProgress(assetId) {
  if (!assetId) return null;
  const entry = safeStorageGet()[assetId];
  if (!entry || typeof entry !== 'object') return null;
  const page = validPage(entry.page);
  if (!page) return null;
  return {
    page,
    progressBps: Number.isFinite(entry.progressBps) ? entry.progressBps : 0,
    updatedAt: Number.isFinite(entry.updatedAt) ? entry.updatedAt : 0,
    pendingSync: Boolean(entry.pendingSync),
  };
}

export function writeLocalProgress(assetId, entry) {
  if (!assetId) return null;
  const page = validPage(entry?.page);
  if (!page) return null;
  const clean = {
    page,
    progressBps: Number.isFinite(entry.progressBps) ? entry.progressBps : 0,
    updatedAt: Number.isFinite(entry.updatedAt) ? entry.updatedAt : Date.now(),
    pendingSync: Boolean(entry.pendingSync),
  };
  const map = safeStorageGet();
  map[assetId] = clean;
  safeStorageSet(map);
  return clean;
}

// Clear `pendingSync` only if the local mirror still holds the snapshot that
// was just accepted by the server (a newer page turn may have happened while
// the mutation was in flight).
export function markLocalProgressSynced(assetId, snapshotUpdatedAt) {
  const map = safeStorageGet();
  const entry = map[assetId];
  if (!entry || entry.updatedAt !== snapshotUpdatedAt) return false;
  map[assetId] = { ...entry, pendingSync: false };
  safeStorageSet(map);
  return true;
}

export function chooseInitialProgress(serverProgress, localProgress) {
  const serverPage = validPage(serverProgress?.page);
  const localPage = validPage(localProgress?.page);
  const server = serverPage
    ? {
        page: serverPage,
        progressBps: Number(serverProgress.progressBps) || 0,
      }
    : null;
  const local = localPage
    ? {
        page: localPage,
        progressBps: Number(localProgress.progressBps) || 0,
        updatedAt: Number(localProgress.updatedAt) || 0,
        pendingSync: Boolean(localProgress.pendingSync),
      }
    : null;

  if (!server && !local) return { page: 1, progressBps: 0 };
  if (!server) return local;
  if (!local) return server;
  if (local.pendingSync) return local;

  const serverTime = Date.parse(serverProgress.lastReadAt || '') || 0;
  return local.updatedAt > serverTime ? local : server;
}
