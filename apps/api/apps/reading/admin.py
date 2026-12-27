"""Read-only admin for reading progress and bookmarks."""

from django.contrib import admin

from apps.reading.models import Bookmark, ReadingProgress


@admin.register(ReadingProgress)
class ReadingProgressAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "book",
        "asset",
        "page",
        "progress_bps",
        "last_read_at",
    )
    list_filter = ("last_read_at",)
    search_fields = ("user__username", "user__email", "book__title")
    list_select_related = ("user", "book", "asset")
    readonly_fields = (
        "id",
        "user",
        "book",
        "asset",
        "locator",
        "progress_bps",
        "last_read_at",
        "created_at",
        "updated_at",
    )
    fields = readonly_fields

    @admin.display(description="Page")
    def page(self, obj):
        return (obj.locator or {}).get("page", "—")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ("user", "book", "asset", "label", "page", "created_at")
    search_fields = ("user__username", "user__email", "book__title", "label")
    list_select_related = ("user", "book", "asset")
    readonly_fields = (
        "id",
        "user",
        "book",
        "asset",
        "locator",
        "label",
        "created_at",
        "updated_at",
    )
    fields = readonly_fields

    @admin.display(description="Page")
    def page(self, obj):
        return (obj.locator or {}).get("page", "—")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
