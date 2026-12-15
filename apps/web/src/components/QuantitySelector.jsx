import { Minus, Plus } from 'lucide-react';

export default function QuantitySelector({ qty, onDecrease, onIncrease }) {
  return (
    <div className="inline-flex items-center border-[1.5px] border-[#18181B] rounded-full bg-white px-2 py-1.5">
      <button
        type="button"
        onClick={onDecrease}
        className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-[#EDE9DF] cursor-pointer"
      >
        <Minus className="w-3.5 h-3.5" />
      </button>
      <span className="w-8 text-center font-bold text-[14px]">{qty}</span>
      <button
        type="button"
        onClick={onIncrease}
        className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-[#EDE9DF] cursor-pointer"
      >
        <Plus className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}
