import { useStore } from '../context/StoreContext.jsx';

export default function Footer() {
  const { navigateTo, scrollToHomeSection, setJournalOpen } = useStore();

  return (
    <footer className="bg-[#C9D9EE] text-[#0F1C2E] mt-auto">
      <div className="max-w-[1220px] mx-auto px-5 sm:px-8 pt-14 pb-10">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-10 pb-12">
          <div className="md:col-span-5 space-y-3">
            <div className="text-[36px] font-extrabold tracking-[-0.04em] leading-none">
              ketaby
            </div>
            <div className="text-[16px] font-bold pt-1">For the love of a good book.</div>
            <p className="text-[13.5px] text-[#1E293B]">
              Thoughtfully human. Intelligently matched.
            </p>
          </div>

          <div className="md:col-span-7 grid grid-cols-2 sm:grid-cols-3 gap-8 text-[14px]">
            <div className="space-y-3">
              <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8]">
                EXPLORE
              </div>
              <ul className="space-y-2.5">
                <li>
                  <button
                    type="button"
                    onClick={() => navigateTo('discover')}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    All books
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => scrollToHomeSection('shelves')}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    Curated shelves
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => navigateTo('concierge')}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    Your AI concierge
                  </button>
                </li>
              </ul>
            </div>

            <div className="space-y-3">
              <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8]">
                FOLIO
              </div>
              <ul className="space-y-2.5">
                <li>
                  <button
                    type="button"
                    onClick={() => setJournalOpen(true)}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    Our story
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => scrollToHomeSection('journal')}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    The journal
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => navigateTo('signin')}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    Get in touch
                  </button>
                </li>
              </ul>
            </div>

            <div className="space-y-3">
              <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8]">
                GOOD TO KNOW
              </div>
              <ul className="space-y-2.5">
                <li>
                  <button
                    type="button"
                    onClick={() => navigateTo('bag')}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    Delivery &amp; returns
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => navigateTo('concierge')}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    FAQs
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => setJournalOpen(true)}
                    className="hover:text-[#1D4ED8] cursor-pointer"
                  >
                    Privacy &amp; terms
                  </button>
                </li>
              </ul>
            </div>
          </div>
        </div>

        <div className="pt-6 border-t border-[#0F1C2E]/15 flex flex-col sm:flex-row items-center justify-between gap-3 text-[12px] text-[#1E293B]">
          <div>© 2026 Folio. A new chapter in book discovery.</div>
          <div>Made for readers, by readers.</div>
        </div>
      </div>
    </footer>
  );
}
