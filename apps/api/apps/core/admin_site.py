"""Ketaby-branded Django AdminSite with an operations dashboard."""

from django.contrib import admin

from apps.core.admin_dashboard import get_dashboard_context, get_nav_counts

APP_ORDER = (
    "catalog",
    "orders",
    "reviews",
    "accounts",
    "core",
    "cart",
    "billing",
    "auth",
)


class KetabyAdminSite(admin.AdminSite):
    site_header = "Ketaby Administration"
    site_title = "Ketaby Admin"
    index_title = "Operations"
    index_template = "admin/index.html"
    login_template = "admin/login.html"

    def each_context(self, request):
        context = super().each_context(request)
        counts = getattr(request, "_ketaby_nav_counts", None)
        if counts is None:
            counts = get_nav_counts()
            request._ketaby_nav_counts = counts
        context.update(counts)
        return context

    def get_app_list(self, request, app_label=None):
        app_list = super().get_app_list(request, app_label)
        order = {name: pos for pos, name in enumerate(APP_ORDER)}
        app_list.sort(key=lambda app: order.get(app["app_label"], len(order)))
        counts = getattr(request, "_ketaby_nav_counts", None)
        if counts is None:
            counts = get_nav_counts()
            request._ketaby_nav_counts = counts
        for app in app_list:
            for model in app["models"]:
                if model["object_name"] == "Review":
                    model["badge_count"] = counts["pending_reviews"]
                elif model["object_name"] == "Book":
                    model["badge_count"] = counts["low_stock"]
        return app_list

    def index(self, request, extra_context=None):
        counts = get_nav_counts()
        request._ketaby_nav_counts = counts
        context = {**get_dashboard_context(request.user), **(extra_context or {})}
        return super().index(request, extra_context=context)
