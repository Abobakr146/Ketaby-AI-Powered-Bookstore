import { useCallback, useEffect, useRef, useState } from 'react';
import { useBlocker } from 'react-router-dom';

/**
 * Small data-fetching hook: runs `loader`, exposes data/loading/error and a
 * reload function. Stale responses from previous loads are ignored; data is
 * cleared while a new load runs so route changes never render old records.
 */
export function useResource(loader, deps = [], { enabled = true } = {}) {
  const [state, setState] = useState({ data: null, loading: enabled, error: null });
  const [tick, setTick] = useState(0);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  useEffect(() => {
    if (!enabled) {
      setState({ data: null, loading: false, error: null });
      return undefined;
    }
    let cancelled = false;
    setState({ data: null, loading: true, error: null });
    Promise.resolve()
      .then(() => loaderRef.current())
      .then((data) => {
        if (!cancelled) setState({ data, loading: false, error: null });
      })
      .catch((error) => {
        if (!cancelled) setState({ data: null, loading: false, error });
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick, enabled]);

  const reload = useCallback(() => setTick((value) => value + 1), []);
  const setData = useCallback((updater) => {
    setState((prev) => ({
      ...prev,
      data:
        typeof updater === 'function' ? updater(prev.data) : updater,
    }));
  }, []);

  return { ...state, reload, setData };
}

/** Prompt before leaving a dirty form (in-app navigation + tab close). */
export function useUnsavedChanges(dirty) {
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      dirty && currentLocation.pathname !== nextLocation.pathname
  );

  useEffect(() => {
    if (!dirty) return undefined;
    const handler = (event) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [dirty]);

  return blocker;
}

/** Collect server field errors (already keyed in camelCase by the API). */
export function fieldErrorList(fields, name) {
  const value = fields && fields[name];
  if (!value) return undefined;
  return Array.isArray(value) ? value.join(' ') : String(value);
}
