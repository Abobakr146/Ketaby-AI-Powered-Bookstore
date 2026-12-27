"""Query helpers for the `/admin/` operations dashboard."""

from datetime import timedelta
from decimal import Decimal

from django.db.models import Case, Count, DecimalField, F, Q, Sum, Value, When
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.enums import BookStatus
from apps.catalog.models import Book
from apps.core.models import NewsletterSubscriber
from apps.orders.models import Order
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review

LOW_STOCK_THRESHOLD = 5


def get_nav_counts():
    """Quick counts for admin navigation badges."""
    return {
        "pending_reviews": Review.objects.filter(status=ReviewStatus.PENDING).count(),
        "low_stock": Book.objects.filter(stock__lte=LOW_STOCK_THRESHOLD).count(),
    }


def get_dashboard_context(user):
    """Assemble KPIs, queues, and a 7-day order/revenue trend for the index."""
    now = timezone.now()
    today = now.date()
    week_start = today - timedelta(days=6)
    is_superuser = bool(user and user.is_superuser)

    book_stats = Book.objects.aggregate(
        published=Count("id", filter=Q(status=BookStatus.PUBLISHED)),
        low_stock=Count("id", filter=Q(stock__lte=LOW_STOCK_THRESHOLD)),
        out_of_stock=Count("id", filter=Q(stock=0)),
    )
    order_stats = Order.objects.aggregate(
        today=Count("id", filter=Q(created_at__date=today)),
        last_7_days=Count("id", filter=Q(created_at__date__gte=week_start)),
        gross_revenue=Sum(
            "total_price",
            filter=~Q(status=Order.Status.CANCELLED),
        ),
    )
    pending_reviews = Review.objects.filter(status=ReviewStatus.PENDING).count()
    subscribers = NewsletterSubscriber.objects.count()

    rows = (
        Order.objects.filter(created_at__date__gte=week_start)
        .values("created_at__date")
        .annotate(
            orders=Count("id"),
            revenue=Sum(
                Case(
                    When(~Q(status=Order.Status.CANCELLED), then=F("total_price")),
                    default=Value(0),
                    output_field=DecimalField(max_digits=12, decimal_places=2),
                )
            ),
        )
    )
    by_day = {row["created_at__date"]: row for row in rows}
    days = [week_start + timedelta(days=offset) for offset in range(7)]
    trend = [
        {
            "date": day,
            "orders": by_day.get(day, {}).get("orders", 0),
            "revenue": by_day.get(day, {}).get("revenue", Decimal("0.00")),
        }
        for day in days
    ]
    max_orders = max((bucket["orders"] for bucket in trend), default=0) or 1

    return {
        "kpis": {
            "published_books": book_stats["published"],
            "low_stock_books": book_stats["low_stock"],
            "out_of_stock_books": book_stats["out_of_stock"],
            "orders_today": order_stats["today"],
            "orders_7d": order_stats["last_7_days"],
            "pending_reviews": pending_reviews,
            "newsletter_subscribers": subscribers,
            # Sensitive operational totals are superuser-only.
            "gross_revenue": order_stats["gross_revenue"] or Decimal("0.00")
            if is_superuser
            else None,
            "user_count": User.objects.count() if is_superuser else None,
        },
        "show_revenue": is_superuser,
        "latest_orders": Order.objects.select_related("user").order_by("-created_at")[:10],
        "pending_review_list": Review.objects.select_related("book", "user")
        .filter(status=ReviewStatus.PENDING)
        .order_by("-created_at")[:10],
        "low_stock_list": Book.objects.filter(stock__lte=LOW_STOCK_THRESHOLD).order_by(
            "stock", "title"
        )[:10],
        "trend": trend,
        "trend_max": max_orders,
    }
