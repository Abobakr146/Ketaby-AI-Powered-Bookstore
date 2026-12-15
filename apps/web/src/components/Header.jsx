import { useState } from 'react';
import { Menu, ShoppingBag, X } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import Logo from './Logo.jsx';

export default function Header() {
  const { page, navigateTo, scrollToHomeSection, user, totals } = useStore();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const isSignedIn = Boolean(user);

  const closeMobile = () => setMobileMenuOpen(false);

  return (
    <header className="sticky top-0 z-40 bg-[#F3F5F8]/95 backdrop-blur-sm border-b border-[#DCE3EC]">
      <div className="max-w-[1220px] mx-auto px-5 sm:px-8 h-[72px] flex items-center justify-between">
        <button
          type="button"
          onClick={() => {
            closeMobile();
            navigateTo('home');
          }}
          className="flex items-center gap-2.5 cursor-pointer"
          aria-label="Ketaby home"
        >
          <Logo className="w-9 h-9 shrink-0 drop-shadow-[2px_2px_0px_#0F1C2E]" />
          <span
            className="text-[28px] tracking-tight text-[#0F2C4C] font-normal leading-none"
            style={{ fontFamily: "'Georgia', 'Times New Roman', serif" }}
          >
            Ketaby
          </span>
        </button>

        <nav className="hidden md:flex items-center gap-9 text-[14px] font-medium text-[#243447]">
          <button
            type="button"
            onClick={() => navigateTo('discover')}
            className={`hover:text-[#1D4ED8] transition-colors cursor-pointer ${
              page === 'discover' ? 'text-[#1D4ED8] font-semibold' : ''
            }`}
          >
            Discover
          </button>
          <button
            type="button"
            onClick={() => navigateTo('concierge')}
            className={`hover:text-[#1D4ED8] transition-colors cursor-pointer ${
              page === 'concierge' ? 'text-[#1D4ED8] font-semibold' : ''
            }`}
          >
            Concierge
          </button>
          <button
            type="button"
            onClick={() => scrollToHomeSection('shelves')}
            className="hover:text-[#1D4ED8] transition-colors cursor-pointer"
          >
            Bookshelves
          </button>
          <button
            type="button"
            onClick={() => scrollToHomeSection('journal')}
            className="hover:text-[#1D4ED8] transition-colors cursor-pointer"
          >
            The journal
          </button>
        </nav>

        <div className="flex items-center gap-5 sm:gap-7 text-[14px] font-medium text-[#243447]">
          {isSignedIn ? (
            <button
              type="button"
              onClick={() => navigateTo('shelf')}
              className={`hidden sm:inline-block hover:text-[#1D4ED8] transition-colors cursor-pointer ${
                page === 'shelf' ? 'text-[#1D4ED8] font-semibold' : ''
              }`}
            >
              My shelf
            </button>
          ) : (
            <button
              type="button"
              onClick={() => navigateTo('signin')}
              className={`hidden sm:inline-block hover:text-[#1D4ED8] transition-colors cursor-pointer ${
                page === 'signin' ? 'text-[#1D4ED8] font-semibold' : ''
              }`}
            >
              Sign in
            </button>
          )}

          <button
            type="button"
            onClick={() => navigateTo('bag')}
            className={`inline-flex items-center gap-2 hover:text-[#1D4ED8] transition-colors cursor-pointer ${
              page === 'bag' ? 'text-[#1D4ED8] font-semibold' : ''
            }`}
          >
            <ShoppingBag className="w-[17px] h-[17px] stroke-[1.75]" />
            <span>Bag ({totals.count})</span>
          </button>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="md:hidden p-1.5 rounded-lg border border-[#0F1C2E]/20"
            aria-label="Toggle navigation"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {mobileMenuOpen && (
        <div className="md:hidden border-t border-[#DCE3EC] bg-[#F3F5F8] px-5 py-4 flex flex-col gap-3 text-[15px] font-medium">
          <button
            type="button"
            onClick={() => {
              closeMobile();
              navigateTo('discover');
            }}
            className="text-left py-1 hover:text-[#1D4ED8]"
          >
            Discover
          </button>
          <button
            type="button"
            onClick={() => {
              closeMobile();
              navigateTo('concierge');
            }}
            className="text-left py-1 hover:text-[#1D4ED8]"
          >
            Concierge
          </button>
          <button
            type="button"
            onClick={() => {
              closeMobile();
              scrollToHomeSection('shelves');
            }}
            className="text-left py-1 hover:text-[#1D4ED8]"
          >
            Bookshelves
          </button>
          <button
            type="button"
            onClick={() => {
              closeMobile();
              scrollToHomeSection('journal');
            }}
            className="text-left py-1 hover:text-[#1D4ED8]"
          >
            The journal
          </button>
          <button
            type="button"
            onClick={() => {
              closeMobile();
              navigateTo(isSignedIn ? 'shelf' : 'signin');
            }}
            className="text-left py-1 hover:text-[#1D4ED8]"
          >
            {isSignedIn ? 'My shelf' : 'Sign in'}
          </button>
        </div>
      )}
    </header>
  );
}
