import {
  createBrowserRouter,
  Navigate,
  RouterProvider,
} from 'react-router-dom';
import { AuthProvider } from './context/AuthContext.jsx';
import { ToastProvider } from './context/ToastContext.jsx';
import AdminShell from './components/AdminShell.jsx';
import { RequireAuth, RequireCapability } from './components/RequireAuth.jsx';
import LoginPage from './pages/LoginPage.jsx';
import DashboardPage from './pages/DashboardPage.jsx';
import BooksListPage from './pages/catalog/BooksListPage.jsx';
import BookEditPage from './pages/catalog/BookEditPage.jsx';
import { AuthorsPage, CategoriesPage, PublishersPage } from './pages/catalog/TaxonomyPages.jsx';
import OrdersListPage from './pages/orders/OrdersListPage.jsx';
import OrderDetailPage from './pages/orders/OrderDetailPage.jsx';
import ReviewsListPage from './pages/reviews/ReviewsListPage.jsx';
import ReviewDetailPage from './pages/reviews/ReviewDetailPage.jsx';
import HelpfulVotesPage from './pages/HelpfulVotesPage.jsx';
import UsersPage from './pages/accounts/UsersPage.jsx';
import UserDetailPage from './pages/accounts/UserDetailPage.jsx';
import AddressesPage from './pages/accounts/AddressesPage.jsx';
import NotFoundPage from './pages/NotFoundPage.jsx';

const router = createBrowserRouter(
  [
    { path: '/login', element: <LoginPage /> },
    {
      element: <RequireAuth />,
      children: [
        {
          element: <AdminShell />,
          children: [
            { index: true, element: <DashboardPage /> },
            {
              path: 'books',
              element: (
                <RequireCapability section="books">
                  <BooksListPage />
                </RequireCapability>
              ),
            },
            {
              path: 'books/new',
              element: (
                <RequireCapability section="books" action="add">
                  <BookEditPage />
                </RequireCapability>
              ),
            },
            {
              path: 'books/:id',
              element: (
                <RequireCapability section="books">
                  <BookEditPage />
                </RequireCapability>
              ),
            },
            {
              path: 'authors',
              element: (
                <RequireCapability section="authors">
                  <AuthorsPage />
                </RequireCapability>
              ),
            },
            {
              path: 'categories',
              element: (
                <RequireCapability section="categories">
                  <CategoriesPage />
                </RequireCapability>
              ),
            },
            {
              path: 'publishers',
              element: (
                <RequireCapability section="publishers">
                  <PublishersPage />
                </RequireCapability>
              ),
            },
            {
              path: 'orders',
              element: (
                <RequireCapability section="orders">
                  <OrdersListPage />
                </RequireCapability>
              ),
            },
            {
              path: 'orders/:id',
              element: (
                <RequireCapability section="orders">
                  <OrderDetailPage />
                </RequireCapability>
              ),
            },
            {
              path: 'reviews',
              element: (
                <RequireCapability section="reviews">
                  <ReviewsListPage />
                </RequireCapability>
              ),
            },
            {
              path: 'reviews/:id',
              element: (
                <RequireCapability section="reviews">
                  <ReviewDetailPage />
                </RequireCapability>
              ),
            },
            {
              path: 'helpful-votes',
              element: (
                <RequireCapability section="helpfulVotes">
                  <HelpfulVotesPage />
                </RequireCapability>
              ),
            },
            {
              path: 'users',
              element: (
                <RequireCapability section="accounts">
                  <UsersPage />
                </RequireCapability>
              ),
            },
            {
              path: 'users/:id',
              element: (
                <RequireCapability section="accounts">
                  <UserDetailPage />
                </RequireCapability>
              ),
            },
            {
              path: 'addresses',
              element: (
                <RequireCapability section="accounts">
                  <AddressesPage />
                </RequireCapability>
              ),
            },
            { path: '*', element: <NotFoundPage /> },
          ],
        },
      ],
    },
    { path: '*', element: <Navigate to="/" replace /> },
  ],
  { basename: '/admin' }
);

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <RouterProvider router={router} />
      </ToastProvider>
    </AuthProvider>
  );
}
