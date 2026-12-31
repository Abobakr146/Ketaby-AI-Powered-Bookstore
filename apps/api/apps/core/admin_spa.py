"""Serve the built React admin SPA shell for /admin/ and /admin/*."""

import json
from pathlib import Path

from django.conf import settings
from django.shortcuts import render
from django.templatetags.static import static

DEV_ADMIN_URL = "http://localhost:5175/admin/"


def _load_manifest():
    base = Path(settings.BASE_DIR) / "app" / "static" / "admin-app"
    for candidate in (base / ".vite" / "manifest.json", base / "manifest.json"):
        if candidate.exists():
            try:
                return json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return None
    return None


def _entry_from_manifest(manifest):
    if not isinstance(manifest, dict):
        return None
    entry = manifest.get("index.html")
    if isinstance(entry, dict) and entry.get("file"):
        return entry
    for item in manifest.values():
        if isinstance(item, dict) and item.get("isEntry") and item.get("file"):
            return item
    return None


def admin_spa(request):
    entry = _entry_from_manifest(_load_manifest())
    script_url = None
    style_urls = []
    if entry:
        script_url = static(f"admin-app/{entry['file']}")
        style_urls = [
            static(f"admin-app/{css_file}") for css_file in entry.get("css", [])
        ]
    return render(
        request,
        "admin_spa.html",
        {
            "assets_built": bool(script_url),
            "script_url": script_url,
            "style_urls": style_urls,
            "dev_admin_url": DEV_ADMIN_URL,
        },
    )
