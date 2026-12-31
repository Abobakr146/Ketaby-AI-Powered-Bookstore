import { lazy, Suspense } from 'react';
import { useStore } from './context/StoreContext.jsx';
import Header from './components/Header.jsx';
import Footer from './components/Footer.jsx';
import Toast from './components/Toast.jsx';
import JournalModal from './components/JournalModal.jsx';
import HomePage from './pages/HomePage.jsx';
import DiscoverPage from './pages/DiscoverPage.jsx';
import BookPage from './pages/BookPage.jsx';
import BagPage from './pages/BagPage.jsx';
import CheckoutPage from './pages/CheckoutPage.jsx';
import SignInPage from './pages/SignInPage.jsx';
import ShelfPage from './pages/ShelfPage.jsx';
import LibraryPage from './pages/LibraryPage.jsx';
import OrdersPage from './pages/OrdersPage.jsx';
import ConciergePage from './pages/ConciergePage.jsx';

// The reader (and PDF.js) is code-split so the storefront bundle stays small
// until someone opens a book.
const ReaderPage = lazy(() => import('./reader/ReaderPage.jsx'));

function ReaderLoading() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-[#1E2922] text-[13px] font-medium tracking-[0.08em] text-[#EDE5D6] uppercase">
      Opening reader…
    </div>
  );
}

// Thin shell: shared chrome + page switch. All state lives in StoreContext;
// each page is a component under src/pages/. The protected reader is rendered
// on its own full-screen route (`/read/<bookUuid>`) without storefront chrome.
export default function App() {
  const { page, readerBookId } = useStore();

  if (readerBookId) {
    return (
      <Suspense fallback={<ReaderLoading />}>
        <ReaderPage />
      </Suspense>
    );
  }

  return (
    <div className="min-h-screen bg-[#F5F0E6] text-[#26231D] antialiased selection:bg-[#D8BD8A] selection:text-[#26231D] flex flex-col">
      <Toast />
      <Header />
      <main className="flex-1">
        {page === 'home' && <HomePage />}
        {page === 'signin' && <SignInPage />}
        {page === 'shelf' && <ShelfPage />}
        {page === 'library' && <LibraryPage />}
        {page === 'orders' && <OrdersPage />}
        {page === 'book' && <BookPage />}
        {page === 'bag' && <BagPage />}
        {page === 'discover' && <DiscoverPage />}
        {page === 'checkout' && <CheckoutPage />}
        {page === 'concierge' && <ConciergePage />}
      </main>
      <Footer />
      <JournalModal />
    </div>
  );
}
