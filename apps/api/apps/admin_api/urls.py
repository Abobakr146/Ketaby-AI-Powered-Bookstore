from django.urls import path

from .views import accounts, auth, catalog, dashboard, orders, reviews, taxonomy

urlpatterns = [
    path("auth/login/", auth.login_view, name="admin-api-login"),
    path("auth/logout/", auth.logout_view, name="admin-api-logout"),
    path("me/", auth.me_view, name="admin-api-me"),
    path("dashboard/", dashboard.dashboard_view, name="admin-api-dashboard"),
    # Catalog: books
    path("books/", catalog.books_collection, name="admin-api-books"),
    path("books/meta/", catalog.books_meta, name="admin-api-books-meta"),
    path("books/options/", catalog.books_options, name="admin-api-books-options"),
    path(
        "books/bulk-preview/",
        catalog.books_bulk_preview,
        name="admin-api-books-bulk-preview",
    ),
    path("books/bulk/", catalog.books_bulk, name="admin-api-books-bulk"),
    path("books/<uuid:pk>/", catalog.book_detail, name="admin-api-book-detail"),
    # Catalog: taxonomy
    path("authors/", taxonomy.authors_collection, name="admin-api-authors"),
    path("authors/<int:pk>/", taxonomy.author_detail, name="admin-api-author-detail"),
    path("categories/", taxonomy.categories_collection, name="admin-api-categories"),
    path(
        "categories/<int:pk>/",
        taxonomy.category_detail,
        name="admin-api-category-detail",
    ),
    path("publishers/", taxonomy.publishers_collection, name="admin-api-publishers"),
    path(
        "publishers/<uuid:pk>/",
        taxonomy.publisher_detail,
        name="admin-api-publisher-detail",
    ),
    # Orders
    path("orders/", orders.orders_collection, name="admin-api-orders"),
    path(
        "orders/bulk-transition/",
        orders.orders_bulk_transition,
        name="admin-api-orders-bulk-transition",
    ),
    path("orders/<int:pk>/", orders.order_detail, name="admin-api-order-detail"),
    path(
        "orders/<int:pk>/transition/",
        orders.order_transition,
        name="admin-api-order-transition",
    ),
    # Reviews
    path("reviews/", reviews.reviews_collection, name="admin-api-reviews"),
    path("reviews/bulk/", reviews.reviews_bulk, name="admin-api-reviews-bulk"),
    path("reviews/<int:pk>/", reviews.review_detail, name="admin-api-review-detail"),
    path(
        "reviews/<int:pk>/moderate/",
        reviews.review_moderate,
        name="admin-api-review-moderate",
    ),
    path(
        "helpful-votes/",
        reviews.helpful_votes_collection,
        name="admin-api-helpful-votes",
    ),
    # Accounts (superuser only)
    path("users/", accounts.users_collection, name="admin-api-users"),
    path("users/<uuid:pk>/", accounts.user_detail, name="admin-api-user-detail"),
    path("addresses/", accounts.addresses_collection, name="admin-api-addresses"),
    path(
        "addresses/<uuid:pk>/",
        accounts.address_detail,
        name="admin-api-address-detail",
    ),
]
