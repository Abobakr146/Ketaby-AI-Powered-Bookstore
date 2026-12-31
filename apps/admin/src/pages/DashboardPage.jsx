import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  BookOpen,
  Building2,
  FolderTree,
  MapPin,
  ShoppingCart,
  Star,
  ThumbsUp,
  UserRound,
  Users,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';
import { api } from '../lib/api.js';
import { useResource } from '../lib/hooks.js';
import {
  Card,
  ErrorBanner,
  LoadingBlock,
  PageHeader,
  StatusPill,
  StockBadge,
} from '../components/ui.jsx';
import { formatDate, formatMoney } from '../lib/format.js';

function shortDay(isoDate) {
  const date = new Date(`${isoDate}T00:00:00Z`);
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  }).format(date);
}

export default function DashboardPage() {
  const { can } = useAuth();
  const { data, loading, error, reload } = useResource(() => api.get('/dashboard/'), []);

  if (loading && !data) return <LoadingBlock label="Loading dashboard…" />;
  if (error && !data) {
    return (
      <div>
        <PageHeader eyebrow="Operations" title="Dashboard" />
        <ErrorBanner error={error} onRetry={reload} />
      </div>
    );
  }
  if (!data) return null;

  const { kpis, showRevenue, trend, latestOrders, pendingReviews, lowStock } = data;
  const cards = [
    { label: 'Published books', value: kpis.publishedBooks, tone: 'default' },
    { label: 'Low stock (≤5)', value: kpis.lowStockBooks, tone: 'warn' },
    { label: 'Out of stock', value: kpis.outOfStockBooks, tone: 'alert' },
    { label: 'Orders today', value: kpis.ordersToday, tone: 'default' },
    { label: 'Orders last 7 days', value: kpis.orders7d, tone: 'default' },
    { label: 'Pending reviews', value: kpis.pendingReviews, tone: 'warn' },
    { label: 'Newsletter subscribers', value: kpis.newsletterSubscribers, tone: 'default' },
  ];
  if (showRevenue) {
    cards.push(
      { label: 'Gross revenue (non-cancelled)', value: formatMoney(kpis.grossRevenue), tone: 'default' },
      { label: 'Users', value: kpis.userCount, tone: 'default' }
    );
  }

  const maxOrders = Math.max(1, ...trend.map((bucket) => bucket.orders));

  const manageLinks = [
    { to: '/orders', label: 'Orders', icon: ShoppingCart, show: can('orders', 'view') },
    { to: '/reviews', label: 'Reviews', icon: Star, show: can('reviews', 'view') },
    { to: '/books', label: 'Books', icon: BookOpen, show: can('books', 'view') },
    { to: '/authors', label: 'Authors', icon: Users, show: can('authors', 'view') },
    { to: '/categories', label: 'Categories', icon: FolderTree, show: can('categories', 'view') },
    { to: '/publishers', label: 'Publishers', icon: Building2, show: can('publishers', 'view') },
    { to: '/helpful-votes', label: 'Helpful votes', icon: ThumbsUp, show: can('helpfulVotes', 'view') },
    { to: '/users', label: 'Users', icon: UserRound, show: can('accounts') },
    { to: '/addresses', label: 'Addresses', icon: MapPin, show: can('accounts') },
  ].filter((item) => item.show);

  return (
    <div>
      <PageHeader
        eyebrow="Operations"
        title="Dashboard"
        description="A quick pulse on catalog health, orders, and reviews awaiting moderation."
      />

      <section aria-label="Key metrics" className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
        {cards.map((card) => (
          <div
            key={card.label}
            className={`rounded-md border border-line bg-surface px-4 py-3.5 shadow-soft ${
              card.tone === 'alert'
                ? 'border-t-[3px] border-t-oxblood'
                : card.tone === 'warn'
                  ? 'border-t-[3px] border-t-brass'
                  : 'border-t-[3px] border-t-forest'
            }`}
          >
            <div className="font-serif text-2xl font-semibold leading-tight">{card.value}</div>
            <div className="mt-1 text-[11px] font-medium uppercase tracking-[0.05em] text-ink-soft">
              {card.label}
            </div>
          </div>
        ))}
      </section>

      <Card className="mt-5">
        <div className="mb-4 flex items-baseline justify-between gap-4 border-b border-line pb-3">
          <h2 className="text-lg">7-day order trend</h2>
          <span className="text-xs text-ink-mute">Orders placed per day (UTC)</span>
        </div>
        <div
          className="flex h-44 items-end gap-2 sm:gap-4"
          role="img"
          aria-label="Orders per day over the last 7 days"
        >
          {trend.map((bucket) => {
            const height = Math.max(2, Math.round((bucket.orders / maxOrders) * 100));
            return (
              <div key={bucket.date} className="flex h-full flex-1 flex-col items-center gap-1">
                <div className="flex w-full flex-1 items-end justify-center border-b border-line">
                  <div
                    className="w-full max-w-[52px] border-t-[3px] border-t-brass bg-forest"
                    style={{ height: `${height}%` }}
                    title={`${bucket.orders} orders`}
                  />
                </div>
                <span className="text-xs font-semibold">{bucket.orders}</span>
                <span className="text-[11px] text-ink-soft">{shortDay(bucket.date)}</span>
                {showRevenue && (
                  <span className="text-[11px] text-ink-mute">{formatMoney(bucket.revenue)}</span>
                )}
              </div>
            );
          })}
        </div>
      </Card>

      <div className="mt-5 grid gap-4 lg:grid-cols-3">
        <Card>
          <div className="mb-3 flex items-center justify-between border-b border-line pb-2">
            <h2 className="text-lg">
              <Link to="/orders" className="hover:text-forest hover:underline">
                Latest orders
              </Link>
            </h2>
            <Link to="/orders" className="text-xs font-medium text-forest hover:underline">
              View all
            </Link>
          </div>
          {latestOrders.length === 0 ? (
            <p className="py-3 text-sm italic text-ink-mute">No orders yet.</p>
          ) : (
            <ul className="divide-y divide-line/70">
              {latestOrders.map((order) => (
                <li key={order.id} className="flex flex-col gap-1 py-2.5">
                  <Link
                    to={`/orders/${order.id}`}
                    className="text-sm font-medium text-forest hover:underline"
                  >
                    #{order.id} · {order.email}
                  </Link>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-ink-soft">
                    <StatusPill status={order.status} />
                    <span>{formatMoney(order.totalPrice)}</span>
                    <span>· {formatDate(order.createdAt)}</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card>
          <div className="mb-3 flex items-center justify-between border-b border-line pb-2">
            <h2 className="text-lg">
              <Link to="/reviews?status=pending" className="hover:text-forest hover:underline">
                Pending reviews
              </Link>
            </h2>
            <Link to="/reviews?status=pending" className="text-xs font-medium text-forest hover:underline">
              Moderate
            </Link>
          </div>
          {pendingReviews.length === 0 ? (
            <p className="py-3 text-sm italic text-ink-mute">Nothing awaiting moderation.</p>
          ) : (
            <ul className="divide-y divide-line/70">
              {pendingReviews.map((review) => (
                <li key={review.id} className="flex flex-col gap-1 py-2.5">
                  <Link
                    to={`/reviews/${review.id}`}
                    className="text-sm font-medium text-forest hover:underline"
                  >
                    {review.bookTitle}
                  </Link>
                  <div className="text-xs text-ink-soft">
                    {review.rating}★ · {review.username} · {formatDate(review.createdAt)}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card>
          <div className="mb-3 flex items-center justify-between border-b border-line pb-2">
            <h2 className="text-lg">
              <Link to="/books?stock_level=all_low" className="hover:text-forest hover:underline">
                Low stock books
              </Link>
            </h2>
            <Link to="/books?stock_level=all_low" className="text-xs font-medium text-forest hover:underline">
              Restock
            </Link>
          </div>
          {lowStock.length === 0 ? (
            <p className="py-3 text-sm italic text-ink-mute">All titles are well stocked.</p>
          ) : (
            <ul className="divide-y divide-line/70">
              {lowStock.map((book) => (
                <li key={book.id} className="flex items-center justify-between gap-3 py-2.5">
                  <Link
                    to={`/books/${book.id}`}
                    className="text-sm font-medium text-forest hover:underline"
                  >
                    {book.title}
                  </Link>
                  <div className="flex shrink-0 items-center gap-2">
                    <StockBadge stock={book.stock} />
                    <StatusPill status={book.status} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {manageLinks.length > 0 && (
        <Card className="mt-5">
          <h2 className="mb-3 border-b border-line pb-2 text-lg">Manage</h2>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
            {manageLinks.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className="flex items-center gap-2 rounded-[4px] border border-line bg-paper/60 px-3 py-2.5 text-sm font-medium text-ink hover:border-forest hover:text-forest"
                >
                  <Icon className="h-4 w-4 text-forest" aria-hidden="true" />
                  {item.label}
                </Link>
              );
            })}
          </div>
        </Card>
      )}

      {showRevenue && (
        <p className="mt-4 flex items-center gap-1.5 text-xs text-ink-mute">
          <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
          Revenue and user totals are visible to superusers only.
        </p>
      )}
    </div>
  );
}
