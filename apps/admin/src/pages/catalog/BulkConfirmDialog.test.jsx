import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '../../context/AuthContext.jsx';
import { ToastProvider } from '../../context/ToastContext.jsx';
import BulkConfirmDialog, { BULK_ACTIONS } from './BulkConfirmDialog.jsx';

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => 'application/json' },
    json: async () => body,
  };
}

const ME_PAYLOAD = {
  user: { id: 'u1', username: 'staff', email: 's@example.com', isStaff: true, isSuperuser: false },
  capabilities: { dashboard: true, books: { view: true, change: true } },
  navCounts: { pendingReviews: 0, lowStock: 2 },
};

describe('BulkConfirmDialog', () => {
  it('validates numeric input, previews books, and posts the bulk action', async () => {
    const fetchMock = vi.fn(async (url, options = {}) => {
      if (url === '/api/admin/me/') return jsonResponse(ME_PAYLOAD);
      if (url === '/api/csrf/') return jsonResponse({ ok: true, csrfToken: 'tok' });
      if (url.startsWith('/api/admin/books/bulk-preview/')) {
        return jsonResponse({
          total: 2,
          books: [
            { id: 'a', title: 'Alpha', stock: 1, price: '10.00' },
            { id: 'b', title: 'Beta', stock: 0, price: null },
          ],
          remaining: 0,
        });
      }
      if (url === '/api/admin/books/bulk/' && options.method === 'POST') {
        return jsonResponse({ updated: 2, label: 'Restock by 5', warnings: [] });
      }
      throw new Error(`Unexpected request: ${options.method || 'GET'} ${url}`);
    });
    vi.stubGlobal('fetch', fetchMock);
    const onDone = vi.fn();
    const restock = BULK_ACTIONS.find((entry) => entry.action === 'restock');

    render(
      <AuthProvider>
        <ToastProvider>
          <BulkConfirmDialog
            action={restock}
            ids={['a', 'b']}
            onClose={() => {}}
            onDone={onDone}
          />
        </ToastProvider>
      </AuthProvider>
    );

    expect(await screen.findByText('Alpha')).toBeInTheDocument();
    expect(screen.getByText(/affect 2 books/)).toBeInTheDocument();

    const user = userEvent.setup();
    const input = screen.getByLabelText('Units to add');
    await user.type(input, '2.5');
    await user.click(screen.getByRole('button', { name: 'Apply' }));
    expect(
      await screen.findByText('Enter a non-negative whole number.')
    ).toBeInTheDocument();
    expect(onDone).not.toHaveBeenCalled();

    await user.clear(input);
    await user.type(input, '5');
    await user.click(screen.getByRole('button', { name: 'Apply' }));

    await waitFor(() => expect(onDone).toHaveBeenCalledWith({ updated: 2, label: 'Restock by 5', warnings: [] }));
    const postCall = fetchMock.mock.calls.find(
      ([url, options]) => url === '/api/admin/books/bulk/' && options.method === 'POST'
    );
    expect(JSON.parse(postCall[1].body)).toEqual({
      action: 'restock',
      ids: ['a', 'b'],
      value: 5,
    });
    expect(postCall[1].headers['X-CSRFToken']).toBe('tok');
  });
});
