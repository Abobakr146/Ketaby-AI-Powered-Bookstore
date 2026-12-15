import { Check } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';

export default function Toast() {
  const { toastMsg } = useStore();
  if (!toastMsg) return null;
  return (
    <div
      className="fixed bottom-6 right-6 z-50 bg-[#0B1626] text-[#F5C451] px-5 py-3 rounded-full border-[1.5px] border-[#0F1C2E] text-[13px] font-bold flex items-center gap-2"
      style={{ boxShadow: '3px 4px 0px #0F1C2E' }}
    >
      <Check className="w-4 h-4" />
      <span>{toastMsg}</span>
    </div>
  );
}
