import { useState } from 'react';
import { Library, Menu, Package, ShoppingBag, UserRound, X } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import Logo from './Logo.jsx';

const NAV_ITEMS = [
  { key: 'discover', label: 'Discover' },
  { key: 'concierge', label: 'Book Finder' },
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

  const iconNavClass = (active) =>
    `hidden sm:inline-flex items-center justify-center w-9 h-9 rounded-[3px] border transition-colors cursor-pointer ${
      active
        ? 'border-[#2F4A3C] bg-[#EDE5D6] text-[#2F4A3C]'
        : 'border-transparent text-[#5A5347] hover:border-[#26231D]/15 hover:text-[#2F4A3C]'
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

        <nav className="hidden md:flex items-center gap-5 lg:gap-8 text-[13px] font-medium tracking-wide text-[#5A5347]">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => navigateTo(item.key)}
              className={`whitespace-nowrap ${navLinkClass(page === item.key)}`}
            >
              {item.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => scrollToHomeSection('shelves')}
            className="whitespace-nowrap hover:text-[#2F4A3C] transition-colors cursor-pointer"
          >
            Bookshelves
          </button>
          <button
            type="button"
            onClick={() => scrollToHomeSection('journal')}
            className="whitespace-nowrap hover:text-[#2F4A3C] transition-colors cursor-pointer"
          >
            The journal
          </button>
        </nav>

        <div className="flex items-center gap-3 sm:gap-4 text-[13px] font-medium text-[#5A5347]">
          {isSignedIn ? (
            <>
              <button
                type="button"
                onClick={() => navigateTo('library')}
                className={iconNavClass(page === 'library')}
                aria-label="My library"
                title="My library"
                aria-current={page === 'library' ? 'page' : undefined}
              >
                <Library className="w-[18px] h-[18px] stroke-[1.75]" />
              </button>
              <button
                type="button"
                onClick={() => navigateTo('shelf')}
                className={iconNavClass(page === 'shelf')}
                aria-label="My shelf and account"
                title="My shelf & account"
                aria-current={page === 'shelf' ? 'page' : undefined}
              >
                <UserRound className="w-[18px] h-[18px] stroke-[1.75]" />
              </button>
              <button
                type="button"
                onClick={() => navigateTo('orders')}
                className={iconNavClass(page === 'orders')}
                aria-label="My orders"
                title="My orders"
                aria-current={page === 'orders' ? 'page' : undefined}
              >
                <Package className="w-[18px] h-[18px] stroke-[1.75]" />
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
            { label: 'Book Finder', action: () => navigateTo('concierge') },
            { label: 'Bookshelves', action: () => scrollToHomeSection('shelves') },
            { label: 'The journal', action: () => scrollToHomeSection('journal') },
            ...(isSignedIn
              ? [
                  {
                    label: 'My library',
                    icon: Library,
                    action: () => navigateTo('library'),
                  },
                  {
                    label: 'My shelf',
                    icon: UserRound,
                    action: () => navigateTo('shelf'),
                  },
                  {
                    label: 'My orders',
                    icon: Package,
                    action: () => navigateTo('orders'),
                  },
                ]
              : [
                  {
                    label: 'Sign in',
                    icon: UserRound,
                    action: () => navigateTo('signin'),
                  },
                ]),
          ].map((item) => (
            <button
              key={item.label}
              type="button"
              onClick={() => {
                closeMobile();
                item.action();
              }}
              className="flex items-center gap-2.5 text-left py-1 hover:text-[#2F4A3C]"
            >
              {item.icon && <item.icon className="w-4 h-4 text-[#2F4A3C]" />}
              <span>{item.label}</span>
            </button>
          ))}
        </div>
      )}
    </header>
  );
}
