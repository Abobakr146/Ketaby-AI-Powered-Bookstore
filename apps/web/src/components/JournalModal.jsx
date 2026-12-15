import { X } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';

export default function JournalModal() {
  const { journalOpen, setJournalOpen, journal } = useStore();
  if (!journalOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4"
      onClick={() => setJournalOpen(false)}
    >
      <div
        className="bg-[#141418] text-white border-[1.5px] border-[#D6FC51] rounded-[24px] max-w-[560px] w-full p-7 sm:p-9 space-y-4 relative"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={() => setJournalOpen(false)}
          className="absolute top-5 right-5 w-8 h-8 rounded-full border border-white/25 flex items-center justify-center cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
        <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#D6FC51]">
          {journal.issueLabel}
        </div>
        <h3 className="text-[28px] font-extrabold leading-tight">{journal.headline}</h3>
        <p className="text-[14.5px] leading-[1.7] text-[#D4D4D8]">{journal.body}</p>
      </div>
    </div>
  );
}
