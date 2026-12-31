import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '../context/AuthContext.jsx';
import { RequireAuth, RequireCapability } from './RequireAuth.jsx';

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => 'application/json' },
    json: async () => body,
  };
}

const STAFF_PAYLOAD = {
  user: {
    id: 'u1',
    username: 'staff',
    email: 'staff@example.com',
    firstName: 'Ops',
    lastName: 'User',
    isStaff: true,
    isSuperuser: false,
  },
  capabilities: {
    dashboard: true,
    dashboardRevenue: false,
    books: { view: true, add: false, change: true, delete: false },
    authors: { view: true, add: false, change: true, delete: false },
    categories: { view: true, add: false, change: true, delete: false },
    publishers: { view: true, add: false, change: true, delete: false },
    orders: { view: true, add: false, change: true, delete: false },
    reviews: { view: true, add: false, change: true, delete: false },
    helpfulVotes: { view: true },
    accounts: false,
  },
  navCounts: { pendingReviews: 2, lowStock: 4 },
};

function renderRoutes(initialPath) {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route path="/login" element={<div>Login screen</div>} />
          <Route element={<RequireAuth />}>
            <Route path="/books" element={<div>Books area</div>} />
            <Route
              path="/users"
              element={
                <RequireCapability section="accounts">
                  <div>Users area</div>
                </RequireCapability>
              }
            />
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
}

describe('RequireAuth and RequireCapability', () => {
  it('redirects anonymous users to the login screen', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ error: 'Authentication required.' }, 401))
    );
    renderRoutes('/books');
    expect(await screen.findByText('Login screen')).toBeInTheDocument();
  });

  it('shows a staff-only notice for non-staff sessions', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ error: 'Staff access required.' }, 403))
    );
    renderRoutes('/books');
    expect(await screen.findByText('Staff access required')).toBeInTheDocument();
  });

  it('renders allowed routes and blocks routes without the capability', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(STAFF_PAYLOAD)));
    const first = renderRoutes('/books');
    expect(await screen.findByText('Books area')).toBeInTheDocument();
    first.unmount();

    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(STAFF_PAYLOAD)));
    renderRoutes('/users');
    expect(await screen.findByText('Access denied')).toBeInTheDocument();
  });
});
