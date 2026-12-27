"""Staff views for reader entitlements, with a superuser-only revoke action."""

from django.contrib import admin, messages
from django.utils.translation import ngettext

from apps.library.models import Entitlement, EntitlementAsset
from apps.library.services.entitlements import revoke_entitlement


class EntitlementAssetInline(admin.TabularInline):
    model = EntitlementAsset
    extra = 0
    can_delete = False
    readonly_fields = ("id", "asset", "book")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Entitlement)
class EntitlementAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "book",
        "status",
        "granted_at",
        "expires_at",
        "revoked_at",
        "revocation_reason",
    )
    list_filter = ("status", "scope", "created_at")
    search_fields = ("user__username", "user__email", "book__title")
    list_select_related = ("user", "book", "order_item")
    readonly_fields = (
        "id",
        "user",
        "scope",
        "book",
        "order_item",
        "status",
        "granted_at",
        "expires_at",
        "revoked_at",
        "revocation_reason",
        "created_at",
        "updated_at",
    )
    fields = readonly_fields
    inlines = [EntitlementAssetInline]
    actions = ("revoke_access",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    @admin.action(description="Revoke selected reader access", permissions=["revoke"])
    def revoke_access(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(request, "Only superusers can revoke access.", messages.ERROR)
            return
        count = 0
        for entitlement in queryset:
            if entitlement.status == Entitlement.Status.REVOKED:
                continue
            revoke_entitlement(
                entitlement, "Revoked by staff", actor=request.user, request=request
            )
            count += 1
        self.message_user(
            request,
            ngettext("%d entitlement revoked.", "%d entitlements revoked.", count)
            % count,
            level=messages.SUCCESS,
        )

    def has_revoke_permission(self, request):
        return bool(request.user and request.user.is_superuser)


@admin.register(EntitlementAsset)
class EntitlementAssetAdmin(admin.ModelAdmin):
    list_display = ("id", "entitlement", "asset", "book")
    list_select_related = ("entitlement", "asset", "book")
    readonly_fields = ("id", "entitlement", "asset", "book")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
