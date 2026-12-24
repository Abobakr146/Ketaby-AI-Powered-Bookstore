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
import OrdersPage from './pages/OrdersPage.jsx';
import ConciergePage from './pages/ConciergePage.jsx';

// Thin shell: shared chrome + page switch. All state lives in StoreContext;
// each page is a component under src/pages/.
export default function App() {
  const { page } = useStore();

  return (
    <div className="min-h-screen bg-[#F5F0E6] text-[#26231D] antialiased selection:bg-[#D8BD8A] selection:text-[#26231D] flex flex-col">
      <Toast />
      <Header />
      <main className="flex-1">
        {page === 'home' && <HomePage />}
        {page === 'signin' && <SignInPage />}
        {page === 'shelf' && <ShelfPage />}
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
