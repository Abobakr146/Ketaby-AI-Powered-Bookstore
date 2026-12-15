import { useState } from 'react';
import { BookOpen, Minus, Plus } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice } from '../lib/books.js';
import BookCover from '../components/BookCover.jsx';

export default function BagPage() {
  const {
    bag,
    booksById,
    navigateTo,
    updateBagQty,
    removeFromBag,
    toggleWishlist,
    promoApplied,
    setPromoApplied,
    totals,
    showToast,
  } = useStore();
  const [promoCode, setPromoCode] = useState('');
  const [isGiftOrder, setIsGiftOrder] = useState(false);

  const visibleItems = bag.filter((item) => booksById[item.id]);

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
      <div>
        <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8] mb-2">
          GOOD CHOICES, ALL TOGETHER
        </div>
        <h1 className="text-[36px] sm:text-[42px] font-extrabold tracking-[-0.03em]">
          Your next chapter, in the bag.
        </h1>
        <p className="text-[14.5px] text-[#475569] mt-1">
          {totals.count} {totals.count === 1 ? 'book' : 'books'}. A little something to look
          forward to.
        </p>
      </div>

      {visibleItems.length === 0 ? (
        <div className="bg-white rounded-[24px] border border-[#DCE3EC] p-14 text-center space-y-4">
          <BookOpen className="w-10 h-10 mx-auto text-[#1D4ED8]" />
          <h2 className="text-[22px] font-extrabold">Your bag is empty</h2>
          <p className="text-[14px] text-[#475569]">
            Explore our curated shelves to find your next read.
          </p>
          <button
            type="button"
            onClick={() => navigateTo('discover')}
            className="px-6 py-3 rounded-full bg-[#1D4ED8] text-white text-[14px] font-semibold border-[1.5px] border-[#0F1C2E] cursor-pointer"
          >
            Explore the shelves
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <div className="lg:col-span-8 space-y-5">
            {totals.subtotal >= 40 && (
              <div className="bg-[#F5C451] rounded-[16px] p-5 border border-[#0F1C2E]/10">
                <div className="font-extrabold text-[15px]">A good read. Free delivery.</div>
                <div className="text-[13px] text-[#0F1C2E]/80">
                  Your order qualifies for free standard shipping.
                </div>
              </div>
            )}

            <div className="space-y-4">
              {visibleItems.map((item) => {
                const book = booksById[item.id];
                return (
                  <div
                    key={book.id}
                    className="bg-white rounded-[18px] border border-[#DCE3EC] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-5"
                  >
                    <div className="flex items-start gap-4">
                      <div
                        onClick={() => navigateTo('book', book.id)}
                        className="cursor-pointer"
                      >
                        <BookCover
                          titleLines={book.coverTitle}
                          author={book.author}
                          bgColor={book.coverBg}
                          coverUrl={book.coverUrl}
                          size="sm"
                        />
                      </div>
                      <div className="space-y-1.5">
                        <h3
                          onClick={() => navigateTo('book', book.id)}
                          className="font-extrabold text-[16px] hover:text-[#1D4ED8] cursor-pointer"
                        >
                          {book.title}
                        </h3>
                        <div className="text-[12.5px] text-[#64748B]">
                          {book.author} · {book.format} · {book.language}
                        </div>
                        <div className="text-[11.5px] font-semibold text-emerald-700">In stock</div>
                        <div className="flex items-center gap-4 pt-1">
                          <div className="inline-flex items-center border border-[#DCE3EC] rounded-full px-2 py-0.5 text-[13px]">
                            <button
                              type="button"
                              onClick={() => updateBagQty(book.id, -1)}
                              className="p-1 cursor-pointer"
                            >
                              <Minus className="w-3 h-3" />
                            </button>
                            <span className="w-6 text-center font-semibold">{item.qty}</span>
                            <button
                              type="button"
                              onClick={() => updateBagQty(book.id, 1)}
                              className="p-1 cursor-pointer"
                            >
                              <Plus className="w-3 h-3" />
                            </button>
                          </div>
                          <button
                            type="button"
                            onClick={(e) => {
                              toggleWishlist(book.id, e);
                              removeFromBag(book.id);
                            }}
                            className="text-[12px] text-[#64748B] hover:text-[#0F1C2E] cursor-pointer"
                          >
                            Save for later
                          </button>
                          <button
                            type="button"
                            onClick={() => removeFromBag(book.id)}
                            className="text-[12px] text-[#64748B] hover:text-red-600 cursor-pointer"
                          >
                            Remove
                          </button>
                        </div>
                      </div>
                    </div>

                    <div className="text-[18px] font-extrabold self-end sm:self-center">
                      {formatPrice((book.price || 0) * item.qty)}
                    </div>
                  </div>
                );
              })}
            </div>

            <button
              type="button"
              onClick={() => navigateTo('discover')}
              className="inline-flex items-center gap-1.5 text-[13.5px] font-semibold text-[#1D4ED8] hover:underline cursor-pointer"
            >
              <span>Keep exploring the shelves</span>
            </button>

            <div className="bg-white rounded-[16px] border border-[#DCE3EC] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="font-bold text-[14.5px]">A book is a lovely way to say something.</div>
              <label className="inline-flex items-center gap-2 text-[12.5px] text-[#475569] cursor-pointer">
                <input
                  type="checkbox"
                  checked={isGiftOrder}
                  onChange={(e) => setIsGiftOrder(e.target.checked)}
                  className="accent-[#1D4ED8]"
                />
                <span>This order is a gift · Add a note at checkout</span>
              </label>
            </div>
          </div>

          <div className="lg:col-span-4 bg-[#E3ECF9] rounded-[22px] p-6 sm:p-7 space-y-5 border border-[#0F1C2E]/10">
            <h2 className="text-[20px] font-extrabold">The happy total.</h2>
            <div className="space-y-2.5 text-[14px]">
              <div className="flex justify-between">
                <span className="text-[#475569]">Subtotal ({totals.count} books)</span>
                <span className="font-bold">{formatPrice(totals.subtotal)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#475569]">Standard delivery</span>
                <span className="font-bold text-emerald-700">Free</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#475569]">Estimated tax</span>
                <span className="font-bold">{formatPrice(totals.estimatedTax)}</span>
              </div>
              {promoApplied && (
                <div className="flex justify-between text-[#1D4ED8]">
                  <span>Promo (FOLIO10)</span>
                  <span className="font-bold">-{formatPrice(totals.discount)}</span>
                </div>
              )}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (promoCode.trim()) {
                  setPromoApplied(true);
                  showToast('10% reader discount applied');
                }
              }}
              className="flex items-center bg-white rounded-full border border-[#0F1C2E]/20 px-4 py-2"
            >
              <input
                type="text"
                value={promoCode}
                onChange={(e) => setPromoCode(e.target.value)}
                placeholder="Promo code"
                className="flex-1 text-[13px] bg-transparent outline-none min-w-0"
              />
              <button
                type="submit"
                className="text-[12.5px] font-bold text-[#1D4ED8] cursor-pointer"
              >
                Apply
              </button>
            </form>

            <div className="pt-3 border-t border-[#0F1C2E]/15 flex justify-between items-baseline">
              <span className="text-[16px] font-extrabold">Total</span>
              <span className="text-[22px] font-extrabold">{formatPrice(totals.grandTotal)}</span>
            </div>

            <button
              type="button"
              onClick={() => navigateTo('checkout')}
              className="w-full py-3.5 rounded-full bg-[#1D4ED8] text-white text-[14px] font-semibold border-[1.5px] border-[#0F1C2E] inline-flex items-center justify-center gap-2 hover:-translate-y-0.5 transition-transform cursor-pointer"
              style={{ boxShadow: '3px 4px 0px #0F1C2E' }}
            >
              Continue to checkout
            </button>

            <div className="text-[11px] text-center text-[#475569] space-y-0.5">
              <div>Secure checkout · Easy returns</div>
              <div>Every order supports independent discovery</div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
