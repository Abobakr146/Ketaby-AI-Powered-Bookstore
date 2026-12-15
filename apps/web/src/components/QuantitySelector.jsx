import { Minus, Plus } from 'lucide-react';

export default function QuantitySelector({ qty, onDecrease, onIncrease }) {
  return (
    <div className="inline-flex items-center border border-[#26231D]/20 rounded-[3px] bg-[#FCFAF5] px-1.5 py-1">
      <button
        type="button"
        onClick={onDecrease}
        className="w-8 h-8 rounded-[2px] flex items-center justify-center hover:bg-[#EDE5D6] cursor-pointer"
      >
        <Minus className="w-3.5 h-3.5" />
      </button>
      <span className="w-8 text-center font-semibold text-[14px]">{qty}</span>
      <button
        type="button"
        onClick={onIncrease}
        className="w-8 h-8 rounded-[2px] flex items-center justify-center hover:bg-[#EDE5D6] cursor-pointer"
      >
        <Plus className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}
