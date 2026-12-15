import { Check } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';

export default function Toast() {
  const { toastMsg } = useStore();
  if (!toastMsg) return null;
  return (
    <div
      className="fixed bottom-6 right-6 z-50 bg-[#141418] text-[#D6FC51] px-5 py-3 rounded-full border-[1.5px] border-[#18181B] text-[13px] font-bold flex items-center gap-2"
      style={{ boxShadow: '3px 4px 0px #18181B' }}
    >
      <Check className="w-4 h-4" />
      <span>{toastMsg}</span>
    </div>
  );
}
