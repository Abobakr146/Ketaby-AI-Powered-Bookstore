"""Admin AppConfig that installs KetabyAdminSite as the default admin.site."""

from django.contrib.admin.apps import AdminConfig


class KetabyAdminConfig(AdminConfig):
    default_site = 'apps.core.admin_site.KetabyAdminSite'
