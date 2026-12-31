"""Accounts admin: user/address PII is restricted to superusers."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.accounts.models import Address, User
from apps.core.admin_policy import accounts_allowed


def _superusers_only(self, request, obj=None):
    return accounts_allowed(request.user)


@admin.register(User)
class KetabyUserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "is_staff", "is_active")

    has_module_permission = _superusers_only
    has_view_permission = _superusers_only
    has_change_permission = _superusers_only
    has_delete_permission = _superusers_only
    has_add_permission = _superusers_only


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("user", "street", "city", "country")

    has_module_permission = _superusers_only
    has_view_permission = _superusers_only
    has_change_permission = _superusers_only
    has_delete_permission = _superusers_only
    has_add_permission = _superusers_only
