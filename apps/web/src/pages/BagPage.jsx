import { useState } from 'react';
import { BookOpen, Minus, Plus } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice, stockState, FREE_DELIVERY_THRESHOLD } from '../lib/books.js';
import BookCover from '../components/BookCover.jsx';

const PROMO_CODE = 'FOLIO10';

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
  const [promoError, setPromoError] = useState('');
  const [isGiftOrder, setIsGiftOrder] = useState(false);

  const visibleItems = bag.filter((item) => booksById[item.id]);
  const hasPhysicalItems = visibleItems.some((item) => !booksById[item.id]?.isEbook);

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16 space-y-9">
      <div>
        <div className="eyebrow text-[#2F4A3C] mb-3">Good choices, all together</div>
        <h1 className="font-serif text-[38px] sm:text-[46px] font-semibold tracking-[-0.02em]">
          Your next chapter, in the bag.
        </h1>
        <p className="reading-text text-[17px] text-[#5A5347] mt-2">
          {totals.count} {totals.count === 1 ? 'ebook' : 'ebooks'}, ready for your library.
        </p>
      </div>

      {visibleItems.length === 0 ? (
        <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-14 text-center space-y-4">
          <BookOpen className="w-9 h-9 mx-auto text-[#2F4A3C] stroke-[1.4]" />
          <h2 className="font-serif text-[26px] font-semibold">Your bag is empty</h2>
          <p className="reading-text text-[16px] text-[#5A5347]">
            Explore our hand-picked shelves to find your next read.
          </p>
          <button
            type="button"
            onClick={() => navigateTo('discover')}
            className="px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer"
          >
            Explore the shelves
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-9 items-start">
          <div className="lg:col-span-8 space-y-5">
            {hasPhysicalItems && totals.subtotal >= FREE_DELIVERY_THRESHOLD && (
              <div className="bg-[#D5DED2] rounded-[4px] p-5 border border-[#2F4A3C]/15 border-l-2 border-l-[#2F4A3C]">
                <div className="font-serif text-[17px] font-semibold">A good read. Free delivery.</div>
                <div className="text-[13px] text-[#3D372E] mt-0.5">
                  Your order qualifies for free standard shipping.
                </div>
              </div>
            )}

            {!hasPhysicalItems && (
              <div className="bg-[#D5DED2] rounded-[4px] p-5 border border-[#2F4A3C]/15 border-l-2 border-l-[#2F4A3C]">
                <div className="font-serif text-[17px] font-semibold">
                  Instant access in your library.
                </div>
                <div className="text-[13px] text-[#3D372E] mt-0.5">
                  Every ebook you buy is saved to your Ketaby library, ready to read in the browser.
                </div>
              </div>
            )}

            <div className="space-y-4">
              {visibleItems.map((item) => {
                const book = booksById[item.id];
                const stock = stockState(book);
                const atMax = stock.known && item.qty >= book.stock;
                const isEbook = Boolean(book.isEbook);
                return (
                  <div
                    key={book.id}
                    className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-5"
                  >
                    <div className="flex items-start gap-5">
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
                          className="font-serif font-semibold text-[18px] hover:text-[#2F4A3C] cursor-pointer transition-colors"
                        >
                          {book.title}
                        </h3>
                        <div className="text-[12.5px] text-[#8A8072]">
                          {book.author} · {book.format} · {book.language}
                        </div>
                        {isEbook ? (
                          <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#2F4A3C]">
                            Ebook · Instant access in your library
                          </div>
                        ) : stock.known ? (
                          <div
                            className={`text-[11px] font-semibold uppercase tracking-[0.08em] ${
                              stock.tone === 'out'
                                ? 'text-[#9B3B30]'
                                : stock.tone === 'low'
                                ? 'text-[#B08A4F]'
                                : 'text-[#3F6650]'
                            }`}
                          >
                            {stock.label}
                          </div>
                        ) : (
                          <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#3F6650]">
                            In stock
                          </div>
                        )}
                        <div className="flex items-center gap-4 pt-1.5">
                          {isEbook ? (
                            <span className="text-[12px] text-[#5A5347]">1 personal licence</span>
                          ) : (
                            <div className="inline-flex items-center border border-[#26231D]/15 rounded-[3px] px-1.5 py-0.5 text-[13px] bg-[#F5F0E6]">
                              <button
                                type="button"
                                onClick={() => updateBagQty(book.id, -1)}
                                className="p-1.5 cursor-pointer hover:text-[#2F4A3C]"
                              >
                                <Minus className="w-3 h-3" />
                              </button>
                              <span className="w-6 text-center font-semibold">{item.qty}</span>
                              <button
                                type="button"
                                onClick={() => updateBagQty(book.id, 1)}
                                disabled={atMax}
                                className={`p-1.5 ${
                                  atMax ? 'text-[#DBD1BF] cursor-not-allowed' : 'cursor-pointer hover:text-[#2F4A3C]'
                                }`}
                              >
                                <Plus className="w-3 h-3" />
                              </button>
                            </div>
                          )}
                          <button
                            type="button"
                            onClick={(e) => {
                              toggleWishlist(book.id, e);
                              removeFromBag(book.id);
                            }}
                            className="text-[12px] text-[#8A8072] hover:text-[#26231D] cursor-pointer transition-colors"
                          >
                            Save for later
                          </button>
                          <button
                            type="button"
                            onClick={() => removeFromBag(book.id)}
                            className="text-[12px] text-[#8A8072] hover:text-[#9B3B30] cursor-pointer transition-colors"
                          >
                            Remove
                          </button>
                        </div>
                      </div>
                    </div>

                    <div className="font-serif text-[20px] font-semibold self-end sm:self-center">
                      {formatPrice((book.price || 0) * item.qty)}
                    </div>
                  </div>
                );
              })}
            </div>

            <button
              type="button"
              onClick={() => navigateTo('discover')}
              className="inline-flex items-center gap-1.5 text-[12px] font-semibold uppercase tracking-[0.07em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[5px] hover:decoration-[#2F4A3C] cursor-pointer"
            >
              <span>Keep exploring the shelves</span>
            </button>

            {hasPhysicalItems && (
              <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="font-serif text-[17px] font-semibold">A book is a lovely way to say something.</div>
                <label className="inline-flex items-center gap-2 text-[12.5px] text-[#5A5347] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isGiftOrder}
                    onChange={(e) => setIsGiftOrder(e.target.checked)}
                    className="accent-[#2F4A3C]"
                  />
                  <span>This order is a gift · Add a note at checkout</span>
                </label>
              </div>
            )}
          </div>

          <div className="lg:col-span-4 bg-[#EDE5D6] rounded-[6px] p-7 space-y-5 border border-[#DBD1BF]">
            <h2 className="font-serif text-[23px] font-semibold">The happy total.</h2>
            <div className="space-y-2.5 text-[14px]">
              <div className="flex justify-between">
                <span className="text-[#5A5347]">
                  Subtotal ({totals.count} {totals.count === 1 ? 'ebook' : 'ebooks'})
                </span>
                <span className="font-semibold">{formatPrice(totals.subtotal)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#5A5347]">
                  {hasPhysicalItems ? 'Standard delivery' : 'Digital delivery'}
                </span>
                <span className="font-semibold text-[#3F6650]">
                  {hasPhysicalItems ? 'Free' : 'Instant'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#5A5347]">Estimated tax</span>
                <span className="font-semibold">{formatPrice(totals.estimatedTax)}</span>
              </div>
              {promoApplied && (
                <div className="flex justify-between text-[#2F4A3C]">
                  <span>Promo (FOLIO10)</span>
                  <span className="font-semibold">-{formatPrice(totals.discount)}</span>
                </div>
              )}
            </div>

            <div className="space-y-2">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  // Must mirror the server's promo rule (FOLIO10 = 10% off
                  // subtotal); otherwise the bag total and the charged total
                  // would disagree at checkout.
                  const entered = promoCode.trim().toUpperCase();
                  if (entered !== PROMO_CODE) {
                    setPromoApplied(false);
                    setPromoError(entered ? 'Invalid promo code.' : 'Enter a promo code.');
                    return;
                  }
                  setPromoError('');
                  setPromoApplied(true);
                  showToast('10% reader discount applied');
                }}
                className="flex items-center bg-[#FCFAF5] rounded-[3px] border border-[#26231D]/20 px-4 py-2.5 focus-within:border-[#2F4A3C] transition-colors"
              >
                <input
                  type="text"
                  value={promoCode}
                  onChange={(e) => {
                    setPromoCode(e.target.value);
                    if (promoError) setPromoError('');
                  }}
                  aria-invalid={Boolean(promoError)}
                  placeholder="Promo code"
                  className="flex-1 text-[13px] bg-transparent outline-none min-w-0"
                />
                <button
                  type="submit"
                  className="text-[11.5px] font-semibold uppercase tracking-[0.07em] text-[#2F4A3C] cursor-pointer"
                >
                  Apply
                </button>
              </form>
              {promoError && (
                <p role="alert" className="text-[12px] text-[#9B3B30]">
                  {promoError}
                </p>
              )}
            </div>

            <div className="pt-4 border-t border-[#26231D]/15 flex justify-between items-baseline">
              <span className="font-serif text-[19px] font-semibold">Total</span>
              <span className="font-serif text-[25px] font-semibold">{formatPrice(totals.grandTotal)}</span>
            </div>

            <button
              type="button"
              onClick={() => navigateTo('checkout')}
              className="w-full py-3.5 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] inline-flex items-center justify-center gap-2 hover:bg-[#243A2E] transition-colors cursor-pointer"
            >
              Continue to checkout
            </button>

            <div className="text-[11px] text-center text-[#8A8072] space-y-1">
              <div>Secure checkout · Saved to your library</div>
              <div>Every purchase supports independent discovery</div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
