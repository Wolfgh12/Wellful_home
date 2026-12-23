from pathlib import Path
import re

from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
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
    ".mp4": "video/mp4",
}

RANGE_HEADER_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def _iter_file_range(file_path, start, length, chunk_size=65536):
    with file_path.open("rb") as fh:
        fh.seek(start)
        remaining = length
        while remaining > 0:
            data = fh.read(min(chunk_size, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data


@require_safe
def serve_public_media(request, path):
    """
    Hardened production media server for Coolify deployments without a separate Nginx/S3 tier.
    - Blocks path traversal, backslashes, null bytes, and dotfiles.
    - Strictly serves safe raster images and MP4 video (no SVG/HTML/script execution).
    - Supports HTTP 206 Partial Content byte-range requests for MP4 streaming and seeking.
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
        file_size = candidate.stat().st_size
    except OSError:
        raise Http404("File not found.")

    range_header = request.META.get("HTTP_RANGE", "").strip()
    if range_header:
        match = RANGE_HEADER_RE.match(range_header)
        if match and (match.group(1) or match.group(2)):
            start_str, end_str = match.group(1), match.group(2)
            if start_str == "":
                suffix_length = int(end_str)
                if suffix_length <= 0 or file_size == 0:
                    resp_416 = HttpResponse(status=416)
                    resp_416["Content-Range"] = f"bytes */{file_size}"
                    return resp_416
                start = max(0, file_size - suffix_length)
                end = file_size - 1
            else:
                start = int(start_str)
                end = int(end_str) if end_str else file_size - 1
                if start >= file_size or end < start:
                    resp_416 = HttpResponse(status=416)
                    resp_416["Content-Range"] = f"bytes */{file_size}"
                    return resp_416
                end = min(end, file_size - 1)

            length = end - start + 1
            response = StreamingHttpResponse(
                _iter_file_range(candidate, start, length),
                status=206,
                content_type=content_type,
            )
            response["Content-Length"] = str(length)
            response["Content-Range"] = f"bytes {start}-{end}/{file_size}"
            response["Accept-Ranges"] = "bytes"
            response["Content-Disposition"] = "inline"
            response["X-Content-Type-Options"] = "nosniff"
            response["Cache-Control"] = "public, max-age=86400"
            return response

    try:
        fh = candidate.open("rb")
    except OSError:
        raise Http404("File not found.")

    response = FileResponse(fh, content_type=content_type)
    response["Accept-Ranges"] = "bytes"
    response["Content-Disposition"] = "inline"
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