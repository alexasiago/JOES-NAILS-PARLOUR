from .models import BusinessInfo, DynamicPage, GlobalTrackingCode
from .seo_utils import ensure_seo_seed_data


def seo_global_context(request):
    """
    Global context processor providing centralized BusinessInfo, GlobalTrackingCode,
    and published DynamicPages configured for the Navigation Menu and Footer.
    """
    try:
        ensure_seo_seed_data()
        business_info = BusinessInfo.objects.first()
        tracking = GlobalTrackingCode.objects.first()
        published_pages = DynamicPage.objects.filter(status='published')

        nav_dynamic_pages = list(
            published_pages.filter(show_in_nav=True).order_by('nav_order', 'title')
        )
        footer_quick_pages = list(
            published_pages.filter(show_in_footer=True, footer_column='quick_links').order_by('footer_order', 'title')
        )
        footer_academy_pages = list(
            published_pages.filter(show_in_footer=True, footer_column='academy').order_by('footer_order', 'title')
        )
        footer_service_pages = list(
            published_pages.filter(show_in_footer=True, footer_column='services').order_by('footer_order', 'title')
        )
    except Exception:
        business_info = None
        tracking = None
        nav_dynamic_pages = []
        footer_quick_pages = []
        footer_academy_pages = []
        footer_service_pages = []

    return {
        'business_info': business_info,
        'global_tracking': tracking if (tracking and tracking.is_enabled) else None,
        'nav_dynamic_pages': nav_dynamic_pages,
        'footer_quick_pages': footer_quick_pages,
        'footer_academy_pages': footer_academy_pages,
        'footer_service_pages': footer_service_pages,
    }
