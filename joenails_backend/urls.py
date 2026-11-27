from pathlib import Path
from django.conf import settings
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path, re_path
from django.views.static import serve

from parlour import seo_views
from parlour.image_utils import ensure_background_optimization_started
from parlour.sitemaps import sitemaps_dict


def serve_fast_static(request, path, document_root=None):
    """
    Serves static assets and uploaded images with aggressive browser caching
    and transparent real-time delivery of compressed .webp image files.
    """
    ensure_background_optimization_started()
    doc_root = Path(document_root or (settings.BASE_DIR / 'public'))
    clean_rel = path.lstrip('/')

    if clean_rel.startswith(('uploads/', 'assets/')) and clean_rel.lower().endswith(('.jpg', '.jpeg', '.png')):
        orig_file = doc_root / clean_rel
        webp_file = orig_file.with_suffix('.webp')
        if webp_file.exists() and webp_file.is_file():
            clean_rel = webp_file.relative_to(doc_root).as_posix()

    response = serve(request, clean_rel, document_root=doc_root)
    if clean_rel.startswith(('uploads/', 'assets/')):
        response['Cache-Control'] = 'public, max-age=31536000, immutable'
    elif clean_rel.startswith(('css/', 'js/')):
        response['Cache-Control'] = 'public, max-age=86400'
    return response


urlpatterns = [
    # Django Native Admin Portal
    path('django-admin/', admin.site.urls),

    # Dynamic XML Sitemap & Editable Robots.txt (Requirements 6 & 7.5)
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps_dict}, name='django.contrib.sitemaps.views.sitemap'),
    path('robots.txt', seo_views.robots_txt_view, name='robots_txt'),

    # Static Assets directly served from public/ directory with automatic image acceleration
    re_path(r'^(?P<path>(css|js|assets|uploads)/.*)$', serve_fast_static, {'document_root': settings.BASE_DIR / 'public'}),
    re_path(r'^(?P<path>manifest\.json|sw\.js|favicon\.ico|favicon\.png)$', serve_fast_static, {'document_root': settings.BASE_DIR / 'public'}),

    # Application, Blog, Dynamic Pages & API Routes
    path('', include('parlour.urls')),
]
