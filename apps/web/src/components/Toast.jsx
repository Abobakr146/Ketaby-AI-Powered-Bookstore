import { Check } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';

export default function Toast() {
  const { toastMsg } = useStore();
  if (!toastMsg) return null;
  return (
    <div
      className="fixed bottom-6 right-6 z-50 bg-[#1E2922] text-[#F5F0E6] px-5 py-3 rounded-[4px] border border-[#D8BD8A]/30 text-[13px] font-medium flex items-center gap-2.5 shadow-soft"
    >
      <Check className="w-4 h-4 text-[#D8BD8A]" />
      <span>{toastMsg}</span>
    </div>
  );
}
