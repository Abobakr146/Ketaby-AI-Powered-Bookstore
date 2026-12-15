import { useState } from 'react';
import { ArrowLeft, ArrowUpRight, Check, Lock } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice, isUuid } from '../lib/books.js';
import * as api from '../services/api.js';
import BookCover from '../components/BookCover.jsx';

const INPUT_CLASS =
  'w-full px-4 py-2.5 rounded-[10px] bg-white border border-[#18181B]/25 text-[14px] outline-none focus:border-[#5E2CED]';

export default function CheckoutPage() {
  const { bag, booksById, navigateTo, clearBag, totals, user, promoApplied } = useStore();

  const [checkoutEmail, setCheckoutEmail] = useState(user?.email || '');
  const [firstName, setFirstName] = useState(user?.firstName || '');
  const [lastName, setLastName] = useState(user?.lastName || '');
  const [street, setStreet] = useState('');
  const [apt, setApt] = useState('');
  const [city, setCity] = useState('');
  const [zip, setZip] = useState('');
  const [stateRegion, setStateRegion] = useState('');
  const [country, setCountry] = useState('United States');
  const [phone, setPhone] = useState('');
  const [sameAsBilling, setSameAsBilling] = useState(true);
  const [paymentMethod, setPaymentMethod] = useState('card');
  const [orderPlaced, setOrderPlaced] = useState(false);
  const [orderNote, setOrderNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [checkoutError, setCheckoutError] = useState('');

  const visibleItems = bag.filter((item) => booksById[item.id]);

  const placeOrder = async (e) => {
    e.preventDefault();
    setCheckoutError('');
    setSubmitting(true);

    // Real API books (UUID ids) are placed through the backend `createOrder`
    // mutation. Demo-fallback books (slug ids) — or an unreachable API — fall
    // back to the original local-only behaviour and say so on the success
    // screen. Card fields below are display-only and are never sent/stored.
    const allApiBooks = visibleItems.length > 0 && visibleItems.every((i) => isUuid(i.id));
    let placedOrder = null;
    if (allApiBooks) {
      try {
        placedOrder = await api.createOrder({
          email: checkoutEmail,
          firstName,
          lastName,
          street: apt ? `${street}, ${apt}` : street,
          city,
          postalCode: zip,
          state: stateRegion,
          country,
          phone,
          paymentMethod,
          promoCode: promoApplied ? 'FOLIO10' : '',
          items: visibleItems.map((item) => ({
            bookId: item.id,
            quantity: item.qty,
          })),
        });
      } catch {
        placedOrder = null;
      }
    }

    setSubmitting(false);
    clearBag();
    setOrderPlaced(true);
    setOrderNote(
      placedOrder
        ? `Order #${placedOrder.id} confirmed with the Ketaby API — total ${formatPrice(
            placedOrder.totalPrice
          )}.`
        : 'Placed locally — only catalogue books are recorded server-side.'
    );
  };

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
      <div className="flex items-center gap-2 text-[12px] text-[#71717A]">
        <button
          type="button"
          onClick={() => navigateTo('bag')}
          className="hover:text-[#5E2CED] cursor-pointer"
        >
          Your bag
        </button>
        <span>›</span>
        <span className="text-[#18181B] font-semibold">Billing &amp; payment</span>
        <span>›</span>
        <span>A new chapter</span>
      </div>

      <div>
        <h1 className="text-[36px] sm:text-[42px] font-extrabold tracking-[-0.03em]">
          Almost on your bookshelf.
        </h1>
        <p className="text-[14.5px] text-[#52525B] mt-1">
          A few details, then we&apos;ll take it from here.
        </p>
      </div>

      {orderPlaced ? (
        <div
          className="bg-[#D6FC51] rounded-[24px] border-[1.5px] border-[#18181B] p-10 text-center space-y-4 max-w-[600px]"
          style={{ boxShadow: '5px 6px 0px #18181B' }}
        >
          <div className="w-12 h-12 rounded-full bg-[#18181B] text-[#D6FC51] flex items-center justify-center mx-auto">
            <Check className="w-6 h-6" />
          </div>
          <h2 className="text-[28px] font-extrabold">Your parcel is on its way.</h2>
          <p className="text-[14.5px] text-[#18181B]/80">
            We&apos;ve sent an order confirmation to {checkoutEmail}. Happy reading!
          </p>
          {orderNote && <p className="text-[12.5px] text-[#18181B]/70">{orderNote}</p>}
          <button
            type="button"
            onClick={() => {
              setOrderPlaced(false);
              navigateTo('home');
            }}
            className="px-6 py-3 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] cursor-pointer"
          >
            Return home
          </button>
        </div>
      ) : visibleItems.length === 0 ? (
        <div className="bg-white rounded-[24px] border border-[#E5E1D8] p-10 text-center space-y-4 max-w-[560px]">
          <h2 className="text-[20px] font-extrabold">Your bag is empty</h2>
          <p className="text-[14px] text-[#52525B]">Add a book first, then come back to check out.</p>
          <button
            type="button"
            onClick={() => navigateTo('discover')}
            className="px-6 py-3 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] cursor-pointer"
          >
            Explore the shelves
          </button>
        </div>
      ) : (
        <form onSubmit={placeOrder} className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <div className="lg:col-span-7 space-y-8">
            <div className="space-y-3">
              <h2 className="text-[16px] font-extrabold">01 Your details</h2>
              <div>
                <label className="block text-[12px] font-semibold mb-1">Email address</label>
                <input
                  type="email"
                  required
                  value={checkoutEmail}
                  onChange={(e) => setCheckoutEmail(e.target.value)}
                  placeholder="you@example.com"
                  className={INPUT_CLASS}
                />
                <p className="text-[11.5px] text-[#71717A] mt-1">
                  We&apos;ll send your order confirmation and delivery updates here.
                </p>
              </div>
            </div>

            <div className="space-y-4">
              <h2 className="text-[16px] font-extrabold">02 Billing address</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[12px] font-semibold mb-1">First name</label>
                  <input
                    type="text"
                    required
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    placeholder="First name"
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <label className="block text-[12px] font-semibold mb-1">Last name</label>
                  <input
                    type="text"
                    required
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    placeholder="Last name"
                    className={INPUT_CLASS}
                  />
                </div>
              </div>

              <div>
                <label className="block text-[12px] font-semibold mb-1">Street address</label>
                <input
                  type="text"
                  required
                  value={street}
                  onChange={(e) => setStreet(e.target.value)}
                  placeholder="Street and house number"
                  className={INPUT_CLASS}
                />
              </div>

              <div>
                <label className="block text-[12px] font-semibold mb-1">
                  Apartment, suite, etc. (optional)
                </label>
                <input
                  type="text"
                  value={apt}
                  onChange={(e) => setApt(e.target.value)}
                  placeholder="Apartment, suite, floor"
                  className={INPUT_CLASS}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[12px] font-semibold mb-1">City</label>
                  <input
                    type="text"
                    required
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="City"
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <label className="block text-[12px] font-semibold mb-1">ZIP / postal code</label>
                  <input
                    type="text"
                    required
                    value={zip}
                    onChange={(e) => setZip(e.target.value)}
                    placeholder="ZIP / postal code"
                    className={INPUT_CLASS}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[12px] font-semibold mb-1">State / region</label>
                  <input
                    type="text"
                    value={stateRegion}
                    onChange={(e) => setStateRegion(e.target.value)}
                    placeholder="Select state"
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <label className="block text-[12px] font-semibold mb-1">Country</label>
                  <select
                    value={country}
                    onChange={(e) => setCountry(e.target.value)}
                    className={INPUT_CLASS}
                  >
                    <option>United States</option>
                    <option>United Kingdom</option>
                    <option>Canada</option>
                    <option>Egypt</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-[12px] font-semibold mb-1">
                  Phone number (optional)
                </label>
                <input
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="For delivery updates"
                  className={INPUT_CLASS}
                />
              </div>

              <button
                type="button"
                onClick={() => setSameAsBilling((s) => !s)}
                className="w-full text-left bg-[#D6FC51] rounded-[12px] px-4 py-3 border border-[#18181B]/15 cursor-pointer"
              >
                <div className="text-[13px] font-bold">
                  Delivery address is the same as billing address
                </div>
                <div className="text-[11px] text-[#18181B]/75">
                  {sameAsBilling
                    ? 'Selected · Use a different delivery address ↗'
                    : 'Using a separate delivery address'}
                </div>
              </button>
            </div>

            <div className="space-y-4">
              <h2 className="text-[16px] font-extrabold">03 Payment method</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setPaymentMethod('card')}
                  className={`p-4 rounded-[12px] text-left border-[1.5px] cursor-pointer ${
                    paymentMethod === 'card'
                      ? 'bg-[#EBE3FC] border-[#5E2CED]'
                      : 'bg-white border-[#E5E1D8]'
                  }`}
                >
                  <div className="text-[13.5px] font-bold">Credit / debit card</div>
                  <div className="text-[11px] text-[#52525B]">Selected · Visa, Mastercard, Amex</div>
                </button>
                <button
                  type="button"
                  onClick={() => setPaymentMethod('paypal')}
                  className={`p-4 rounded-[12px] text-left border-[1.5px] cursor-pointer ${
                    paymentMethod === 'paypal'
                      ? 'bg-[#EBE3FC] border-[#5E2CED]'
                      : 'bg-white border-[#E5E1D8]'
                  }`}
                >
                  <div className="text-[13.5px] font-bold">PayPal</div>
                  <div className="text-[11px] text-[#52525B]">Pay with your PayPal account</div>
                </button>
              </div>

              {paymentMethod === 'card' && (
                <div className="space-y-3">
                  <div>
                    <label className="block text-[12px] font-semibold mb-1">Name on card</label>
                    <input
                      type="text"
                      placeholder="Name as shown on your card"
                      className={INPUT_CLASS}
                    />
                  </div>
                  <div>
                    <label className="block text-[12px] font-semibold mb-1">Card number</label>
                    <input
                      type="text"
                      placeholder="1234 5678 9012 3456"
                      className={INPUT_CLASS}
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-[12px] font-semibold mb-1">Expiry date</label>
                      <input type="text" placeholder="MM / YY" className={INPUT_CLASS} />
                    </div>
                    <div>
                      <label className="block text-[12px] font-semibold mb-1">Security code</label>
                      <input type="text" placeholder="CVC" className={INPUT_CLASS} />
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px] text-[#71717A]">
                    <Lock className="w-3 h-3" />
                    <span>
                      Demo checkout — card details are never sent to or stored by the server.
                    </span>
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="lg:col-span-5 space-y-4">
            <div className="bg-[#EBE3FC] rounded-[22px] p-6 sm:p-7 space-y-5 border border-[#18181B]/10">
              <h2 className="text-[19px] font-extrabold">Your next great reads.</h2>
              <div className="space-y-3 divide-y divide-[#18181B]/10">
                {visibleItems.map((item) => {
                  const book = booksById[item.id];
                  if (!book) return null;
                  return (
                    <div
                      key={book.id}
                      className="pt-3 first:pt-0 flex items-center justify-between gap-3"
                    >
                      <div className="flex items-center gap-3">
                        <BookCover
                          titleLines={book.coverTitle}
                          author={book.author}
                          bgColor={book.coverBg}
                          coverUrl={book.coverUrl}
                          size="xs"
                        />
                        <div>
                          <div className="text-[13.5px] font-bold">{book.title}</div>
                          <div className="text-[11.5px] text-[#52525B]">
                            {book.format} · Qty {item.qty}
                          </div>
                        </div>
                      </div>
                      <div className="text-[13.5px] font-bold">
                        {formatPrice((book.price || 0) * item.qty)}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="space-y-2 pt-3 border-t border-[#18181B]/15 text-[13.5px]">
                <div className="flex justify-between">
                  <span className="text-[#52525B]">Subtotal</span>
                  <span className="font-bold">{formatPrice(totals.subtotal)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#52525B]">Standard delivery</span>
                  <span className="font-bold text-emerald-700">Free</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#52525B]">Estimated tax</span>
                  <span className="font-bold">{formatPrice(totals.estimatedTax)}</span>
                </div>
                <div className="flex justify-between pt-2 border-t border-[#18181B]/15 text-[16px] font-extrabold">
                  <span>Total</span>
                  <span>{formatPrice(totals.grandTotal)}</span>
                </div>
              </div>

              {checkoutError && <p className="text-[12.5px] text-red-600">{checkoutError}</p>}

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3.5 rounded-full bg-[#5E2CED] text-white text-[14px] font-semibold border-[1.5px] border-[#18181B] inline-flex items-center justify-center gap-2 hover:-translate-y-0.5 transition-transform cursor-pointer disabled:opacity-60"
                style={{ boxShadow: '3px 4px 0px #18181B' }}
              >
                <span>
                  {submitting ? 'Placing order…' : `Pay ${formatPrice(totals.grandTotal)} & place order`}
                </span>
                <ArrowUpRight className="w-4 h-4" />
              </button>
            </div>

            <div className="bg-white rounded-[16px] border border-[#E5E1D8] p-5 space-y-1.5 text-[12.5px]">
              <div className="font-extrabold text-[14px]">A little patience. A lovely parcel.</div>
              <div className="text-[#52525B]">Free standard delivery</div>
              <div className="text-[#52525B]">Arrives in 3–5 business days</div>
              <div className="text-[#52525B]">Easy returns within 30 days</div>
            </div>

            <button
              type="button"
              onClick={() => navigateTo('bag')}
              className="inline-flex items-center gap-1.5 text-[13px] font-semibold text-[#5E2CED] hover:underline cursor-pointer"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Return to your bag</span>
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
