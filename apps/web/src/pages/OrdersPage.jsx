import { useEffect, useState } from 'react';
import { BookOpen, ChevronDown, ChevronUp, Package } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatPrice, formatDateLong } from '../lib/books.js';
import * as api from '../services/api.js';

// Order statuses arrive as GraphQL enum names (PLACED, PENDING, ...).
const STATUS_LABELS = {
  PENDING: 'Pending',
  PLACED: 'Placed',
  FULFILLED: 'Fulfilled',
  CANCELLED: 'Cancelled',
};

const STATUS_STYLES = {
  PENDING: 'bg-[#F3E9D2] text-[#8A6D1F] border-[#8A6D1F]/25',
  PLACED: 'bg-[#D5DED2] text-[#2F4A3C] border-[#2F4A3C]/25',
  FULFILLED: 'bg-[#DCE7F0] text-[#2C4A63] border-[#2C4A63]/25',
  CANCELLED: 'bg-[#F0DCD8] text-[#9B3B30] border-[#9B3B30]/25',
};

function statusBadge(status) {
  const label = STATUS_LABELS[status] || status;
  const styles = STATUS_STYLES[status] || 'bg-[#EDE5D6] text-[#5A5347] border-[#DBD1BF]';
  return (
    <span className={`px-2.5 py-1 rounded-[3px] border text-[11px] font-semibold uppercase tracking-[0.06em] ${styles}`}>
      {label}
    </span>
  );
}

export default function OrdersPage() {
  const { user, navigateTo, openReader } = useStore();
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    setLoading(true);
    setError('');
    api
      .fetchMyOrders()
      .then((list) => {
        if (!cancelled) setOrders(list);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Could not load your orders.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (!user) {
    return (
      <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16">
        <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-12 text-center space-y-4 max-w-[560px] mx-auto">
          <h1 className="font-serif text-[30px] font-semibold">Sign in to see your orders</h1>
          <p className="reading-text text-[17px] text-[#5A5347]">
            Your order history lives here once you&apos;re signed in.
          </p>
          <button
            type="button"
            onClick={() => navigateTo('signin')}
            className="px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer"
          >
            Sign in
          </button>
        </div>
      </section>
    );
  }

  const toggle = (id) => setExpandedId((prev) => (prev === id ? null : id));

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16 space-y-8">
      <div>
        <div className="eyebrow text-[#2F4A3C] mb-3">Everything you&apos;ve ordered</div>
        <h1 className="font-serif text-[40px] sm:text-[48px] font-semibold tracking-[-0.02em]">
          Your orders.
        </h1>
        <p className="reading-text text-[16.5px] text-[#5A5347] mt-2">
          Past purchases, totals, and the ebooks saved to your library.
        </p>
      </div>

      {loading ? (
        <p className="reading-text text-[16px] text-[#8A8072]">Loading your orders…</p>
      ) : error ? (
        <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-8 text-[15px] text-[#9B3B30]">
          {error}
        </div>
      ) : orders.length === 0 ? (
        <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-10 text-center space-y-3 max-w-[560px]">
          <Package className="w-8 h-8 mx-auto text-[#8A8072]" />
          <h2 className="font-serif text-[22px] font-semibold">No orders yet</h2>
          <p className="reading-text text-[15.5px] text-[#5A5347]">
            When you place an order it will appear here.
          </p>
          <button
            type="button"
            onClick={() => navigateTo('discover')}
            className="px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer"
          >
            Browse books
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => {
            const expanded = expandedId === order.id;
            // itemCount counts order lines; sum quantities for "N books".
            const copies = order.items.reduce((sum, i) => sum + i.quantity, 0);
            return (
              <article
                key={order.id}
                className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => toggle(order.id)}
                  className="w-full flex flex-wrap items-center justify-between gap-4 px-6 py-5 text-left hover:bg-[#F7F2E7] transition-colors cursor-pointer"
                  aria-expanded={expanded}
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-3">
                      <span className="font-serif text-[19px] font-semibold">
                        Order #{order.id}
                      </span>
                      {statusBadge(order.status)}
                    </div>
                    <div className="text-[12.5px] text-[#8A8072]">
                      {formatDateLong(order.createdAt)} · {copies}{' '}
                      {copies === 1 ? 'book' : 'books'}
                    </div>
                  </div>
                  <div className="flex items-center gap-4">
                    <span className="font-serif text-[20px] font-semibold text-[#2F4A3C]">
                      {formatPrice(order.totalPrice)}
                    </span>
                    {expanded ? (
                      <ChevronUp className="w-4 h-4 text-[#8A8072]" />
                    ) : (
                      <ChevronDown className="w-4 h-4 text-[#8A8072]" />
                    )}
                  </div>
                </button>

                {expanded && (
                  <div className="border-t border-[#DBD1BF] px-6 py-6 space-y-6">
                    <div className="space-y-3">
                      {order.items.map((item) => (
                        <div key={item.id} className="flex items-center gap-4">
                          {item.book?.coverUrl ? (
                            <img
                              src={item.book.coverUrl}
                              alt=""
                              className="w-12 h-16 object-cover rounded-[3px] border border-[#DBD1BF] shrink-0"
                            />
                          ) : (
                            <div className="w-12 h-16 rounded-[3px] bg-[#EDE5D6] border border-[#DBD1BF] shrink-0" />
                          )}
                          <div className="min-w-0 flex-1">
                            <button
                              type="button"
                              onClick={() => item.book && navigateTo('book', item.book.id)}
                              className="font-semibold text-[14.5px] text-[#2F4A3C] hover:underline cursor-pointer text-left"
                            >
                              {item.book?.title || 'Book'}
                            </button>
                            <div className="text-[12.5px] text-[#8A8072]">
                              {item.quantity} × {formatPrice(item.unitPrice)}
                            </div>
                          </div>
                          <div className="flex shrink-0 items-center gap-3">
                            {item.book?.readerAccess?.canRead ? (
                              <button
                                type="button"
                                onClick={() => openReader(item.book.id)}
                                className="inline-flex items-center gap-1.5 rounded-[3px] bg-[#D8BD8A] px-3 py-1.5 text-[11.5px] font-semibold uppercase tracking-[0.05em] text-[#1E2922] hover:bg-[#C9AB74] transition-colors cursor-pointer"
                              >
                                <BookOpen className="h-3.5 w-3.5" />
                                <span>
                                  {item.book.readerAccess.progressPage
                                    ? `Continue · p. ${item.book.readerAccess.progressPage}`
                                    : 'Read'}
                                </span>
                              </button>
                            ) : item.book?.readerAccess?.owned ? (
                              <button
                                type="button"
                                onClick={() => navigateTo('library')}
                                className="inline-flex items-center gap-1.5 rounded-[3px] border border-[#2F4A3C]/30 px-3 py-1.5 text-[11.5px] font-semibold uppercase tracking-[0.05em] text-[#2F4A3C] hover:bg-[#2F4A3C] hover:text-[#F5F0E6] transition-colors cursor-pointer"
                              >
                                <BookOpen className="h-3.5 w-3.5" />
                                <span>In library</span>
                              </button>
                            ) : null}
                            <div className="text-[14px] font-semibold">
                              {formatPrice(Number(item.unitPrice) * item.quantity)}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 pt-5 border-t border-[#DBD1BF] text-[13px]">
                      <div className="space-y-1.5">
                        <div className="eyebrow text-[10px] text-[#8A8072] mb-2">
                          {order.street || order.city || order.postalCode
                            ? 'Delivery address'
                            : 'Digital delivery'}
                        </div>
                        {order.street || order.city || order.postalCode ? (
                          <div className="text-[#3D372E] leading-relaxed">
                            {order.firstName} {order.lastName}
                            <br />
                            {order.street}
                            <br />
                            {order.city}
                            {order.state ? `, ${order.state}` : ''} {order.postalCode}
                            <br />
                            {order.country}
                            {order.phone && (
                              <>
                                <br />
                                {order.phone}
                              </>
                            )}
                          </div>
                        ) : (
                          <div className="text-[#3D372E] leading-relaxed">
                            {order.firstName} {order.lastName}
                            <br />
                            Saved to your Ketaby library
                            <br />
                            {order.email}
                          </div>
                        )}
                      </div>
                      <div className="space-y-1.5">
                        <div className="eyebrow text-[10px] text-[#8A8072] mb-2">Summary</div>
                        <div className="flex justify-between">
                          <span className="text-[#8A8072]">Subtotal</span>
                          <span>{formatPrice(order.subtotal)}</span>
                        </div>
                        {Number(order.discountTotal) > 0 && (
                          <div className="flex justify-between text-[#2F4A3C]">
                            <span>Discount</span>
                            <span>−{formatPrice(order.discountTotal)}</span>
                          </div>
                        )}
                        <div className="flex justify-between">
                          <span className="text-[#8A8072]">Tax</span>
                          <span>{formatPrice(order.taxTotal)}</span>
                        </div>
                        <div className="flex justify-between pt-2 border-t border-[#DBD1BF] font-semibold">
                          <span>Total</span>
                          <span>{formatPrice(order.totalPrice)}</span>
                        </div>
                        <div className="flex justify-between pt-1 text-[12px] text-[#8A8072]">
                          <span>Payment</span>
                          <span className="capitalize">{order.paymentMethod}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
