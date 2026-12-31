"""Operations dashboard JSON for the React admin."""

from django.http import JsonResponse
from django.views.decorators.http import require_GET

from apps.core.admin_dashboard import get_dashboard_context, get_nav_counts

from ..decorators import staff_api
from ..serializers import iso, money


@staff_api
@require_GET
def dashboard_view(request):
    ctx = get_dashboard_context(request.user)
    kpis = ctx["kpis"]
    show_revenue = bool(ctx["show_revenue"])
    counts = get_nav_counts()

    return JsonResponse(
        {
            "kpis": {
                "publishedBooks": kpis["published_books"],
                "lowStockBooks": kpis["low_stock_books"],
                "outOfStockBooks": kpis["out_of_stock_books"],
                "ordersToday": kpis["orders_today"],
                "orders7d": kpis["orders_7d"],
                "pendingReviews": kpis["pending_reviews"],
                "newsletterSubscribers": kpis["newsletter_subscribers"],
                "grossRevenue": (
                    money(kpis["gross_revenue"]) if show_revenue else None
                ),
                "userCount": kpis["user_count"] if show_revenue else None,
            },
            "showRevenue": show_revenue,
            "trend": [
                {
                    "date": bucket["date"].isoformat(),
                    "orders": bucket["orders"],
                    "revenue": (
                        money(bucket["revenue"]) if show_revenue else None
                    ),
                }
                for bucket in ctx["trend"]
            ],
            "latestOrders": [
                {
                    "id": order.pk,
                    "email": order.email,
                    "status": order.status,
                    "totalPrice": money(order.total_price),
                    "createdAt": iso(order.created_at),
                }
                for order in ctx["latest_orders"]
            ],
            "pendingReviews": [
                {
                    "id": review.pk,
                    "rating": review.rating,
                    "bookTitle": review.book.title,
                    "bookId": str(review.book_id),
                    "username": review.user.username,
                    "createdAt": iso(review.created_at),
                }
                for review in ctx["pending_review_list"]
            ],
            "lowStock": [
                {
                    "id": str(book.pk),
                    "title": book.title,
                    "stock": book.stock,
                    "status": book.status,
                }
                for book in ctx["low_stock_list"]
            ],
            "navCounts": {
                "pendingReviews": counts["pending_reviews"],
                "lowStock": counts["low_stock"],
            },
        }
    )
