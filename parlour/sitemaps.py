from django.contrib.sitemaps import Sitemap
from django.db import models
from django.utils import timezone

from .models import BlogPost, DynamicPage, PageSEO
from .seo_utils import ensure_seo_seed_data


class CorePageSitemap(Sitemap):
    """
    Includes indexable core public pages (/, /academy.html, /blog/) from PageSEO.
    Excludes any page marked with index_page=False (noindex).
    """
    protocol = 'https'

    def items(self):
        ensure_seo_seed_data()
        return PageSEO.objects.filter(index_page=True).order_by('id')

    def location(self, item):
        return item.page_path

    def lastmod(self, item):
        return item.updated_at

    def changefreq(self, item):
        return item.sitemap_changefreq or 'weekly'

    def priority(self, item):
        return item.sitemap_priority or 0.8


class BlogPostSitemap(Sitemap):
    """
    Includes all published (and due scheduled) blog posts where index_post=True.
    Automatically excludes draft, future scheduled, and noindex blog posts.
    """
    changefreq = 'weekly'
    priority = 0.8
    protocol = 'https'

    def items(self):
        ensure_seo_seed_data()
        now = timezone.now()
        return (
            BlogPost.objects.filter(index_post=True)
            .filter(
                models.Q(status='published', published_at__lte=now)
                | models.Q(status='scheduled', published_at__lte=now)
            )
            .order_by('-published_at')
        )

    def location(self, item):
        return item.get_absolute_url()

    def lastmod(self, item):
        return item.updated_at


class DynamicPageSitemap(Sitemap):
    """
    Includes all published dynamic pages (service pages, location pages, about pages, landing pages)
    where index_page=True. Excludes drafts and noindex pages.
    """
    changefreq = 'weekly'
    priority = 0.85
    protocol = 'https'

    def items(self):
        ensure_seo_seed_data()
        return DynamicPage.objects.filter(status='published', index_page=True).order_by('nav_order', '-updated_at')

    def location(self, item):
        return item.get_absolute_url()

    def lastmod(self, item):
        return item.updated_at


sitemaps_dict = {
    'pages': CorePageSitemap,
    'blog': BlogPostSitemap,
    'dynamic_pages': DynamicPageSitemap,
}
