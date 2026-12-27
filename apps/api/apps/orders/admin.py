"""Admin for orders: fulfillment actions with stock restoration.

Status is the main field staff will touch (`pending -> placed -> fulfilled` /
`cancelled`); all other fields are read-only history from checkout.
"""

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.utils.translation import ngettext

from apps.orders.models import Order, OrderItem
from apps.orders.services import (
    ALLOWED_TRANSITIONS,
    InvalidOrderTransition,
    transition_order,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ("book", "quantity", "unit_price")

    def has_add_permission(self, request, obj=None):
        return False


class OrderStatusForm(forms.ModelForm):
    """Reject illegal status transitions with a form error before saving."""

    class Meta:
        model = Order
        fields = "__all__"

    def clean_status(self):
        target = self.cleaned_data["status"]
        if not self.instance.pk:
            return target
        current = (
            Order.objects.filter(pk=self.instance.pk)
            .values_list("status", flat=True)
            .first()
        )
        if current and target != current and target not in ALLOWED_TRANSITIONS.get(
            current, set()
        ):
            raise forms.ValidationError(
                f"Cannot change status from {current} to {target}."
            )
        return target


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderStatusForm
    list_display = ("id", "email", "status", "total_price", "item_count", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    list_select_related = ("user",)
    search_fields = ("id", "email", "first_name", "last_name", "street", "city", "phone")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    actions = ("mark_placed", "mark_fulfilled", "cancel_and_restock")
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
        return (
            super()
            .get_queryset(request)
            .select_related("user")
            .prefetch_related("items__book")
        )

    @admin.display(description="Items")
    def item_count(self, obj):
        return len(obj.items.all())

    def has_delete_permission(self, request, obj=None):
        return bool(request.user and request.user.is_superuser)

    def save_model(self, request, obj, form, change):
        if change and "status" in form.changed_data:
            # The change form's own log_change records this edit; avoid a duplicate.
            transition_order(obj, obj.status, request=request, log=False)
        else:
            super().save_model(request, obj, form, change)

    @admin.action(description="Mark selected orders as placed")
    def mark_placed(self, request, queryset):
        return self._transition_selected(request, queryset, Order.Status.PLACED)

    @admin.action(description="Mark selected orders as fulfilled")
    def mark_fulfilled(self, request, queryset):
        return self._transition_selected(request, queryset, Order.Status.FULFILLED)

    @admin.action(description="Cancel selected orders & restock")
    def cancel_and_restock(self, request, queryset):
        return self._transition_selected(
            request,
            queryset,
            Order.Status.CANCELLED,
            reason="Cancelled from admin; stock restored.",
        )

    def _transition_selected(self, request, queryset, target_status, *, reason=""):
        if not self.has_change_permission(request):
            raise PermissionDenied
        updated = 0
        errors = []
        for order in queryset.order_by("pk"):
            try:
                transition_order(order, target_status, request=request, reason=reason)
            except InvalidOrderTransition as exc:
                errors.append(str(exc))
            else:
                updated += 1
        if updated:
            self.message_user(
                request,
                ngettext(
                    "%d order moved to %s.",
                    "%d orders moved to %s.",
                    updated,
                )
                % (updated, target_status),
                level=messages.SUCCESS,
            )
        for error in errors:
            self.message_user(request, error, level=messages.ERROR)
