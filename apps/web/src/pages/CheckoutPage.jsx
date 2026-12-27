import { useState } from 'react';
import { ArrowLeft, ArrowUpRight, Check, Lock } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice, isUuid } from '../lib/books.js';
import * as api from '../services/api.js';
import BookCover from '../components/BookCover.jsx';

const INPUT_CLASS =
  'w-full px-4 py-2.5 rounded-[4px] bg-[#FCFAF5] border border-[#26231D]/20 text-[14px] outline-none focus:border-[#2F4A3C] transition-colors';

const LABEL_CLASS = 'block text-[11px] font-semibold uppercase tracking-[0.06em] text-[#5A5347] mb-1.5';

export default function CheckoutPage() {
  const {
    bag,
    booksById,
    navigateTo,
    openReader,
    clearBag,
    totals,
    user,
    promoApplied,
    refreshBooks,
  } = useStore();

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
  const [placedReaderBookId, setPlacedReaderBookId] = useState(null);

  const visibleItems = bag.filter((item) => booksById[item.id]);
  const hasDigitalItem = visibleItems.some(
    (item) => booksById[item.id]?.readerAccess?.hasPdf
  );
  const needsReaderSignIn = !user && hasDigitalItem;

  const placeOrder = async (e) => {
    e.preventDefault();
    setCheckoutError('');
    if (needsReaderSignIn) {
      setCheckoutError('Sign in to purchase books with an in-browser PDF edition.');
      return;
    }
    setSubmitting(true);

    // Orders are placed through the backend `createOrder` mutation, which is
    // the authoritative check for stock, pricing, and the promo. Any failure
    // (out of stock, unreachable API, validation) is surfaced and the bag is
    // kept intact so the customer can correct and retry.
    const allApiBooks = visibleItems.length > 0 && visibleItems.every((i) => isUuid(i.id));
    if (!allApiBooks) {
      setSubmitting(false);
      setCheckoutError('Some items in your bag cannot be ordered online. Please remove them and try again.');
      return;
    }

    let placedOrder = null;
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
    } catch (err) {
      setSubmitting(false);
      setCheckoutError(err.message || 'We could not place your order. Please try again.');
      return;
    }

    setSubmitting(false);
    const readableItem = user
      ? visibleItems.find((item) => booksById[item.id]?.readerAccess?.hasPdf)
      : null;
    setPlacedReaderBookId(readableItem ? readableItem.id : null);
    clearBag();
    setOrderPlaced(true);
    setOrderNote(
      `Order #${placedOrder.id} confirmed — total ${formatPrice(placedOrder.totalPrice)}.`
    );
    // Refresh Book.readerAccess so returning to the book page (or opening the
    // reader right away) reflects the newly granted entitlement.
    refreshBooks().catch(() => {});
  };

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16 space-y-9">
      <div className="flex items-center gap-2 text-[12px] text-[#8A8072]">
        <button
          type="button"
          onClick={() => navigateTo('bag')}
          className="hover:text-[#2F4A3C] cursor-pointer"
        >
          Your bag
        </button>
        <span>›</span>
        <span className="text-[#26231D] font-semibold">Billing &amp; payment</span>
        <span>›</span>
        <span>A new chapter</span>
      </div>

      <div>
        <div className="eyebrow text-[#2F4A3C] mb-3">A few last details</div>
        <h1 className="font-serif text-[38px] sm:text-[46px] font-semibold tracking-[-0.02em]">
          Almost on your bookshelf.
        </h1>
        <p className="reading-text text-[17px] text-[#5A5347] mt-2">
          A few details, then we&apos;ll take it from here.
        </p>
      </div>

      {orderPlaced ? (
        <div
          className="bg-[#D5DED2] rounded-[6px] border border-[#2F4A3C]/20 p-10 text-center space-y-4 max-w-[620px]"
        >
          <div className="w-12 h-12 rounded-full bg-[#2F4A3C] text-[#F5F0E6] flex items-center justify-center mx-auto">
            <Check className="w-5 h-5" />
          </div>
          <h2 className="font-serif text-[32px] font-semibold">Your parcel is on its way.</h2>
          <p className="reading-text text-[17px] text-[#3D372E]">
            Thank you — your order is confirmed. Happy reading!
          </p>
          {orderNote && <p className="text-[12.5px] text-[#5A5347]">{orderNote}</p>}
          <div className="flex items-center justify-center gap-3 flex-wrap">
            {user && placedReaderBookId && (
              <button
                type="button"
                onClick={() => openReader(placedReaderBookId)}
                className="px-6 py-3 rounded-[3px] bg-[#D8BD8A] text-[#1E2922] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#C9AB74] transition-colors cursor-pointer"
              >
                Start reading
              </button>
            )}
            {user && (
              <button
                type="button"
                onClick={() => navigateTo('library')}
                className="px-6 py-3 rounded-[3px] border border-[#2F4A3C] text-[#2F4A3C] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#2F4A3C] hover:text-[#F5F0E6] transition-colors cursor-pointer"
              >
                View your library
              </button>
            )}
            {user && (
              <button
                type="button"
                onClick={() => navigateTo('orders')}
                className="px-6 py-3 rounded-[3px] border border-[#2F4A3C] text-[#2F4A3C] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#2F4A3C] hover:text-[#F5F0E6] transition-colors cursor-pointer"
              >
                View your orders
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setOrderPlaced(false);
                navigateTo('home');
              }}
              className="px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer"
            >
              Return home
            </button>
          </div>
        </div>
      ) : visibleItems.length === 0 ? (
        <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-10 text-center space-y-4 max-w-[560px]">
          <h2 className="font-serif text-[24px] font-semibold">Your bag is empty</h2>
          <p className="reading-text text-[16px] text-[#5A5347]">Add a book first, then come back to check out.</p>
          <button
            type="button"
            onClick={() => navigateTo('discover')}
            className="px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer"
          >
            Explore the shelves
          </button>
        </div>
      ) : (
        <form onSubmit={placeOrder} className="grid grid-cols-1 lg:grid-cols-12 gap-9 items-start">
          {needsReaderSignIn && (
            <div className="lg:col-span-12 flex flex-wrap items-center justify-between gap-4 rounded-[5px] border border-[#2F4A3C]/25 bg-[#D5DED2] px-5 py-4">
              <div>
                <div className="font-serif text-[18px] font-semibold text-[#243A2E]">
                  Sign in to unlock your digital edition
                </div>
                <p className="mt-0.5 text-[13px] text-[#3D372E]">
                  Your bag includes a book with an in-browser PDF. Sign in so the
                  purchase is saved to your reading account.
                </p>
              </div>
              <button
                type="button"
                onClick={() => navigateTo('signin')}
                className="px-5 py-2.5 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12px] font-semibold uppercase tracking-[0.07em] hover:bg-[#243A2E] transition-colors cursor-pointer"
              >
                Sign in
              </button>
            </div>
          )}
          <div className="lg:col-span-7 space-y-9">
            <div className="space-y-3">
              <h2 className="font-serif text-[21px] font-semibold flex items-baseline gap-2.5">
                <span className="text-[13px] font-sans italic text-[#B08A4F]">01</span>
                Your details
              </h2>
              <div>
                <label className={LABEL_CLASS}>Email address</label>
                <input
                  type="email"
                  required
                  value={checkoutEmail}
                  onChange={(e) => setCheckoutEmail(e.target.value)}
                  placeholder="you@example.com"
                  className={INPUT_CLASS}
                />
                <p className="text-[11.5px] text-[#8A8072] mt-1.5">
                  We&apos;ll send your order confirmation and delivery updates here.
                </p>
              </div>
            </div>

            <div className="space-y-4">
              <h2 className="font-serif text-[21px] font-semibold flex items-baseline gap-2.5">
                <span className="text-[13px] font-sans italic text-[#B08A4F]">02</span>
                Billing address
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className={LABEL_CLASS}>First name</label>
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
                  <label className={LABEL_CLASS}>Last name</label>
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
                <label className={LABEL_CLASS}>Street address</label>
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
                <label className={LABEL_CLASS}>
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
                  <label className={LABEL_CLASS}>City</label>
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
                  <label className={LABEL_CLASS}>ZIP / postal code</label>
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
                  <label className={LABEL_CLASS}>State / region</label>
                  <input
                    type="text"
                    value={stateRegion}
                    onChange={(e) => setStateRegion(e.target.value)}
                    placeholder="Select state"
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <label className={LABEL_CLASS}>Country</label>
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
                <label className={LABEL_CLASS}>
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
                className="w-full text-left bg-[#EDE5D6] rounded-[4px] px-4 py-3.5 border border-[#DBD1BF] hover:border-[#2F4A3C] transition-colors cursor-pointer"
              >
                <div className="text-[13px] font-semibold">
                  Delivery address is the same as billing address
                </div>
                <div className="text-[11px] text-[#5A5347] mt-0.5">
                  {sameAsBilling
                    ? 'Selected · Use a different delivery address ↗'
                    : 'Using a separate delivery address'}
                </div>
              </button>
            </div>

            <div className="space-y-4">
              <h2 className="font-serif text-[21px] font-semibold flex items-baseline gap-2.5">
                <span className="text-[13px] font-sans italic text-[#B08A4F]">03</span>
                Payment method
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setPaymentMethod('card')}
                  className={`p-4 rounded-[4px] text-left border cursor-pointer transition-colors ${
                    paymentMethod === 'card'
                      ? 'bg-[#EDE5D6] border-[#2F4A3C]'
                      : 'bg-[#FCFAF5] border-[#DBD1BF] hover:border-[#26231D]/40'
                  }`}
                >
                  <div className="text-[13.5px] font-semibold">Credit / debit card</div>
                  <div className="text-[11px] text-[#5A5347] mt-0.5">Selected · Visa, Mastercard, Amex</div>
                </button>
                <button
                  type="button"
                  onClick={() => setPaymentMethod('paypal')}
                  className={`p-4 rounded-[4px] text-left border cursor-pointer transition-colors ${
                    paymentMethod === 'paypal'
                      ? 'bg-[#EDE5D6] border-[#2F4A3C]'
                      : 'bg-[#FCFAF5] border-[#DBD1BF] hover:border-[#26231D]/40'
                  }`}
                >
                  <div className="text-[13.5px] font-semibold">PayPal</div>
                  <div className="text-[11px] text-[#5A5347] mt-0.5">Pay with your PayPal account</div>
                </button>
              </div>

              {paymentMethod === 'card' && (
                <div className="space-y-3">
                  <div>
                    <label className={LABEL_CLASS}>Name on card</label>
                    <input
                      type="text"
                      placeholder="Name as shown on your card"
                      className={INPUT_CLASS}
                    />
                  </div>
                  <div>
                    <label className={LABEL_CLASS}>Card number</label>
                    <input
                      type="text"
                      placeholder="1234 5678 9012 3456"
                      className={INPUT_CLASS}
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className={LABEL_CLASS}>Expiry date</label>
                      <input type="text" placeholder="MM / YY" className={INPUT_CLASS} />
                    </div>
                    <div>
                      <label className={LABEL_CLASS}>Security code</label>
                      <input type="text" placeholder="CVC" className={INPUT_CLASS} />
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px] text-[#8A8072]">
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
            <div className="bg-[#EDE5D6] rounded-[6px] p-7 space-y-5 border border-[#DBD1BF]">
              <h2 className="font-serif text-[23px] font-semibold">Your next great reads.</h2>
              <div className="space-y-3 divide-y divide-[#26231D]/10">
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
                          <div className="font-serif text-[15px] font-semibold">{book.title}</div>
                          <div className="text-[11.5px] text-[#5A5347]">
                            {book.format} · Qty {item.qty}
                          </div>
                        </div>
                      </div>
                      <div className="text-[13.5px] font-semibold">
                        {formatPrice((book.price || 0) * item.qty)}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="space-y-2.5 pt-4 border-t border-[#26231D]/15 text-[13.5px]">
                <div className="flex justify-between">
                  <span className="text-[#5A5347]">Subtotal</span>
                  <span className="font-semibold">{formatPrice(totals.subtotal)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#5A5347]">Standard delivery</span>
                  <span className="font-semibold text-[#3F6650]">Free</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#5A5347]">Estimated tax</span>
                  <span className="font-semibold">{formatPrice(totals.estimatedTax)}</span>
                </div>
                <div className="flex justify-between pt-3 border-t border-[#26231D]/15 items-baseline">
                  <span className="font-serif text-[18px] font-semibold">Total</span>
                  <span className="font-serif text-[23px] font-semibold">{formatPrice(totals.grandTotal)}</span>
                </div>
              </div>

              {checkoutError && <p className="text-[12.5px] text-[#9B3B30]">{checkoutError}</p>}

              <button
                type="submit"
                disabled={submitting || needsReaderSignIn}
                className="w-full py-3.5 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] inline-flex items-center justify-center gap-2 hover:bg-[#243A2E] transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
              >
                <span>
                  {needsReaderSignIn
                    ? 'Sign in to purchase'
                    : submitting
                      ? 'Placing order…'
                      : `Pay ${formatPrice(totals.grandTotal)} & place order`}
                </span>
                <ArrowUpRight className="w-4 h-4" />
              </button>
            </div>

            <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-5 space-y-1.5 text-[12.5px]">
              <div className="font-serif text-[16px] font-semibold">A little patience. A lovely parcel.</div>
              <div className="text-[#5A5347]">Free standard delivery</div>
              <div className="text-[#5A5347]">Arrives in 3–5 business days</div>
              <div className="text-[#5A5347]">Easy returns within 30 days</div>
            </div>

            <button
              type="button"
              onClick={() => navigateTo('bag')}
              className="inline-flex items-center gap-1.5 text-[12px] font-semibold uppercase tracking-[0.07em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[5px] hover:decoration-[#2F4A3C] cursor-pointer"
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
