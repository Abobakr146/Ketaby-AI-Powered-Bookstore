"""Catalog admin: inventory controls, bulk actions, and publication filters."""

from decimal import Decimal, InvalidOperation

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.template.defaultfilters import truncatechars
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import ngettext

from apps.catalog.enums import BookStatus
from apps.catalog.models import Author, Book, Category, DigitalAsset, Publisher
from apps.catalog.services import restock, set_price, set_status, set_stock
from apps.core.admin_utils import log_bulk_action

LOW_STOCK_THRESHOLD = 5


class LowStockFilter(admin.SimpleListFilter):
    title = "stock level"
    parameter_name = "stock_level"

    def lookups(self, request, model_admin):
        return (
            ("all_low", f"Low or out (≤{LOW_STOCK_THRESHOLD})"),
            ("out", "Out of stock (0)"),
            ("low", f"Low stock (1–{LOW_STOCK_THRESHOLD})"),
            ("in", f"In stock ({LOW_STOCK_THRESHOLD + 1}+)"),
        )

    def queryset(self, request, queryset):
        if self.value() == "all_low":
            return queryset.filter(stock__lte=LOW_STOCK_THRESHOLD)
        if self.value() == "out":
            return queryset.filter(stock=0)
        if self.value() == "low":
            return queryset.filter(stock__gte=1, stock__lte=LOW_STOCK_THRESHOLD)
        if self.value() == "in":
            return queryset.filter(stock__gte=LOW_STOCK_THRESHOLD + 1)
        return queryset


class MissingPriceFilter(admin.SimpleListFilter):
    title = "price"
    parameter_name = "price_state"

    def lookups(self, request, model_admin):
        return (
            ("missing", "Missing price"),
            ("priced", "Has price"),
        )

    def queryset(self, request, queryset):
        if self.value() == "missing":
            return queryset.filter(price__isnull=True)
        if self.value() == "priced":
            return queryset.filter(price__isnull=False)
        return queryset


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        "cover_thumb",
        "title",
        "slug",
        "status",
        "format",
        "price",
        "stock_badge",
        "category_names",
        "updated_at",
    )
    list_display_links = ("cover_thumb", "title")
    list_filter = (
        "status",
        "format",
        "language",
        "subscription_eligible",
        LowStockFilter,
        MissingPriceFilter,
    )
    search_fields = ("title", "isbn", "slug", "author__name", "publisher__name")
    list_select_related = ("publisher", "language")
    prepopulated_fields = {"slug": ("title",)}
    ordering = ("-updated_at",)
    actions = (
        "publish_books",
        "unpublish_books",
        "block_books",
        "mark_draft_books",
        "set_stock_action",
        "restock_action",
        "set_price_action",
    )

    @admin.display(description="Cover")
    def cover_thumb(self, obj):
        url = obj.cover_url
        if not url:
            return format_html('<span class="ketaby-thumb ketaby-thumb-empty">—</span>')
        return format_html(
            '<img src="{}" alt="" class="ketaby-thumb" loading="lazy">', url
        )

    @admin.display(description="Stock", ordering="stock")
    def stock_badge(self, obj):
        if obj.stock == 0:
            level, label = "out", "Out (0)"
        elif obj.stock <= LOW_STOCK_THRESHOLD:
            level, label = "low", f"Low ({obj.stock})"
        else:
            level, label = "ok", str(obj.stock)
        return format_html(
            '<span class="ketaby-stock ketaby-stock-{}">{}</span>', level, label
        )

    @admin.display(description="Categories")
    def category_names(self, obj):
        names = [category.name for category in obj.category.all()[:3]]
        return truncatechars(", ".join(names), 60) if names else "—"

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .prefetch_related("author", "category")
        )

    def get_search_results(self, request, queryset, search_term):
        queryset, use_distinct = super().get_search_results(
            request, queryset, search_term
        )
        if search_term:
            queryset = queryset.distinct()
        return queryset, use_distinct

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None:
            # Slugs key /book/<slug> URLs and Backblaze asset paths.
            fields.append("slug")
        if not (request.user and request.user.is_superuser):
            fields.extend(["meta_data", "drm_protected", "subscription_eligible"])
        return tuple(fields)

    def get_prepopulated_fields(self, request, obj=None):
        # The slug is editable (and auto-filled) only on the add form; it is
        # read-only on change forms, so it must not be listed there.
        if obj is not None:
            return {}
        return super().get_prepopulated_fields(request, obj)

    def save_model(self, request, obj, form, change):
        was_published = (
            Book.objects.filter(pk=obj.pk, status=BookStatus.PUBLISHED).exists()
            if change
            else False
        )
        if obj.status == BookStatus.PUBLISHED and not was_published:
            self._warn_if_incomplete(request, [obj])
        super().save_model(request, obj, form, change)

    def _warn_if_incomplete(self, request, books):
        broken = [
            book.title
            for book in books
            if book.price is None or book.stock == 0
        ]
        if broken:
            self.message_user(
                request,
                f"Published {len(broken)} book(s) with no price or no stock: "
                + ", ".join(broken[:5])
                + ("…" if len(broken) > 5 else "")
                + ". Checkout will reject them until fixed.",
                level=messages.WARNING,
            )

    def _log_action(self, request, queryset, label, details=""):
        log_bulk_action(request, Book, queryset, label, details)

    def _status_action(self, request, queryset, status, label):
        if not self.has_change_permission(request):
            raise PermissionDenied
        ids = list(queryset.values_list("pk", flat=True))
        count = set_status(ids, status)
        if status == BookStatus.PUBLISHED:
            self._warn_if_incomplete(request, list(queryset))
        self.message_user(
            request,
            ngettext(
                "%d book marked %s.", "%d books marked %s.", count
            )
            % (count, status),
            level=messages.SUCCESS,
        )
        self._log_action(request, queryset, label)

    @admin.action(description="Publish selected books")
    def publish_books(self, request, queryset):
        return self._status_action(request, queryset, BookStatus.PUBLISHED, "Publish")

    @admin.action(description="Unpublish selected books")
    def unpublish_books(self, request, queryset):
        return self._status_action(
            request, queryset, BookStatus.UNPUBLISHED, "Unpublish"
        )

    @admin.action(description="Block selected books")
    def block_books(self, request, queryset):
        return self._status_action(request, queryset, BookStatus.BLOCKED, "Block")

    @admin.action(description="Mark selected books as draft")
    def mark_draft_books(self, request, queryset):
        return self._status_action(request, queryset, BookStatus.DRAFT, "Mark draft")

    @admin.action(description="Set stock to N")
    def set_stock_action(self, request, queryset):
        return self._confirm_value(request, queryset, "set_stock", "Set stock to")

    @admin.action(description="Restock by N")
    def restock_action(self, request, queryset):
        return self._confirm_value(request, queryset, "restock", "Restock by")

    @admin.action(description="Set price")
    def set_price_action(self, request, queryset):
        return self._confirm_value(request, queryset, "set_price", "Set price to")

    def _confirm_value(self, request, queryset, operation, label):
        if not self.has_change_permission(request):
            raise PermissionDenied
        return render(
            request,
            "admin/catalog/book/bulk_confirm.html",
            {
                **self.admin_site.each_context(request),
                "title": f"{label} — confirmation",
                "operation": operation,
                "label": label,
                "books": list(queryset.order_by("title")[:25]),
                "total": queryset.count(),
                "remaining": max(0, queryset.count() - 25),
                "selected_ids": [str(pk) for pk in queryset.values_list("pk", flat=True)],
                "next_url": request.get_full_path(),
                "opts": self.model._meta,
            },
        )

    def get_urls(self):
        return [
            path(
                "bulk-value/",
                self.admin_site.admin_view(self.apply_bulk_value),
                name="catalog_book_bulk_value",
            ),
            *super().get_urls(),
        ]

    def apply_bulk_value(self, request):
        if not self.has_change_permission(request):
            raise PermissionDenied
        if request.method != "POST":
            return redirect(reverse("admin:catalog_book_changelist"))
        operation = request.POST.get("operation", "")
        raw_value = request.POST.get("value", "").strip()
        ids = request.POST.getlist("_selected_action")
        next_url = request.POST.get("next") or reverse("admin:catalog_book_changelist")

        try:
            if operation in ("set_stock", "restock"):
                value = int(raw_value)
                if value < 0:
                    raise ValidationError("Value cannot be negative.")
            elif operation == "set_price":
                value = Decimal(raw_value)
                if value < 0:
                    raise ValidationError("Value cannot be negative.")
            else:
                raise ValidationError("Unknown bulk operation.")
            queryset = Book.objects.filter(pk__in=ids)
            if operation == "set_stock":
                count = set_stock(ids, value)
                label = f"Set stock to {value}"
            elif operation == "restock":
                count = restock(ids, value)
                label = f"Restock by {value}"
            else:
                count = set_price(ids, value)
                label = f"Set price to {value}"
        except (InvalidOperation, ValueError, ValidationError) as exc:
            self.message_user(request, str(exc), level=messages.ERROR)
            return redirect(next_url)

        self.message_user(
            request,
            ngettext("%d book updated.", "%d books updated.", count) % count,
            level=messages.SUCCESS,
        )
        self._log_action(request, queryset, label)
        return redirect(next_url)


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "created_at")
    search_fields = ("name", "email")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent")
    list_filter = ("parent",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    list_display = ("name", "website_url", "created_at")
    search_fields = ("name",)


@admin.register(DigitalAsset)
class DigitalAssetAdmin(admin.ModelAdmin):
    """Read-only view of immutable digital files. Rows are created by importers."""

    list_display = (
        "book",
        "format",
        "version_label",
        "size_bytes",
        "is_active",
        "position",
        "created_at",
    )
    list_filter = ("format", "is_active", "created_at")
    search_fields = ("book__title", "file_name", "sha256", "version_label")
    list_select_related = ("book",)
    readonly_fields = (
        "id",
        "book",
        "format",
        "mime_type",
        "file_name",
        "size_bytes",
        "sha256",
        "version_label",
        "is_active",
        "position",
        "created_at",
        "storage_bucket",
        "storage_key",
    )

    def get_fields(self, request, obj=None):
        fields = [
            "id",
            "book",
            "format",
            "mime_type",
            "file_name",
            "size_bytes",
            "sha256",
            "version_label",
            "is_active",
            "position",
            "created_at",
        ]
        # Storage coordinates stay visible to superusers only.
        if request.user.is_superuser:
            fields += ["storage_bucket", "storage_key"]
        return fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
