import { useStore } from '../context/StoreContext.jsx';

export default function Footer() {
  const { navigateTo, scrollToHomeSection, setJournalOpen } = useStore();

  const linkClass =
    'text-[#F5F0E6]/70 hover:text-[#F5F0E6] transition-colors cursor-pointer text-left';

  return (
    <footer className="bg-[#1E2922] text-[#F5F0E6] mt-auto">
      <div className="max-w-[1220px] mx-auto px-5 sm:px-8 pt-16 pb-10">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-10 pb-14">
          <div className="md:col-span-5 space-y-4">
            <div className="font-serif text-[34px] font-semibold tracking-[-0.02em] leading-none">
              Ketaby
            </div>
            <div className="font-serif text-[18px] text-[#D8BD8A]">
              Open research, thoughtfully curated.
            </div>
            <p className="text-[13.5px] text-[#F5F0E6]/60 max-w-[260px] leading-relaxed">
              An independent catalogue of open-access technical books in
              manufacturing, AI, energy and sustainability.
            </p>
          </div>

          <div className="md:col-span-7 grid grid-cols-2 sm:grid-cols-3 gap-8 text-[13.5px]">
            <div className="space-y-4">
              <div className="eyebrow text-[#D8BD8A]">Explore</div>
              <ul className="space-y-2.5">
                <li>
                  <button type="button" onClick={() => navigateTo('discover')} className={linkClass}>
                    All books
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => scrollToHomeSection('shelves')}
                    className={linkClass}
                  >
                    Curated shelves
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => navigateTo('concierge')}
                    className={linkClass}
                  >
                    Your AI concierge
                  </button>
                </li>
              </ul>
            </div>

            <div className="space-y-4">
              <div className="eyebrow text-[#D8BD8A]">Folio</div>
              <ul className="space-y-2.5">
                <li>
                  <button type="button" onClick={() => setJournalOpen(true)} className={linkClass}>
                    Our story
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => scrollToHomeSection('journal')}
                    className={linkClass}
                  >
                    The journal
                  </button>
                </li>
                <li>
                  <button type="button" onClick={() => navigateTo('signin')} className={linkClass}>
                    Get in touch
                  </button>
                </li>
              </ul>
            </div>

            <div className="space-y-4">
              <div className="eyebrow text-[#D8BD8A]">Good to know</div>
              <ul className="space-y-2.5">
                <li>
                  <button type="button" onClick={() => navigateTo('bag')} className={linkClass}>
                    Delivery &amp; returns
                  </button>
                </li>
                <li>
                  <button type="button" onClick={() => navigateTo('concierge')} className={linkClass}>
                    FAQs
                  </button>
                </li>
                <li>
                  <button type="button" onClick={() => setJournalOpen(true)} className={linkClass}>
                    Privacy &amp; terms
                  </button>
                </li>
              </ul>
            </div>
          </div>
        </div>

        <div className="pt-6 border-t border-[#F5F0E6]/10 flex flex-col sm:flex-row items-center justify-between gap-3 text-[12px] text-[#F5F0E6]/50">
          <div>© 2026 Ketaby. Open access, curated by subject.</div>
          <div>Made for curious minds.</div>
        </div>
      </div>
    </footer>
  );
}
