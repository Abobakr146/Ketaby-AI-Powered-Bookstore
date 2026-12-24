"""Admin for orders: list/filter/search, with line items inline.

Status is the main field staff will touch (pending -> placed -> fulfilled /
cancelled); everything else is read-only history from checkout.
"""

from django.contrib import admin

from apps.orders.models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("book", "quantity", "unit_price")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "email", "status", "total_price", "item_count", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("id", "email", "first_name", "last_name", "street", "city", "phone")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    readonly_fields = (
        "user",
        "email",
        "first_name",
        "last_name",
        "street",
        "city",
        "state",
        "postal_code",
        "country",
        "phone",
        "payment_method",
        "subtotal",
        "discount_total",
        "tax_total",
        "total_price",
        "created_at",
        "updated_at",
    )
    inlines = [OrderItemInline]
    fieldsets = (
        (None, {"fields": ("status",)}),
        (
            "Customer",
            {"fields": ("user", "email", "first_name", "last_name", "phone")},
        ),
        (
            "Delivery address",
            {
                "fields": (
                    "street",
                    "city",
                    "state",
                    "postal_code",
                    "country",
                )
            },
        ),
        (
            "Amounts",
            {
                "fields": (
                    "payment_method",
                    "subtotal",
                    "discount_total",
                    "tax_total",
                    "total_price",
                )
            },
        ),
        ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("items")

    @admin.display(description="Items")
    def item_count(self, obj):
        return obj.items.count()
