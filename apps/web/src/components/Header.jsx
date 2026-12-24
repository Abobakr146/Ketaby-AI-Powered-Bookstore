import { useState } from 'react';
import { Menu, ShoppingBag, X } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import Logo from './Logo.jsx';

const NAV_ITEMS = [
  { key: 'discover', label: 'Discover' },
  { key: 'concierge', label: 'Concierge' },
];

export default function Header() {
  const { page, navigateTo, scrollToHomeSection, user, totals } = useStore();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const isSignedIn = Boolean(user);

  const closeMobile = () => setMobileMenuOpen(false);

  const navLinkClass = (active) =>
    `transition-colors cursor-pointer ${
      active ? 'text-[#2F4A3C] font-semibold' : 'hover:text-[#2F4A3C]'
    }`;

  return (
    <header className="sticky top-0 z-40 bg-[#F5F0E6]/95 backdrop-blur-sm border-b border-[#DBD1BF]">
      <div className="max-w-[1220px] mx-auto px-5 sm:px-8 h-[76px] flex items-center justify-between">
        <button
          type="button"
          onClick={() => {
            closeMobile();
            navigateTo('home');
          }}
          className="flex items-center gap-3 cursor-pointer"
          aria-label="Ketaby home"
        >
          <Logo className="w-8 h-8 shrink-0" />
          <span className="font-serif text-[27px] font-semibold tracking-[-0.015em] text-[#26231D] leading-none">
            Ketaby
          </span>
        </button>

        <nav className="hidden md:flex items-center gap-9 text-[13px] font-medium tracking-wide text-[#5A5347]">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => navigateTo(item.key)}
              className={navLinkClass(page === item.key)}
            >
              {item.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => scrollToHomeSection('shelves')}
            className="hover:text-[#2F4A3C] transition-colors cursor-pointer"
          >
            Bookshelves
          </button>
          <button
            type="button"
            onClick={() => scrollToHomeSection('journal')}
            className="hover:text-[#2F4A3C] transition-colors cursor-pointer"
          >
            The journal
          </button>
        </nav>

        <div className="flex items-center gap-5 sm:gap-7 text-[13px] font-medium text-[#5A5347]">
          {isSignedIn ? (
            <>
              <button
                type="button"
                onClick={() => navigateTo('shelf')}
                className={`hidden sm:inline-block ${navLinkClass(page === 'shelf')}`}
              >
                My shelf
              </button>
              <button
                type="button"
                onClick={() => navigateTo('orders')}
                className={`hidden sm:inline-block ${navLinkClass(page === 'orders')}`}
              >
                My orders
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => navigateTo('signin')}
              className={`hidden sm:inline-block ${navLinkClass(page === 'signin')}`}
            >
              Sign in
            </button>
          )}

          <button
            type="button"
            onClick={() => navigateTo('bag')}
            className={`inline-flex items-center gap-2 px-3.5 py-2 border rounded-[3px] transition-colors cursor-pointer ${
              page === 'bag'
                ? 'border-[#2F4A3C] text-[#2F4A3C] bg-[#EDE5D6]'
                : 'border-[#26231D]/15 hover:border-[#2F4A3C] hover:text-[#2F4A3C]'
            }`}
          >
            <ShoppingBag className="w-[16px] h-[16px] stroke-[1.75]" />
            <span>Bag ({totals.count})</span>
          </button>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="md:hidden p-2 rounded-[3px] border border-[#26231D]/20"
            aria-label="Toggle navigation"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {mobileMenuOpen && (
        <div className="md:hidden border-t border-[#DBD1BF] bg-[#F5F0E6] px-5 py-4 flex flex-col gap-3 text-[15px] font-medium">
          {[
            { label: 'Discover', action: () => navigateTo('discover') },
            { label: 'Concierge', action: () => navigateTo('concierge') },
            { label: 'Bookshelves', action: () => scrollToHomeSection('shelves') },
            { label: 'The journal', action: () => scrollToHomeSection('journal') },
            {
              label: isSignedIn ? 'My shelf' : 'Sign in',
              action: () => navigateTo(isSignedIn ? 'shelf' : 'signin'),
            },
            ...(isSignedIn
              ? [{ label: 'My orders', action: () => navigateTo('orders') }]
              : []),
          ].map((item) => (
            <button
              key={item.label}
              type="button"
              onClick={() => {
                closeMobile();
                item.action();
              }}
              className="text-left py-1 hover:text-[#2F4A3C]"
            >
              {item.label}
            </button>
          ))}
        </div>
      )}
    </header>
  );
}
