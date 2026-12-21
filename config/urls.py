from pathlib import Path
import re

from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe
from django.views.generic import TemplateView
from catalog import views as catalog_views

# Supreme Admin Dashboard Customization
admin.site.site_header = "Wellful Home Administration"
admin.site.site_title = "Wellful Home Admin Portal"
admin.site.index_title = "Wellful Home Management Dashboard"

ALLOWED_PUBLIC_MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


@require_safe
def serve_public_media(request, path):
    """
    Hardened production media server for Coolify deployments without a separate Nginx/S3 tier.
    - Blocks path traversal, backslashes, null bytes, and dotfiles.
    - Strictly serves safe raster image extensions (no SVG/HTML/script execution).
    """
    if not path or "\x00" in path or "\\" in path or path.startswith("/"):
        raise Http404("File not found.")

    parts = Path(path).parts
    if any(part.startswith(".") or part == ".." for part in parts):
        raise Http404("File not found.")

    media_root = Path(settings.MEDIA_ROOT).resolve()
    try:
        candidate = (media_root / path).resolve()
    except (OSError, ValueError):
        raise Http404("File not found.")

    if not candidate.is_relative_to(media_root) or not candidate.is_file():
        raise Http404("File not found.")

    content_type = ALLOWED_PUBLIC_MEDIA_TYPES.get(candidate.suffix.lower())
    if not content_type:
        raise Http404("File not found.")

    try:
        fh = candidate.open("rb")
    except OSError:
        raise Http404("File not found.")

    response = FileResponse(fh, content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "public, max-age=86400"
    return response


urlpatterns = [
    # PWA Service Worker & Web Manifest served at root scope
    path('sw.js', TemplateView.as_view(
        template_name='sw.js',
        content_type='application/javascript'
    ), name='service_worker'),
    path('manifest.json', TemplateView.as_view(
        template_name='manifest.json',
        content_type='application/manifest+json'
    ), name='web_manifest'),

    path('admin/', admin.site.urls),
    path('', catalog_views.home, name='home'),
    path('catalog/', include('catalog.urls')),
    path('accounts/', include('accounts.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    media_prefix = re.escape(settings.MEDIA_URL.strip("/") or "media")
    urlpatterns += [
        re_path(rf"^{media_prefix}/(?P<path>.+)$", serve_public_media),
    ]