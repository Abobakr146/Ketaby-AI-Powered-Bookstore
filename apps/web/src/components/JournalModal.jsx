import { X } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';

export default function JournalModal() {
  const { journalOpen, setJournalOpen, journal } = useStore();
  if (!journalOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-[#1E2922]/60 backdrop-blur-[2px] flex items-center justify-center p-4"
      onClick={() => setJournalOpen(false)}
    >
      <div
        className="bg-[#1E2922] text-[#F5F0E6] border border-[#D8BD8A]/35 rounded-[6px] max-w-[580px] w-full p-8 sm:p-10 space-y-5 relative shadow-soft"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={() => setJournalOpen(false)}
          className="absolute top-5 right-5 w-8 h-8 rounded-[3px] border border-[#F5F0E6]/20 flex items-center justify-center hover:border-[#D8BD8A] transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
        <div className="eyebrow text-[#D8BD8A]">{journal.issueLabel}</div>
        <h3 className="font-serif text-[30px] sm:text-[34px] font-semibold leading-[1.12] pr-8">
          {journal.headline}
        </h3>
        <div className="w-12 h-px bg-[#D8BD8A]/60" />
        <p className="reading-text text-[17px] leading-[1.75] text-[#F5F0E6]/75">{journal.body}</p>
      </div>
    </div>
  );
}
