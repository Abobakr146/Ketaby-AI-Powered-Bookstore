from django.contrib import admin

from apps.catalog.models import Author, Book, Category, Publisher


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "status", "format", "price", "page_count")
    list_filter = ("status", "format", "language")
    search_fields = ("title", "isbn", "slug")
    prepopulated_fields = {"slug": ("title",)}


admin.site.register(Author)
admin.site.register(Category)
admin.site.register(Publisher)
