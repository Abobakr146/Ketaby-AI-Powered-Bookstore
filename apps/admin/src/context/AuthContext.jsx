import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { api, ApiError, invalidateCsrfToken, onUnauthorized } from '../lib/api.js';

const EMPTY_COUNTS = { pendingReviews: 0, lowStock: 0 };
const AuthContext = createContext(null);

const ANON = {
  status: 'anon',
  user: null,
  capabilities: null,
  navCounts: EMPTY_COUNTS,
};

export function AuthProvider({ children }) {
  const [state, setState] = useState({
    status: 'loading',
    user: null,
    capabilities: null,
    navCounts: EMPTY_COUNTS,
  });
  const [error, setError] = useState('');

  const applyPayload = useCallback((payload) => {
    setState({
      status: 'staff',
      user: payload.user,
      capabilities: payload.capabilities,
      navCounts: payload.navCounts || EMPTY_COUNTS,
    });
  }, []);

  const refreshMe = useCallback(async () => {
    setState((prev) => (prev.status === 'loading' ? prev : { ...prev, status: 'loading' }));
    try {
      const payload = await api.get('/me/');
      applyPayload(payload);
      setError('');
      return payload;
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setState({ ...ANON, status: 'not_staff' });
      } else {
        setState(ANON);
        if (err instanceof ApiError && err.status !== 401) {
          setError(err.message);
        }
      }
      return null;
    }
  }, [applyPayload]);

  useEffect(() => {
    refreshMe();
    return onUnauthorized(() => {
      setState((prev) => (prev.status === 'staff' ? ANON : prev));
    });
  }, [refreshMe]);

  const login = useCallback(
    async (identifier, password) => {
      const payload = await api.post('/auth/login/', { identifier, password });
      // login() rotates the CSRF token.
      invalidateCsrfToken();
      applyPayload(payload);
      setError('');
      return payload;
    },
    [applyPayload]
  );

  const logout = useCallback(async () => {
    try {
      await api.post('/auth/logout/', {});
    } catch {
      // Clearing local state is still the right outcome.
    }
    invalidateCsrfToken();
    setState(ANON);
    setError('');
  }, []);

  const refreshNavCounts = useCallback(async () => {
    try {
      const payload = await api.get('/me/');
      setState((prev) =>
        prev.status === 'staff'
          ? {
              ...prev,
              user: payload.user,
              capabilities: payload.capabilities,
              navCounts: payload.navCounts || EMPTY_COUNTS,
            }
          : prev
      );
    } catch {
      // Nav badge refresh is best-effort.
    }
  }, []);

  const can = useCallback(
    (section, action = 'view') => {
      const area = state.capabilities && state.capabilities[section];
      if (!area) return false;
      if (typeof area === 'boolean') return area;
      return Boolean(area[action]);
    },
    [state.capabilities]
  );

  const value = useMemo(
    () => ({
      ...state,
      error,
      login,
      logout,
      refreshMe,
      refreshNavCounts,
      can,
    }),
    [state, error, login, logout, refreshMe, refreshNavCounts, can]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
