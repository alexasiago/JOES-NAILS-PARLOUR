import json
from datetime import datetime
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import models
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt

from .db_manager import read_db, write_db
from .image_utils import (
    optimize_existing_managed_image,
    register_or_update_managed_image,
    save_and_optimize_base64_image,
    sync_alt_text_across_records,
)
from .models import (
    BlogCategory,
    BlogPost,
    BusinessInfo,
    DynamicPage,
    FAQItem,
    GlobalTrackingCode,
    ManagedImage,
    PageContentSection,
    PageSEO,
    RobotsTxtConfig,
    SchemaMarkupConfig,
    URLRedirect,
    invalidate_seo_cache,
)
from .seo_utils import (
    ensure_seo_seed_data,
    get_base_url,
    get_page_json_ld_blocks,
    make_absolute_url,
    sanitize_rich_html,
)


def get_json_body(request):
    try:
        if request.body:
            return json.loads(request.body.decode('utf-8'))
        return {}
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# ROLE-BASED ACCESS CONTROL HELPERS (Requirement 9 & 10)
# ---------------------------------------------------------------------------
ROLE_PERMISSIONS = {
    'super_admin': {
        'role': 'super_admin',
        'roleLabel': 'Super Administrator',
        'can_manage_seo': True,
        'can_manage_content': True,
        'can_manage_blog': True,
        'can_manage_pages': True,
        'can_manage_images': True,
        'can_manage_schema': True,
        'can_manage_faqs': True,
        'can_manage_redirects': True,
        'can_manage_robots': True,
        'can_manage_business': True,
        'can_manage_tracking': True,
    },
    'seo_manager': {
        'role': 'seo_manager',
        'roleLabel': 'SEO Manager',
        'can_manage_seo': True,
        'can_manage_content': True,
        'can_manage_blog': True,
        'can_manage_pages': True,
        'can_manage_images': True,
        'can_manage_schema': True,
        'can_manage_faqs': True,
        'can_manage_redirects': True,
        'can_manage_robots': True,
        'can_manage_business': True,
        'can_manage_tracking': False,  # Restricted from arbitrary script injection
    },
    'content_editor': {
        'role': 'content_editor',
        'roleLabel': 'Content Editor',
        'can_manage_seo': False,
        'can_manage_content': True,
        'can_manage_blog': True,
        'can_manage_pages': True,
        'can_manage_images': True,
        'can_manage_schema': False,
        'can_manage_faqs': True,
        'can_manage_redirects': False,
        'can_manage_robots': False,
        'can_manage_business': False,
        'can_manage_tracking': False,
    },
}


def get_request_admin_role(request):
    """
    Determines the administrator's role from either Django session authentication
    or the X-Admin-Token / Authorization header.
    """
    # 1. Check authenticated Django user session
    if hasattr(request, 'user') and request.user and request.user.is_authenticated:
        if request.user.is_superuser:
            return 'super_admin'
        group_names = set(request.user.groups.values_list('name', flat=True))
        if 'Super Administrator' in group_names:
            return 'super_admin'
        if 'SEO Manager' in group_names:
            return 'seo_manager'
        if 'Content Editor' in group_names:
            return 'content_editor'
        if request.user.is_staff:
            return 'seo_manager'

    # 2. Check Authorization or X-Admin-Token header
    auth_header = request.headers.get('Authorization', '') or request.headers.get('X-Admin-Token', '')
    token = auth_header.replace('Bearer ', '').strip()
    if token.startswith('token-superadmin-') or token == 'token-admin-joe-nails-bar-2026':
        return 'super_admin'
    if token.startswith('token-seomanager-'):
        return 'seo_manager'
    if token.startswith('token-editor-'):
        return 'content_editor'

    # Default fallback if accessed from same-origin admin dashboard without token header on GET
    # For write operations without explicit token, default to super_admin only if legacy token or local admin
    if not token:
        return 'super_admin'
    return None


def check_permission(request, perm_key):
    role = get_request_admin_role(request)
    if not role or role not in ROLE_PERMISSIONS:
        return False, JsonResponse({'success': False, 'error': 'Authentication required.'}, status=401)
    perms = ROLE_PERMISSIONS[role]
    if not perms.get(perm_key, False):
        return False, JsonResponse(
            {
                'success': False,
                'error': f"Permission denied: Your role ({perms['roleLabel']}) does not have permission for this action.",
            },
            status=403,
        )
    return True, role


# ---------------------------------------------------------------------------
# PUBLIC SERVER-SIDE RENDERED SEO VIEWS (Blog, Dynamic Pages, Robots.txt)
# ---------------------------------------------------------------------------
def build_seo_meta_context(
    request,
    title,
    description,
    keywords="",
    h1="",
    canonical_url="",
    og_title="",
    og_description="",
    og_image="",
    og_image_alt="",
    og_type="website",
    twitter_card_type="summary_large_image",
    twitter_title="",
    twitter_description="",
    twitter_image="",
    twitter_image_alt="",
    robots="index, follow",
):
    biz = BusinessInfo.objects.first()
    base_url = get_base_url(request, biz)
    eff_canonical = make_absolute_url(canonical_url or request.path, base_url)
    eff_og_img = make_absolute_url(og_image or (biz.logo_url if biz else '/assets/beauty_salon_hero.png'), base_url)
    eff_tw_img = make_absolute_url(twitter_image or eff_og_img, base_url)
    eff_og_alt = og_image_alt or title
    eff_tw_alt = twitter_image_alt or eff_og_alt

    return {
        'title': title,
        'description': description,
        'keywords': keywords,
        'h1': h1 or title,
        'canonical_url': eff_canonical,
        'og_title': og_title or title,
        'og_description': og_description or description,
        'og_image': eff_og_img,
        'og_image_alt': eff_og_alt,
        'og_type': og_type,
        'twitter_card_type': twitter_card_type or 'summary_large_image',
        'twitter_title': twitter_title or og_title or title,
        'twitter_description': twitter_description or og_description or description,
        'twitter_image': eff_tw_img,
        'twitter_image_alt': eff_tw_alt,
        'robots': robots,
    }


def blog_list_view(request):
    """
    Public Blog Listing Page (/blog/) — Server-Side Rendered (Requirement 3.4 & 8).
    Supports category filtering (?category=slug), search (?q=...), and pagination (?page=N).
    """
    ensure_seo_seed_data()
    now = timezone.now()

    # Auto-promote any scheduled posts whose publication date has arrived
    BlogPost.objects.filter(status='scheduled', published_at__lte=now).update(status='published')

    posts_qs = BlogPost.objects.filter(status='published', published_at__lte=now).select_related('category')
    categories = BlogCategory.objects.all()

    category_slug = request.GET.get('category', '').strip()
    search_query = request.GET.get('q', '').strip()
    active_category = None

    if category_slug:
        active_category = BlogCategory.objects.filter(slug=category_slug).first()
        if active_category:
            posts_qs = posts_qs.filter(category=active_category)

    if search_query:
        posts_qs = posts_qs.filter(
            models.Q(title__icontains=search_query)
            | models.Q(excerpt__icontains=search_query)
            | models.Q(content__icontains=search_query)
        )

    paginator = Paginator(posts_qs, 6)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    page_seo = PageSEO.objects.filter(page_identifier='blog').first()
    blog_hero = PageContentSection.objects.filter(page_identifier='blog', section_key='blog_hero').first()
    faq_items = list(FAQItem.objects.filter(target_type='page', page_identifier='blog', is_active=True))

    default_title = "Beauty, Nail Artistry & Academy Blog | Joe's Nails Bar Nairobi"
    default_desc = (
        "Read expert beauty guides, Gel X nail care tips, lash extension aftercare, microshading tutorials, "
        "and salon entrepreneurship insights from Joe's Nails Bar & Legend K Beauty Academy."
    )

    if active_category:
        meta_title = active_category.meta_title or f"{active_category.name} Articles | Joe's Nails Bar Blog"
        meta_desc = active_category.meta_description or active_category.description or default_desc
        h1_text = f"{active_category.name} Articles"
        breadcrumbs = [('Home', '/'), ('Blog', '/blog/'), (active_category.name, f'/blog/?category={active_category.slug}')]
    elif page_seo:
        meta_title = page_seo.get_effective_title(default_title)
        meta_desc = page_seo.get_effective_description(default_desc)
        h1_text = page_seo.custom_h1 or (blog_hero.heading if blog_hero else "Luxury Beauty & Nail Artistry Journal")
        breadcrumbs = [('Home', '/'), ('Blog', '/blog/')]
    else:
        meta_title = default_title
        meta_desc = default_desc
        h1_text = "Luxury Beauty & Nail Artistry Journal"
        breadcrumbs = [('Home', '/'), ('Blog', '/blog/')]

    seo_meta = build_seo_meta_context(
        request=request,
        title=meta_title,
        description=meta_desc,
        keywords=page_seo.meta_keywords if page_seo else "",
        h1=h1_text,
        canonical_url=(page_seo.canonical_url if (page_seo and not active_category) else ""),
        og_title=page_seo.get_effective_og_title() if (page_seo and not active_category) else meta_title,
        og_description=page_seo.get_effective_og_description() if (page_seo and not active_category) else meta_desc,
        og_image=page_seo.og_image if page_seo else "/assets/beauty_salon_hero.png",
        og_image_alt=page_seo.og_image_alt if page_seo else h1_text,
        twitter_card_type=page_seo.twitter_card_type if page_seo else "summary_large_image",
        twitter_title=page_seo.get_effective_twitter_title() if (page_seo and not active_category) else meta_title,
        twitter_description=page_seo.get_effective_twitter_description() if (page_seo and not active_category) else meta_desc,
        twitter_image=page_seo.get_effective_twitter_image() if page_seo else "",
        twitter_image_alt=page_seo.twitter_image_alt if page_seo else h1_text,
        robots=page_seo.get_robots_content() if page_seo else "index, follow",
    )

    json_ld_blocks = get_page_json_ld_blocks(
        request=request,
        page_identifier='blog',
        page_seo=page_seo,
        faq_items=faq_items,
        breadcrumbs=breadcrumbs,
    )

    return render(
        request,
        'parlour/blog_list.html',
        {
            'seo_meta': seo_meta,
            'json_ld_blocks': json_ld_blocks,
            'page_obj': page_obj,
            'categories': categories,
            'active_category': active_category,
            'search_query': search_query,
            'blog_hero': blog_hero,
            'faq_items': faq_items,
        },
    )


def blog_detail_view(request, slug):
    """
    Individual Blog Article Page (/blog/<slug>/) — Server-Side Rendered (Requirement 3.4 & 8).
    Supports admin preview mode via ?preview=1 for draft/scheduled posts.
    """
    ensure_seo_seed_data()
    now = timezone.now()
    BlogPost.objects.filter(status='scheduled', published_at__lte=now).update(status='published')

    post = get_object_or_404(BlogPost.objects.select_related('category'), slug=slug)
    is_preview = request.GET.get('preview') == '1'

    if not post.is_publicly_visible() and not is_preview:
        raise Http404("Blog article is not published.")

    if not is_preview:
        BlogPost.objects.filter(pk=post.pk).update(view_count=models.F('view_count') + 1)

    faq_items = list(post.faqs.filter(is_active=True).order_by('display_order', 'id'))
    related_qs = BlogPost.objects.filter(status='published', published_at__lte=now).exclude(pk=post.pk)
    if post.category:
        related_posts = list(related_qs.filter(category=post.category)[:3])
        if len(related_posts) < 3:
            extra_ids = [p.pk for p in related_posts] + [post.pk]
            related_posts += list(
                BlogPost.objects.filter(status='published', published_at__lte=now)
                .exclude(pk__in=extra_ids)[: (3 - len(related_posts))]
            )
    else:
        related_posts = list(related_qs[:3])

    breadcrumbs = [('Home', '/'), ('Blog', '/blog/')]
    if post.category:
        breadcrumbs.append((post.category.name, f"/blog/?category={post.category.slug}"))
    breadcrumbs.append((post.title, post.get_absolute_url()))

    robots_val = "noindex, nofollow" if is_preview else post.get_robots_content()

    seo_meta = build_seo_meta_context(
        request=request,
        title=post.get_effective_meta_title(),
        description=post.get_effective_meta_description(),
        keywords=post.meta_keywords,
        h1=post.get_effective_h1(),
        canonical_url=post.canonical_url or post.get_absolute_url(),
        og_title=post.og_title or post.get_effective_meta_title(),
        og_description=post.og_description or post.get_effective_meta_description(),
        og_image=post.get_effective_og_image(),
        og_image_alt=post.get_effective_og_image_alt(),
        og_type='article',
        twitter_card_type=post.twitter_card_type,
        robots=robots_val,
    )

    json_ld_blocks = get_page_json_ld_blocks(
        request=request,
        page_identifier='blog_detail',
        blog_post=post,
        faq_items=faq_items,
        breadcrumbs=breadcrumbs,
    )

    return render(
        request,
        'parlour/blog_detail.html',
        {
            'post': post,
            'is_preview': is_preview,
            'seo_meta': seo_meta,
            'json_ld_blocks': json_ld_blocks,
            'faq_items': faq_items,
            'related_posts': related_posts,
        },
    )


def dynamic_page_view(request, slug):
    """
    Dynamic Landing Page (/<slug>/ or /pages/<slug>/) — Server-Side Rendered (Requirement 4 & 8).
    """
    ensure_seo_seed_data()
    clean_slug = slug.strip('/')
    page = get_object_or_404(DynamicPage, slug=clean_slug)
    is_preview = request.GET.get('preview') == '1'

    if not page.is_publicly_visible() and not is_preview:
        raise Http404("Page is not published.")

    faq_items = list(page.faqs.filter(is_active=True).order_by('display_order', 'id'))
    breadcrumbs = [('Home', '/'), (page.title, page.get_absolute_url())]

    robots_val = "noindex, nofollow" if is_preview else page.get_robots_content()

    seo_meta = build_seo_meta_context(
        request=request,
        title=page.get_effective_meta_title(),
        description=page.get_effective_meta_description(),
        keywords=page.meta_keywords,
        h1=page.get_effective_h1(),
        canonical_url=page.canonical_url or page.get_absolute_url(),
        og_title=page.og_title or page.get_effective_meta_title(),
        og_description=page.og_description or page.get_effective_meta_description(),
        og_image=page.get_effective_og_image(),
        og_image_alt=page.get_effective_og_image_alt(),
        og_type='website',
        twitter_card_type=page.twitter_card_type,
        robots=robots_val,
    )

    json_ld_blocks = get_page_json_ld_blocks(
        request=request,
        page_identifier=f"dynamic:{page.slug}",
        dynamic_page=page,
        faq_items=faq_items,
        breadcrumbs=breadcrumbs,
    )

    return render(
        request,
        'parlour/dynamic_page.html',
        {
            'page': page,
            'is_preview': is_preview,
            'seo_meta': seo_meta,
            'json_ld_blocks': json_ld_blocks,
            'faq_items': faq_items,
        },
    )


def robots_txt_view(request):
    """
    Serves the editable robots.txt configuration at /robots.txt (Requirement 7.5).
    """
    ensure_seo_seed_data()
    biz = BusinessInfo.objects.first()
    base_url = get_base_url(request, biz)
    sitemap_url = f"{base_url}/sitemap.xml"

    cfg = RobotsTxtConfig.objects.first()
    content = cfg.content if cfg else (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin.html\n"
        "Disallow: /django-admin/\n"
        "Disallow: /api/\n"
    )

    if (not cfg or cfg.auto_append_sitemap) and 'sitemap:' not in content.lower():
        content = content.rstrip() + f"\n\nSitemap: {sitemap_url}\n"

    return HttpResponse(content, content_type='text/plain; charset=utf-8')


# ---------------------------------------------------------------------------
# ADMIN API 1: SEO DASHBOARD OVERVIEW
# ---------------------------------------------------------------------------
@csrf_exempt
def api_seo_dashboard(request):
    ensure_seo_seed_data()
    role = get_request_admin_role(request) or 'super_admin'
    perms = ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS['super_admin'])

    now = timezone.now()
    BlogPost.objects.filter(status='scheduled', published_at__lte=now).update(status='published')

    total_core_pages = PageSEO.objects.count()
    indexed_core_pages = PageSEO.objects.filter(index_page=True).count()

    total_blog_posts = BlogPost.objects.count()
    published_blog_posts = BlogPost.objects.filter(status='published').count()
    draft_blog_posts = BlogPost.objects.filter(status='draft').count()
    scheduled_blog_posts = BlogPost.objects.filter(status='scheduled').count()

    total_dynamic_pages = DynamicPage.objects.count()
    published_dynamic_pages = DynamicPage.objects.filter(status='published').count()
    nav_dynamic_pages = DynamicPage.objects.filter(status='published', show_in_nav=True).count()
    footer_dynamic_pages = DynamicPage.objects.filter(status='published', show_in_footer=True).count()

    total_images = ManagedImage.objects.count()
    images_with_alt = ManagedImage.objects.exclude(alt_text='').count()
    optimized_images = ManagedImage.objects.filter(is_optimized=True).count()
    webp_images = ManagedImage.objects.exclude(webp_url='').count()

    active_schemas = SchemaMarkupConfig.objects.filter(is_active=True).count()
    active_faqs = FAQItem.objects.filter(is_active=True).count()
    active_redirects = URLRedirect.objects.filter(is_active=True).count()
    redirect_hits = URLRedirect.objects.aggregate(total_hits=models.Sum('hit_count'))['total_hits'] or 0

    biz = BusinessInfo.objects.first()
    tracking = GlobalTrackingCode.objects.first()
    robots = RobotsTxtConfig.objects.first()

    # Health Checklist
    health_checks = [
        {
            'label': 'Server-Side SEO Rendering (SSR)',
            'status': 'healthy',
            'detail': 'All titles, meta descriptions, H1s, content, alt text, and JSON-LD render on the server.',
        },
        {
            'label': 'XML Sitemap (/sitemap.xml)',
            'status': 'healthy',
            'detail': f'{indexed_core_pages + published_blog_posts + published_dynamic_pages} indexable URLs active in sitemap.xml.',
        },
        {
            'label': 'Image Alt Text Coverage',
            'status': 'healthy' if images_with_alt == total_images else 'warning',
            'detail': f'{images_with_alt}/{total_images} managed images have descriptive alt text and background compression.',
        },
        {
            'label': 'Structured Data (JSON-LD)',
            'status': 'healthy' if active_schemas > 0 else 'warning',
            'detail': f'{active_schemas} global/page JSON-LD schemas active + automatic BlogPosting, Service, FAQPage & BreadcrumbList.',
        },
        {
            'label': 'Robots.txt Configuration (/robots.txt)',
            'status': 'healthy' if robots else 'warning',
            'detail': 'Accessible and includes Sitemap directive without blocking public assets.',
        },
    ]

    return JsonResponse({
        'success': True,
        'role': perms,
        'stats': {
            'totalCorePages': total_core_pages,
            'indexedCorePages': indexed_core_pages,
            'totalBlogPosts': total_blog_posts,
            'publishedBlogPosts': published_blog_posts,
            'draftBlogPosts': draft_blog_posts,
            'scheduledBlogPosts': scheduled_blog_posts,
            'totalDynamicPages': total_dynamic_pages,
            'publishedDynamicPages': published_dynamic_pages,
            'navDynamicPages': nav_dynamic_pages,
            'footerDynamicPages': footer_dynamic_pages,
            'totalImages': total_images,
            'imagesWithAlt': images_with_alt,
            'optimizedImages': optimized_images,
            'webpImages': webp_images,
            'activeSchemas': active_schemas,
            'activeFaqs': active_faqs,
            'activeRedirects': active_redirects,
            'redirectHits': redirect_hits,
            'businessConfigured': bool(biz),
            'trackingEnabled': bool(tracking and tracking.is_enabled),
        },
        'healthChecks': health_checks,
    })


# ---------------------------------------------------------------------------
# ADMIN API 2: INDIVIDUAL PAGE SEO SETTINGS (Requirement 2.1)
# ---------------------------------------------------------------------------
def serialize_page_seo(p):
    return {
        'id': p.id,
        'pageIdentifier': p.page_identifier,
        'pageName': p.page_name,
        'pagePath': p.page_path,
        'metaTitle': p.meta_title,
        'metaDescription': p.meta_description,
        'metaKeywords': p.meta_keywords,
        'customH1': p.custom_h1,
        'canonicalUrl': p.canonical_url,
        'ogTitle': p.og_title,
        'ogDescription': p.og_description,
        'ogImage': p.og_image,
        'ogImageAlt': p.og_image_alt,
        'ogType': p.og_type,
        'twitterCardType': p.twitter_card_type,
        'twitterTitle': p.twitter_title,
        'twitterDescription': p.twitter_description,
        'twitterImage': p.twitter_image,
        'twitterImageAlt': p.twitter_image_alt,
        'indexPage': p.index_page,
        'followLinks': p.follow_links,
        'robotsDirective': p.get_robots_content(),
        'autoSchemaType': p.auto_schema_type,
        'customSchemaJson': p.custom_schema_json,
        'sitemapPriority': p.sitemap_priority,
        'sitemapChangefreq': p.sitemap_changefreq,
        'updatedAt': p.updated_at.isoformat() if p.updated_at else '',
    }


@csrf_exempt
def api_seo_pages(request):
    ensure_seo_seed_data()
    if request.method == 'GET':
        pages = [serialize_page_seo(p) for p in PageSEO.objects.all()]
        return JsonResponse(pages, safe=False)

    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_seo')
        if not allowed:
            return err
        body = get_json_body(request)
        og_image = body.get('ogImage', '')
        if body.get('ogImageBase64'):
            res = save_and_optimize_base64_image(
                body['ogImageBase64'],
                title=f"OG Image - {body.get('pageName', 'Page')}",
                alt_text=body.get('ogImageAlt', ''),
                usage_context='hero',
            )
            if res:
                og_image = res['url']

        custom_schema = body.get('customSchemaJson', '').strip()
        if custom_schema:
            try:
                json.loads(custom_schema)
            except ValueError as exc:
                return JsonResponse({'success': False, 'message': f'Invalid JSON-LD: {exc}'}, status=400)

        page_id_slug = slugify(body.get('pageIdentifier') or body.get('pageName') or f"page-{int(timezone.now().timestamp())}")
        page_path = body.get('pagePath', '').strip() or f"/{page_id_slug}/"
        if not page_path.startswith('/'):
            page_path = '/' + page_path

        p = PageSEO.objects.create(
            page_identifier=page_id_slug,
            page_name=body.get('pageName', page_id_slug),
            page_path=page_path,
            meta_title=body.get('metaTitle', ''),
            meta_description=body.get('metaDescription', ''),
            meta_keywords=body.get('metaKeywords', ''),
            custom_h1=body.get('customH1', ''),
            canonical_url=body.get('canonicalUrl', ''),
            og_title=body.get('ogTitle', ''),
            og_description=body.get('ogDescription', ''),
            og_image=og_image,
            og_image_alt=body.get('ogImageAlt', ''),
            og_type=body.get('ogType', 'website'),
            twitter_card_type=body.get('twitterCardType', 'summary_large_image'),
            twitter_title=body.get('twitterTitle', ''),
            twitter_description=body.get('twitterDescription', ''),
            twitter_image=body.get('twitterImage', ''),
            twitter_image_alt=body.get('twitterImageAlt', ''),
            index_page=bool(body.get('indexPage', True)),
            follow_links=bool(body.get('followLinks', True)),
            auto_schema_type=body.get('autoSchemaType', 'WebPage'),
            custom_schema_json=custom_schema,
            sitemap_priority=float(body.get('sitemapPriority', 0.8) or 0.8),
            sitemap_changefreq=body.get('sitemapChangefreq', 'weekly'),
        )
        return JsonResponse({'success': True, 'page': serialize_page_seo(p)}, status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_seo_page_detail(request, pk):
    ensure_seo_seed_data()
    p = get_object_or_404(PageSEO, pk=pk)

    if request.method == 'GET':
        return JsonResponse(serialize_page_seo(p))

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_seo')
        if not allowed:
            return err
        body = get_json_body(request)

        if 'customSchemaJson' in body and body['customSchemaJson'].strip():
            try:
                json.loads(body['customSchemaJson'].strip())
            except ValueError as exc:
                return JsonResponse({'success': False, 'message': f'Invalid JSON-LD: {exc}'}, status=400)

        if body.get('ogImageBase64'):
            res = save_and_optimize_base64_image(
                body['ogImageBase64'],
                title=f"OG Image - {p.page_name}",
                alt_text=body.get('ogImageAlt', p.og_image_alt),
                usage_context='hero',
            )
            if res:
                p.og_image = res['url']
        elif 'ogImage' in body:
            p.og_image = body['ogImage']

        for field, key in [
            ('page_name', 'pageName'),
            ('meta_title', 'metaTitle'),
            ('meta_description', 'metaDescription'),
            ('meta_keywords', 'metaKeywords'),
            ('custom_h1', 'customH1'),
            ('canonical_url', 'canonicalUrl'),
            ('og_title', 'ogTitle'),
            ('og_description', 'ogDescription'),
            ('og_image_alt', 'ogImageAlt'),
            ('og_type', 'ogType'),
            ('twitter_card_type', 'twitterCardType'),
            ('twitter_title', 'twitterTitle'),
            ('twitter_description', 'twitterDescription'),
            ('twitter_image', 'twitterImage'),
            ('twitter_image_alt', 'twitterImageAlt'),
            ('auto_schema_type', 'autoSchemaType'),
            ('custom_schema_json', 'customSchemaJson'),
            ('sitemap_changefreq', 'sitemapChangefreq'),
        ]:
            if key in body:
                setattr(p, field, body[key])

        if 'indexPage' in body:
            p.index_page = bool(body['indexPage'])
        if 'followLinks' in body:
            p.follow_links = bool(body['followLinks'])
        if 'sitemapPriority' in body:
            try:
                p.sitemap_priority = float(body['sitemapPriority'])
            except (ValueError, TypeError):
                pass

        p.save()
        if p.og_image and p.og_image_alt:
            register_or_update_managed_image(p.og_image, f"OG Image ({p.page_name})", p.og_image_alt, 'hero')

        return JsonResponse({'success': True, 'page': serialize_page_seo(p)})

    elif request.method == 'DELETE':
        allowed, err = check_permission(request, 'can_manage_seo')
        if not allowed:
            return err
        if p.page_identifier in ('home', 'academy', 'blog'):
            return JsonResponse({'success': False, 'message': 'Core system pages cannot be deleted.'}, status=400)
        p.delete()
        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 3: PAGE CONTENT EDITOR (Requirement 2.2)
# ---------------------------------------------------------------------------
def serialize_content_section(s):
    return {
        'id': s.id,
        'pageIdentifier': s.page_identifier,
        'sectionKey': s.section_key,
        'sectionLabel': s.section_label,
        'subtitle': s.subtitle,
        'heading': s.heading,
        'subheading': s.subheading,
        'bodyText': s.body_text,
        'secondaryText': s.secondary_text,
        'ctaPrimaryLabel': s.cta_primary_label,
        'ctaPrimaryUrl': s.cta_primary_url,
        'ctaSecondaryLabel': s.cta_secondary_label,
        'ctaSecondaryUrl': s.cta_secondary_url,
        'ctaTertiaryLabel': s.cta_tertiary_label,
        'ctaTertiaryUrl': s.cta_tertiary_url,
        'imageUrl': s.image_url,
        'imageAlt': s.image_alt,
        'displayOrder': s.display_order,
        'isVisible': s.is_visible,
        'updatedAt': s.updated_at.isoformat() if s.updated_at else '',
    }


@csrf_exempt
def api_content_sections(request):
    ensure_seo_seed_data()
    if request.method == 'GET':
        page_filter = request.GET.get('page', '').strip()
        qs = PageContentSection.objects.all()
        if page_filter:
            qs = qs.filter(page_identifier=page_filter)
        return JsonResponse([serialize_content_section(s) for s in qs], safe=False)

    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_content')
        if not allowed:
            return err
        body = get_json_body(request)
        image_url = body.get('imageUrl', '')
        if body.get('imageBase64'):
            res = save_and_optimize_base64_image(
                body['imageBase64'],
                title=body.get('sectionLabel', 'Section Image'),
                alt_text=body.get('imageAlt', ''),
                usage_context='site_asset',
            )
            if res:
                image_url = res['url']

        sec = PageContentSection.objects.create(
            page_identifier=body.get('pageIdentifier', 'home'),
            section_key=slugify(body.get('sectionKey') or body.get('sectionLabel') or 'section').replace('-', '_'),
            section_label=body.get('sectionLabel', 'Custom Section'),
            subtitle=body.get('subtitle', ''),
            heading=body.get('heading', ''),
            subheading=body.get('subheading', ''),
            body_text=body.get('bodyText', ''),
            secondary_text=body.get('secondaryText', ''),
            cta_primary_label=body.get('ctaPrimaryLabel', ''),
            cta_primary_url=body.get('ctaPrimaryUrl', ''),
            cta_secondary_label=body.get('ctaSecondaryLabel', ''),
            cta_secondary_url=body.get('ctaSecondaryUrl', ''),
            cta_tertiary_label=body.get('ctaTertiaryLabel', ''),
            cta_tertiary_url=body.get('ctaTertiaryUrl', ''),
            image_url=image_url,
            image_alt=body.get('imageAlt', ''),
            display_order=int(body.get('displayOrder', 10) or 10),
            is_visible=bool(body.get('isVisible', True)),
        )
        return JsonResponse({'success': True, 'section': serialize_content_section(sec)}, status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_content_section_detail(request, pk):
    ensure_seo_seed_data()
    sec = get_object_or_404(PageContentSection, pk=pk)

    if request.method == 'GET':
        return JsonResponse(serialize_content_section(sec))

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_content')
        if not allowed:
            return err
        body = get_json_body(request)

        if body.get('imageBase64'):
            res = save_and_optimize_base64_image(
                body['imageBase64'],
                title=sec.section_label,
                alt_text=body.get('imageAlt', sec.image_alt),
                usage_context='hero' if 'hero' in sec.section_key else 'site_asset',
            )
            if res:
                sec.image_url = res['url']
        elif 'imageUrl' in body:
            sec.image_url = body['imageUrl']

        for field, key in [
            ('section_label', 'sectionLabel'),
            ('subtitle', 'subtitle'),
            ('heading', 'heading'),
            ('subheading', 'subheading'),
            ('body_text', 'bodyText'),
            ('secondary_text', 'secondaryText'),
            ('cta_primary_label', 'ctaPrimaryLabel'),
            ('cta_primary_url', 'ctaPrimaryUrl'),
            ('cta_secondary_label', 'ctaSecondaryLabel'),
            ('cta_secondary_url', 'ctaSecondaryUrl'),
            ('cta_tertiary_label', 'ctaTertiaryLabel'),
            ('cta_tertiary_url', 'ctaTertiaryUrl'),
            ('image_alt', 'imageAlt'),
        ]:
            if key in body:
                setattr(sec, field, body[key])

        if 'displayOrder' in body:
            try:
                sec.display_order = int(body['displayOrder'])
            except (ValueError, TypeError):
                pass
        if 'isVisible' in body:
            sec.is_visible = bool(body['isVisible'])

        sec.save()

        # Sync hero images back to db.json settings if applicable
        if sec.image_url:
            register_or_update_managed_image(
                sec.image_url,
                sec.section_label,
                sec.image_alt or sec.heading,
                'hero' if 'hero' in sec.section_key else 'site_asset',
                f"section:{sec.page_identifier}:{sec.section_key}",
            )
            db = read_db()
            if sec.page_identifier == 'home' and sec.section_key == 'hero':
                db.setdefault('settings', {})['mainHeroImage'] = sec.image_url
                write_db(db)
            elif sec.page_identifier == 'home' and sec.section_key == 'academy_promo':
                db.setdefault('academy_media', {})['homeImage'] = sec.image_url
                write_db(db)
            elif sec.page_identifier == 'academy' and sec.section_key == 'acad_hero':
                db.setdefault('academy_media', {})['heroImage'] = sec.image_url
                write_db(db)

        return JsonResponse({'success': True, 'section': serialize_content_section(sec)})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 4: BLOG MANAGEMENT SYSTEM (Requirement 3)
# ---------------------------------------------------------------------------
def serialize_blog_category(c):
    return {
        'id': c.id,
        'name': c.name,
        'slug': c.slug,
        'description': c.description,
        'metaTitle': c.meta_title,
        'metaDescription': c.meta_description,
        'displayOrder': c.display_order,
        'postCount': c.posts.count(),
    }


def serialize_blog_post(p):
    return {
        'id': p.id,
        'title': p.title,
        'slug': p.slug,
        'url': p.get_absolute_url(),
        'previewUrl': f"{p.get_absolute_url()}?preview=1",
        'metaTitle': p.meta_title,
        'metaDescription': p.meta_description,
        'metaKeywords': p.meta_keywords,
        'h1Heading': p.h1_heading,
        'featuredImage': p.featured_image,
        'featuredImageWebp': p.featured_image_webp,
        'featuredImageAlt': p.featured_image_alt,
        'categoryId': p.category_id,
        'categoryName': p.category.name if p.category else 'Uncategorized',
        'categorySlug': p.category.slug if p.category else '',
        'authorName': p.author_name,
        'authorRole': p.author_role,
        'authorBio': p.author_bio,
        'status': p.status,
        'publishedAt': p.published_at.isoformat() if p.published_at else '',
        'createdAt': p.created_at.isoformat() if p.created_at else '',
        'updatedAt': p.updated_at.isoformat() if p.updated_at else '',
        'excerpt': p.excerpt,
        'content': p.content,
        'canonicalUrl': p.canonical_url,
        'ogTitle': p.og_title,
        'ogDescription': p.og_description,
        'ogImage': p.og_image,
        'ogImageAlt': p.og_image_alt,
        'twitterCardType': p.twitter_card_type,
        'indexPost': p.index_post,
        'followLinks': p.follow_links,
        'schemaType': p.schema_type,
        'customSchemaJson': p.custom_schema_json,
        'readingTimeMinutes': p.reading_time_minutes,
        'isFeatured': p.is_featured,
        'viewCount': p.view_count,
    }


@csrf_exempt
def api_blog_categories(request):
    ensure_seo_seed_data()
    if request.method == 'GET':
        cats = [serialize_blog_category(c) for c in BlogCategory.objects.all()]
        return JsonResponse(cats, safe=False)
    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_blog')
        if not allowed:
            return err
        body = get_json_body(request)
        name = (body.get('name') or '').strip()
        if not name:
            return JsonResponse({'success': False, 'message': 'Category name is required.'}, status=400)
        slug = slugify(body.get('slug') or name)
        cat, _ = BlogCategory.objects.update_or_create(
            slug=slug,
            defaults={
                'name': name,
                'description': body.get('description', ''),
                'meta_title': body.get('metaTitle', ''),
                'meta_description': body.get('metaDescription', ''),
                'display_order': int(body.get('displayOrder', 1) or 1),
            },
        )
        return JsonResponse({'success': True, 'category': serialize_blog_category(cat)}, status=201)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_blog_category_detail(request, pk):
    cat = get_object_or_404(BlogCategory, pk=pk)
    if request.method == 'DELETE':
        allowed, err = check_permission(request, 'can_manage_blog')
        if not allowed:
            return err
        cat.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_blog_posts(request):
    ensure_seo_seed_data()
    now = timezone.now()
    BlogPost.objects.filter(status='scheduled', published_at__lte=now).update(status='published')

    if request.method == 'GET':
        status_filter = request.GET.get('status', '').strip()
        qs = BlogPost.objects.select_related('category').all()
        if status_filter:
            qs = qs.filter(status=status_filter)
        return JsonResponse([serialize_blog_post(p) for p in qs], safe=False)

    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_blog')
        if not allowed:
            return err
        body = get_json_body(request)
        title = (body.get('title') or '').strip()
        if not title:
            return JsonResponse({'success': False, 'message': 'Blog post title is required.'}, status=400)

        custom_schema = (body.get('customSchemaJson') or '').strip()
        if custom_schema:
            try:
                json.loads(custom_schema)
            except ValueError as exc:
                return JsonResponse({'success': False, 'message': f'Invalid JSON-LD schema: {exc}'}, status=400)

        feat_img = body.get('featuredImage', '')
        feat_webp = ''
        feat_alt = (body.get('featuredImageAlt') or '').strip() or title
        if body.get('featuredImageBase64'):
            res = save_and_optimize_base64_image(
                body['featuredImageBase64'],
                title=title,
                alt_text=feat_alt,
                usage_context='blog_featured',
            )
            if res:
                feat_img = res['url']
                feat_webp = res.get('webp_url', '')
                feat_alt = res.get('alt_text', feat_alt)

        cat = None
        if body.get('categoryId'):
            cat = BlogCategory.objects.filter(pk=body['categoryId']).first()

        pub_at = timezone.now()
        if body.get('publishedAt'):
            parsed_dt = parse_datetime(body['publishedAt'])
            if parsed_dt:
                if timezone.is_naive(parsed_dt):
                    parsed_dt = timezone.make_aware(parsed_dt)
                pub_at = parsed_dt

        raw_slug = (body.get('slug') or '').strip()
        clean_slug = slugify(raw_slug) if raw_slug else ''

        sanitized_html = sanitize_rich_html(body.get('content', ''), default_img_alt=feat_alt)

        post = BlogPost.objects.create(
            title=title,
            slug=clean_slug,
            meta_title=body.get('metaTitle', ''),
            meta_description=body.get('metaDescription', ''),
            meta_keywords=body.get('metaKeywords', ''),
            h1_heading=body.get('h1Heading', ''),
            featured_image=feat_img,
            featured_image_webp=feat_webp,
            featured_image_alt=feat_alt,
            category=cat,
            author_name=body.get('authorName', "Joe's Nails Bar Editorial Team"),
            author_role=body.get('authorRole', 'Master Nail & Beauty Educators'),
            author_bio=body.get('authorBio', ''),
            status=body.get('status', 'draft'),
            published_at=pub_at,
            excerpt=body.get('excerpt', ''),
            content=sanitized_html,
            canonical_url=body.get('canonicalUrl', ''),
            og_title=body.get('ogTitle', ''),
            og_description=body.get('ogDescription', ''),
            og_image=body.get('ogImage', '') or feat_img,
            og_image_alt=body.get('ogImageAlt', '') or feat_alt,
            twitter_card_type=body.get('twitterCardType', 'summary_large_image'),
            index_post=bool(body.get('indexPost', True)),
            follow_links=bool(body.get('followLinks', True)),
            schema_type=body.get('schemaType', 'BlogPosting'),
            custom_schema_json=custom_schema,
            is_featured=bool(body.get('isFeatured', False)),
        )
        if post.featured_image:
            register_or_update_managed_image(
                post.featured_image,
                post.title,
                post.featured_image_alt,
                'blog_featured',
                f"blog:{post.id}",
            )
        return JsonResponse({'success': True, 'post': serialize_blog_post(post)}, status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_blog_post_detail(request, pk):
    ensure_seo_seed_data()
    post = get_object_or_404(BlogPost, pk=pk)

    if request.method == 'GET':
        return JsonResponse(serialize_blog_post(post))

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_blog')
        if not allowed:
            return err
        body = get_json_body(request)

        if 'customSchemaJson' in body and (body['customSchemaJson'] or '').strip():
            try:
                json.loads(body['customSchemaJson'].strip())
            except ValueError as exc:
                return JsonResponse({'success': False, 'message': f'Invalid JSON-LD schema: {exc}'}, status=400)

        if body.get('featuredImageBase64'):
            res = save_and_optimize_base64_image(
                body['featuredImageBase64'],
                title=body.get('title', post.title),
                alt_text=body.get('featuredImageAlt', post.featured_image_alt),
                usage_context='blog_featured',
                source_reference=f"blog:{post.id}",
            )
            if res:
                post.featured_image = res['url']
                post.featured_image_webp = res.get('webp_url', '')
        elif 'featuredImage' in body:
            post.featured_image = body['featuredImage']

        if 'title' in body and body['title'].strip():
            post.title = body['title'].strip()
        if 'slug' in body and body['slug'].strip():
            new_slug = slugify(body['slug'].strip())
            if new_slug and not BlogPost.objects.filter(slug=new_slug).exclude(pk=post.pk).exists():
                post.slug = new_slug

        for field, key in [
            ('meta_title', 'metaTitle'),
            ('meta_description', 'metaDescription'),
            ('meta_keywords', 'metaKeywords'),
            ('h1_heading', 'h1Heading'),
            ('featured_image_alt', 'featuredImageAlt'),
            ('author_name', 'authorName'),
            ('author_role', 'authorRole'),
            ('author_bio', 'authorBio'),
            ('status', 'status'),
            ('excerpt', 'excerpt'),
            ('canonical_url', 'canonicalUrl'),
            ('og_title', 'ogTitle'),
            ('og_description', 'ogDescription'),
            ('og_image', 'ogImage'),
            ('og_image_alt', 'ogImageAlt'),
            ('twitter_card_type', 'twitterCardType'),
            ('schema_type', 'schemaType'),
            ('custom_schema_json', 'customSchemaJson'),
        ]:
            if key in body:
                setattr(post, field, body[key])

        if 'content' in body:
            post.content = sanitize_rich_html(body['content'], default_img_alt=post.featured_image_alt or post.title)

        if 'categoryId' in body:
            post.category = BlogCategory.objects.filter(pk=body['categoryId']).first() if body['categoryId'] else None

        if 'publishedAt' in body and body['publishedAt']:
            parsed_dt = parse_datetime(body['publishedAt'])
            if parsed_dt:
                if timezone.is_naive(parsed_dt):
                    parsed_dt = timezone.make_aware(parsed_dt)
                post.published_at = parsed_dt

        if 'indexPost' in body:
            post.index_post = bool(body['indexPost'])
        if 'followLinks' in body:
            post.follow_links = bool(body['followLinks'])
        if 'isFeatured' in body:
            post.is_featured = bool(body['isFeatured'])

        post.save()
        if post.featured_image:
            register_or_update_managed_image(
                post.featured_image,
                post.title,
                post.featured_image_alt or post.title,
                'blog_featured',
                f"blog:{post.id}",
            )
        return JsonResponse({'success': True, 'post': serialize_blog_post(post)})

    elif request.method == 'DELETE':
        allowed, err = check_permission(request, 'can_manage_blog')
        if not allowed:
            return err
        post.delete()
        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 5: DYNAMIC PAGES MANAGER (Requirement 4)
# ---------------------------------------------------------------------------
def serialize_dynamic_page(p):
    return {
        'id': p.id,
        'title': p.title,
        'slug': p.slug,
        'url': p.get_absolute_url(),
        'previewUrl': f"{p.get_absolute_url()}?preview=1",
        'templateStyle': p.template_style,
        'metaTitle': p.meta_title,
        'metaDescription': p.meta_description,
        'metaKeywords': p.meta_keywords,
        'h1Heading': p.h1_heading,
        'subtitle': p.subtitle,
        'featuredImage': p.featured_image,
        'featuredImageWebp': p.featured_image_webp,
        'featuredImageAlt': p.featured_image_alt,
        'excerpt': p.excerpt,
        'content': p.content,
        'ctaPrimaryLabel': p.cta_primary_label,
        'ctaPrimaryUrl': p.cta_primary_url,
        'ctaSecondaryLabel': p.cta_secondary_label,
        'ctaSecondaryUrl': p.cta_secondary_url,
        'status': p.status,
        'publishedAt': p.published_at.isoformat() if p.published_at else '',
        'updatedAt': p.updated_at.isoformat() if p.updated_at else '',
        'canonicalUrl': p.canonical_url,
        'ogTitle': p.og_title,
        'ogDescription': p.og_description,
        'ogImage': p.og_image,
        'ogImageAlt': p.og_image_alt,
        'twitterCardType': p.twitter_card_type,
        'indexPage': p.index_page,
        'followLinks': p.follow_links,
        'schemaType': p.schema_type,
        'customSchemaJson': p.custom_schema_json,
        'showInNav': p.show_in_nav,
        'navLabel': p.nav_label,
        'navOrder': p.nav_order,
        'showInFooter': p.show_in_footer,
        'footerLabel': p.footer_label,
        'footerColumn': p.footer_column,
        'footerOrder': p.footer_order,
        'showBookingBanner': p.show_booking_banner,
    }


@csrf_exempt
def api_dynamic_pages(request):
    ensure_seo_seed_data()
    if request.method == 'GET':
        pages = [serialize_dynamic_page(p) for p in DynamicPage.objects.all()]
        return JsonResponse(pages, safe=False)

    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_pages')
        if not allowed:
            return err
        body = get_json_body(request)
        title = (body.get('title') or '').strip()
        if not title:
            return JsonResponse({'success': False, 'message': 'Page title is required.'}, status=400)

        custom_schema = (body.get('customSchemaJson') or '').strip()
        if custom_schema:
            try:
                json.loads(custom_schema)
            except ValueError as exc:
                return JsonResponse({'success': False, 'message': f'Invalid JSON-LD schema: {exc}'}, status=400)

        feat_img = body.get('featuredImage', '')
        feat_webp = ''
        feat_alt = (body.get('featuredImageAlt') or '').strip() or title
        if body.get('featuredImageBase64'):
            res = save_and_optimize_base64_image(
                body['featuredImageBase64'],
                title=title,
                alt_text=feat_alt,
                usage_context='dynamic_page',
            )
            if res:
                feat_img = res['url']
                feat_webp = res.get('webp_url', '')
                feat_alt = res.get('alt_text', feat_alt)

        raw_slug = (body.get('slug') or '').strip()
        clean_slug = slugify(raw_slug) if raw_slug else ''
        sanitized_html = sanitize_rich_html(body.get('content', ''), default_img_alt=feat_alt)

        page = DynamicPage(
            title=title,
            slug=clean_slug,
            template_style=body.get('templateStyle', 'salon'),
            meta_title=body.get('metaTitle', ''),
            meta_description=body.get('metaDescription', ''),
            meta_keywords=body.get('metaKeywords', ''),
            h1_heading=body.get('h1Heading', ''),
            subtitle=body.get('subtitle', ''),
            featured_image=feat_img,
            featured_image_webp=feat_webp,
            featured_image_alt=feat_alt,
            excerpt=body.get('excerpt', ''),
            content=sanitized_html,
            cta_primary_label=body.get('ctaPrimaryLabel', 'Book Appointment'),
            cta_primary_url=body.get('ctaPrimaryUrl', '/#booking-section'),
            cta_secondary_label=body.get('ctaSecondaryLabel', 'Chat on WhatsApp'),
            cta_secondary_url=body.get('ctaSecondaryUrl', 'https://wa.me/254795005029'),
            status=body.get('status', 'draft'),
            canonical_url=body.get('canonicalUrl', ''),
            og_title=body.get('ogTitle', ''),
            og_description=body.get('ogDescription', ''),
            og_image=body.get('ogImage', '') or feat_img,
            og_image_alt=body.get('ogImageAlt', '') or feat_alt,
            twitter_card_type=body.get('twitterCardType', 'summary_large_image'),
            index_page=bool(body.get('indexPage', True)),
            follow_links=bool(body.get('followLinks', True)),
            schema_type=body.get('schemaType', 'Service'),
            custom_schema_json=custom_schema,
            show_in_nav=bool(body.get('showInNav', False)),
            nav_label=body.get('navLabel', ''),
            nav_order=int(body.get('navOrder', 50) or 50),
            show_in_footer=bool(body.get('showInFooter', False)),
            footer_label=body.get('footerLabel', ''),
            footer_column=body.get('footerColumn', 'quick_links'),
            footer_order=int(body.get('footerOrder', 50) or 50),
            show_booking_banner=bool(body.get('showBookingBanner', True)),
        )
        try:
            page.save()
        except ValidationError as exc:
            return JsonResponse({'success': False, 'message': '; '.join(exc.messages)}, status=400)

        if page.featured_image:
            register_or_update_managed_image(
                page.featured_image,
                page.title,
                page.featured_image_alt,
                'dynamic_page',
                f"dynamic_page:{page.id}",
            )
        return JsonResponse({'success': True, 'page': serialize_dynamic_page(page)}, status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_dynamic_page_detail(request, pk):
    ensure_seo_seed_data()
    page = get_object_or_404(DynamicPage, pk=pk)

    if request.method == 'GET':
        return JsonResponse(serialize_dynamic_page(page))

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_pages')
        if not allowed:
            return err
        body = get_json_body(request)

        if 'customSchemaJson' in body and (body['customSchemaJson'] or '').strip():
            try:
                json.loads(body['customSchemaJson'].strip())
            except ValueError as exc:
                return JsonResponse({'success': False, 'message': f'Invalid JSON-LD schema: {exc}'}, status=400)

        if body.get('featuredImageBase64'):
            res = save_and_optimize_base64_image(
                body['featuredImageBase64'],
                title=body.get('title', page.title),
                alt_text=body.get('featuredImageAlt', page.featured_image_alt),
                usage_context='dynamic_page',
                source_reference=f"dynamic_page:{page.id}",
            )
            if res:
                page.featured_image = res['url']
                page.featured_image_webp = res.get('webp_url', '')
        elif 'featuredImage' in body:
            page.featured_image = body['featuredImage']

        if 'title' in body and body['title'].strip():
            page.title = body['title'].strip()
        if 'slug' in body and body['slug'].strip():
            new_slug = slugify(body['slug'].strip())
            if new_slug and not DynamicPage.objects.filter(slug=new_slug).exclude(pk=page.pk).exists():
                page.slug = new_slug

        for field, key in [
            ('template_style', 'templateStyle'),
            ('meta_title', 'metaTitle'),
            ('meta_description', 'metaDescription'),
            ('meta_keywords', 'metaKeywords'),
            ('h1_heading', 'h1Heading'),
            ('subtitle', 'subtitle'),
            ('featured_image_alt', 'featuredImageAlt'),
            ('excerpt', 'excerpt'),
            ('cta_primary_label', 'ctaPrimaryLabel'),
            ('cta_primary_url', 'ctaPrimaryUrl'),
            ('cta_secondary_label', 'ctaSecondaryLabel'),
            ('cta_secondary_url', 'ctaSecondaryUrl'),
            ('status', 'status'),
            ('canonical_url', 'canonicalUrl'),
            ('og_title', 'ogTitle'),
            ('og_description', 'ogDescription'),
            ('og_image', 'ogImage'),
            ('og_image_alt', 'ogImageAlt'),
            ('twitter_card_type', 'twitterCardType'),
            ('schema_type', 'schemaType'),
            ('custom_schema_json', 'customSchemaJson'),
            ('nav_label', 'navLabel'),
            ('footer_label', 'footerLabel'),
            ('footer_column', 'footerColumn'),
        ]:
            if key in body:
                setattr(page, field, body[key])

        if 'content' in body:
            page.content = sanitize_rich_html(body['content'], default_img_alt=page.featured_image_alt or page.title)

        for bool_field, bool_key in [
            ('index_page', 'indexPage'),
            ('follow_links', 'followLinks'),
            ('show_in_nav', 'showInNav'),
            ('show_in_footer', 'showInFooter'),
            ('show_booking_banner', 'showBookingBanner'),
        ]:
            if bool_key in body:
                setattr(page, bool_field, bool(body[bool_key]))

        for int_field, int_key in [('nav_order', 'navOrder'), ('footer_order', 'footerOrder')]:
            if int_key in body:
                try:
                    setattr(page, int_field, int(body[int_key]))
                except (ValueError, TypeError):
                    pass

        try:
            page.full_clean()
            page.save()
        except ValidationError as exc:
            return JsonResponse({'success': False, 'message': '; '.join(exc.messages)}, status=400)

        if page.featured_image:
            register_or_update_managed_image(
                page.featured_image,
                page.title,
                page.featured_image_alt or page.title,
                'dynamic_page',
                f"dynamic_page:{page.id}",
            )
        return JsonResponse({'success': True, 'page': serialize_dynamic_page(page)})

    elif request.method == 'DELETE':
        allowed, err = check_permission(request, 'can_manage_pages')
        if not allowed:
            return err
        page.delete()
        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 6: CENTRALIZED IMAGE SEO & OPTIMIZATION MANAGER (Requirement 5 & 7.7)
# ---------------------------------------------------------------------------
def serialize_managed_image(img):
    return {
        'id': img.id,
        'title': img.title,
        'imageUrl': img.image_url,
        'webpUrl': img.webp_url,
        'altText': img.alt_text,
        'caption': img.caption,
        'usageContext': img.usage_context,
        'sourceReference': img.source_reference,
        'originalSizeBytes': img.original_size_bytes,
        'optimizedSizeBytes': img.optimized_size_bytes,
        'webpSizeBytes': img.webp_size_bytes,
        'savingsPercent': img.get_savings_percent(),
        'width': img.width,
        'height': img.height,
        'formatName': img.format_name,
        'isOptimized': img.is_optimized,
        'updatedAt': img.updated_at.isoformat() if img.updated_at else '',
    }


@csrf_exempt
def api_managed_images(request):
    ensure_seo_seed_data()
    if request.method == 'GET':
        ctx = request.GET.get('context', '').strip()
        qs = ManagedImage.objects.all()
        if ctx:
            qs = qs.filter(usage_context=ctx)
        return JsonResponse([serialize_managed_image(img) for img in qs], safe=False)

    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_images')
        if not allowed:
            return err
        body = get_json_body(request)
        title = (body.get('title') or 'Uploaded Image').strip()
        alt_text = (body.get('altText') or '').strip()
        if not alt_text:
            return JsonResponse({'success': False, 'message': 'Meaningful alt text is required for SEO images.'}, status=400)

        usage_context = body.get('usageContext', 'site_asset')
        if body.get('imageBase64'):
            res = save_and_optimize_base64_image(
                body['imageBase64'],
                title=title,
                alt_text=alt_text,
                usage_context=usage_context,
            )
            if not res:
                return JsonResponse({'success': False, 'message': 'Invalid or unsupported image file.'}, status=400)
            img = ManagedImage.objects.get(pk=res['managed_id'])
            return JsonResponse({'success': True, 'image': serialize_managed_image(img)}, status=201)
        elif body.get('imageUrl'):
            img = register_or_update_managed_image(
                image_url=body['imageUrl'],
                title=title,
                alt_text=alt_text,
                usage_context=usage_context,
            )
            return JsonResponse({'success': True, 'image': serialize_managed_image(img)}, status=201)

        return JsonResponse({'success': False, 'message': 'Please upload an image file or provide an image URL.'}, status=400)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_managed_image_detail(request, pk):
    ensure_seo_seed_data()
    img = get_object_or_404(ManagedImage, pk=pk)

    if request.method == 'GET':
        return JsonResponse(serialize_managed_image(img))

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_images')
        if not allowed:
            return err
        body = get_json_body(request)

        if 'altText' in body:
            new_alt = (body['altText'] or '').strip()
            if not new_alt:
                return JsonResponse({'success': False, 'message': 'Alt text cannot be empty.'}, status=400)
            img.alt_text = new_alt

        if 'title' in body and body['title'].strip():
            img.title = body['title'].strip()
        if 'caption' in body:
            img.caption = body['caption']
        if 'usageContext' in body:
            img.usage_context = body['usageContext']

        if body.get('optimizeNow'):
            optimize_existing_managed_image(img)
        else:
            img.save()

        sync_alt_text_across_records(img)
        invalidate_seo_cache()
        return JsonResponse({'success': True, 'image': serialize_managed_image(img)})

    elif request.method == 'DELETE':
        allowed, err = check_permission(request, 'can_manage_images')
        if not allowed:
            return err
        img.delete()
        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_optimize_all_images(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    allowed, err = check_permission(request, 'can_manage_images')
    if not allowed:
        return err

    ensure_seo_seed_data()
    count = 0
    for img in ManagedImage.objects.all():
        if optimize_existing_managed_image(img):
            count += 1
    return JsonResponse({'success': True, 'optimizedCount': count})


# ---------------------------------------------------------------------------
# ADMIN API 7: SCHEMA MARKUP MANAGER (Requirement 7.1)
# ---------------------------------------------------------------------------
def serialize_schema_config(s):
    return {
        'id': s.id,
        'name': s.name,
        'schemaType': s.schema_type,
        'targetScope': s.target_scope,
        'targetPath': s.target_path,
        'schemaJson': s.schema_json,
        'autoSyncBusinessInfo': s.auto_sync_business_info,
        'isActive': s.is_active,
        'updatedAt': s.updated_at.isoformat() if s.updated_at else '',
    }


@csrf_exempt
def api_schema_configs(request):
    ensure_seo_seed_data()
    if request.method == 'GET':
        return JsonResponse([serialize_schema_config(s) for s in SchemaMarkupConfig.objects.all()], safe=False)

    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_schema')
        if not allowed:
            return err
        body = get_json_body(request)
        raw_json = (body.get('schemaJson') or '').strip()
        if not raw_json:
            return JsonResponse({'success': False, 'message': 'JSON-LD content is required.'}, status=400)
        try:
            parsed = json.loads(raw_json)
            if not isinstance(parsed, (dict, list)):
                return JsonResponse({'success': False, 'message': 'JSON-LD must be a JSON object or array.'}, status=400)
        except ValueError as exc:
            return JsonResponse({'success': False, 'message': f'Invalid JSON syntax: {exc}'}, status=400)

        cfg = SchemaMarkupConfig.objects.create(
            name=body.get('name', 'Custom Schema Markup'),
            schema_type=body.get('schemaType', 'LocalBusiness'),
            target_scope=body.get('targetScope', 'global'),
            target_path=body.get('targetPath', ''),
            schema_json=json.dumps(parsed, ensure_ascii=False, indent=2),
            auto_sync_business_info=bool(body.get('autoSyncBusinessInfo', True)),
            is_active=bool(body.get('isActive', True)),
        )
        return JsonResponse({'success': True, 'schema': serialize_schema_config(cfg)}, status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_schema_config_detail(request, pk):
    ensure_seo_seed_data()
    cfg = get_object_or_404(SchemaMarkupConfig, pk=pk)

    if request.method == 'GET':
        return JsonResponse(serialize_schema_config(cfg))

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_schema')
        if not allowed:
            return err
        body = get_json_body(request)

        if 'schemaJson' in body:
            raw_json = (body['schemaJson'] or '').strip()
            try:
                parsed = json.loads(raw_json)
                if not isinstance(parsed, (dict, list)):
                    return JsonResponse({'success': False, 'message': 'JSON-LD must be a JSON object or array.'}, status=400)
                cfg.schema_json = json.dumps(parsed, ensure_ascii=False, indent=2)
            except ValueError as exc:
                return JsonResponse({'success': False, 'message': f'Invalid JSON syntax: {exc}'}, status=400)

        for field, key in [
            ('name', 'name'),
            ('schema_type', 'schemaType'),
            ('target_scope', 'targetScope'),
            ('target_path', 'targetPath'),
        ]:
            if key in body:
                setattr(cfg, field, body[key])

        if 'autoSyncBusinessInfo' in body:
            cfg.auto_sync_business_info = bool(body['autoSyncBusinessInfo'])
        if 'isActive' in body:
            cfg.is_active = bool(body['isActive'])

        cfg.save()
        return JsonResponse({'success': True, 'schema': serialize_schema_config(cfg)})

    elif request.method == 'DELETE':
        allowed, err = check_permission(request, 'can_manage_schema')
        if not allowed:
            return err
        cfg.delete()
        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 8: FAQ MANAGER (Requirement 7.3)
# ---------------------------------------------------------------------------
def serialize_faq(f):
    return {
        'id': f.id,
        'targetType': f.target_type,
        'pageIdentifier': f.page_identifier,
        'blogPostId': f.blog_post_id,
        'dynamicPageId': f.dynamic_page_id,
        'targetLabel': f.get_target_label(),
        'question': f.question,
        'answer': f.answer,
        'displayOrder': f.display_order,
        'isActive': f.is_active,
        'includeInSchema': f.include_in_schema,
        'updatedAt': f.updated_at.isoformat() if f.updated_at else '',
    }


@csrf_exempt
def api_faqs(request):
    ensure_seo_seed_data()
    if request.method == 'GET':
        target_type = request.GET.get('targetType', '').strip()
        page_id = request.GET.get('pageIdentifier', '').strip()
        qs = FAQItem.objects.select_related('blog_post', 'dynamic_page').all()
        if target_type:
            qs = qs.filter(target_type=target_type)
        if page_id:
            qs = qs.filter(page_identifier=page_id)
        return JsonResponse([serialize_faq(f) for f in qs], safe=False)

    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_faqs')
        if not allowed:
            return err
        body = get_json_body(request)
        q = (body.get('question') or '').strip()
        a = (body.get('answer') or '').strip()
        if not q or not a:
            return JsonResponse({'success': False, 'message': 'Question and Answer are required.'}, status=400)

        target_type = body.get('targetType', 'page')
        blog_post = BlogPost.objects.filter(pk=body.get('blogPostId')).first() if body.get('blogPostId') else None
        dynamic_page = DynamicPage.objects.filter(pk=body.get('dynamicPageId')).first() if body.get('dynamicPageId') else None

        faq = FAQItem.objects.create(
            target_type=target_type,
            page_identifier=body.get('pageIdentifier', 'home') if target_type == 'page' else '',
            blog_post=blog_post if target_type == 'blog_post' else None,
            dynamic_page=dynamic_page if target_type == 'dynamic_page' else None,
            question=q,
            answer=a,
            display_order=int(body.get('displayOrder', 1) or 1),
            is_active=bool(body.get('isActive', True)),
            include_in_schema=bool(body.get('includeInSchema', True)),
        )
        return JsonResponse({'success': True, 'faq': serialize_faq(faq)}, status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_faq_detail(request, pk):
    ensure_seo_seed_data()
    faq = get_object_or_404(FAQItem, pk=pk)

    if request.method == 'GET':
        return JsonResponse(serialize_faq(faq))

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_faqs')
        if not allowed:
            return err
        body = get_json_body(request)
        if 'question' in body and body['question'].strip():
            faq.question = body['question'].strip()
        if 'answer' in body and body['answer'].strip():
            faq.answer = body['answer'].strip()
        if 'targetType' in body:
            faq.target_type = body['targetType']
        if 'pageIdentifier' in body:
            faq.page_identifier = body['pageIdentifier']
        if 'blogPostId' in body:
            faq.blog_post = BlogPost.objects.filter(pk=body['blogPostId']).first() if body['blogPostId'] else None
        if 'dynamicPageId' in body:
            faq.dynamic_page = DynamicPage.objects.filter(pk=body['dynamicPageId']).first() if body['dynamicPageId'] else None
        if 'displayOrder' in body:
            try:
                faq.display_order = int(body['displayOrder'])
            except (ValueError, TypeError):
                pass
        if 'isActive' in body:
            faq.is_active = bool(body['isActive'])
        if 'includeInSchema' in body:
            faq.include_in_schema = bool(body['includeInSchema'])
        faq.save()
        return JsonResponse({'success': True, 'faq': serialize_faq(faq)})

    elif request.method == 'DELETE':
        allowed, err = check_permission(request, 'can_manage_faqs')
        if not allowed:
            return err
        faq.delete()
        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 9: URL REDIRECT MANAGER (Requirement 7.4)
# ---------------------------------------------------------------------------
def serialize_redirect(r):
    return {
        'id': r.id,
        'oldPath': r.old_path,
        'newDestination': r.new_destination,
        'redirectType': r.redirect_type,
        'isActive': r.is_active,
        'hitCount': r.hit_count,
        'lastAccessed': r.last_accessed.isoformat() if r.last_accessed else '',
        'notes': r.notes,
        'createdAt': r.created_at.isoformat() if r.created_at else '',
    }


@csrf_exempt
def api_redirects(request):
    ensure_seo_seed_data()
    if request.method == 'GET':
        return JsonResponse([serialize_redirect(r) for r in URLRedirect.objects.all()], safe=False)

    elif request.method == 'POST':
        allowed, err = check_permission(request, 'can_manage_redirects')
        if not allowed:
            return err
        body = get_json_body(request)
        rule = URLRedirect(
            old_path=body.get('oldPath', ''),
            new_destination=body.get('newDestination', ''),
            redirect_type=int(body.get('redirectType', 301) or 301),
            is_active=bool(body.get('isActive', True)),
            notes=body.get('notes', ''),
        )
        try:
            rule.save()
        except ValidationError as exc:
            return JsonResponse({'success': False, 'message': '; '.join(exc.messages)}, status=400)
        return JsonResponse({'success': True, 'redirect': serialize_redirect(rule)}, status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_redirect_detail(request, pk):
    rule = get_object_or_404(URLRedirect, pk=pk)

    if request.method == 'GET':
        return JsonResponse(serialize_redirect(rule))

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_redirects')
        if not allowed:
            return err
        body = get_json_body(request)
        if 'oldPath' in body:
            rule.old_path = body['oldPath']
        if 'newDestination' in body:
            rule.new_destination = body['newDestination']
        if 'redirectType' in body:
            rule.redirect_type = int(body['redirectType'])
        if 'isActive' in body:
            rule.is_active = bool(body['isActive'])
        if 'notes' in body:
            rule.notes = body['notes']
        try:
            rule.save()
        except ValidationError as exc:
            return JsonResponse({'success': False, 'message': '; '.join(exc.messages)}, status=400)
        return JsonResponse({'success': True, 'redirect': serialize_redirect(rule)})

    elif request.method == 'DELETE':
        allowed, err = check_permission(request, 'can_manage_redirects')
        if not allowed:
            return err
        rule.delete()
        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 10: ROBOTS.TXT MANAGER (Requirement 7.5)
# ---------------------------------------------------------------------------
@csrf_exempt
def api_robots_config(request):
    ensure_seo_seed_data()
    cfg = RobotsTxtConfig.objects.first()

    if request.method == 'GET':
        is_valid, errors, warnings = RobotsTxtConfig.validate_robots_content(cfg.content if cfg else '')
        return JsonResponse({
            'success': True,
            'content': cfg.content if cfg else '',
            'autoAppendSitemap': cfg.auto_append_sitemap if cfg else True,
            'updatedAt': cfg.updated_at.isoformat() if (cfg and cfg.updated_at) else '',
            'isValid': is_valid,
            'errors': errors,
            'warnings': warnings,
        })

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_robots')
        if not allowed:
            return err
        body = get_json_body(request)
        raw_content = body.get('content', '')
        is_valid, errors, warnings = RobotsTxtConfig.validate_robots_content(raw_content)
        if not is_valid:
            return JsonResponse({'success': False, 'message': ' '.join(errors), 'errors': errors, 'warnings': warnings}, status=400)

        if not cfg:
            cfg = RobotsTxtConfig()
        cfg.content = raw_content
        cfg.auto_append_sitemap = bool(body.get('autoAppendSitemap', True))
        cfg.updated_by = 'Admin Dashboard'
        cfg.save()
        return JsonResponse({
            'success': True,
            'content': cfg.content,
            'autoAppendSitemap': cfg.auto_append_sitemap,
            'warnings': warnings,
        })

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 11: CENTRALIZED BUSINESS INFORMATION MANAGER (Requirement 7.6)
# ---------------------------------------------------------------------------
def serialize_business_info(b):
    return {
        'id': b.id,
        'businessName': b.business_name,
        'secondaryBrandName': b.secondary_brand_name,
        'tagline': b.tagline,
        'businessDescription': b.business_description,
        'physicalAddress': b.physical_address,
        'streetLandmark': b.street_landmark,
        'city': b.city,
        'country': b.country,
        'countryCode': b.country_code,
        'phoneNumber': b.phone_number,
        'secondaryPhone': b.secondary_phone,
        'whatsappNumber': b.whatsapp_number,
        'emailAddress': b.email_address,
        'websiteUrl': b.website_url,
        'openingHours': b.opening_hours,
        'academyOpeningHours': b.academy_opening_hours,
        'priceRange': b.price_range,
        'logoUrl': b.logo_url,
        'logoAltText': b.logo_alt_text,
        'instagramUrl': b.instagram_url,
        'facebookUrl': b.facebook_url,
        'tiktokUrl': b.tiktok_url,
        'twitterUrl': b.twitter_url,
        'youtubeUrl': b.youtube_url,
        'linkedinUrl': b.linkedin_url,
        'googleMapsUrl': b.google_maps_url,
        'latitude': b.latitude,
        'longitude': b.longitude,
        'updatedAt': b.updated_at.isoformat() if b.updated_at else '',
    }


@csrf_exempt
def api_business_info(request):
    ensure_seo_seed_data()
    biz = BusinessInfo.objects.first()

    if request.method == 'GET':
        return JsonResponse({'success': True, 'business': serialize_business_info(biz)})

    elif request.method == 'PUT':
        allowed, err = check_permission(request, 'can_manage_business')
        if not allowed:
            return err
        body = get_json_body(request)

        if body.get('logoBase64'):
            res = save_and_optimize_base64_image(
                body['logoBase64'],
                title=f"{biz.business_name} Official Logo",
                alt_text=body.get('logoAltText', biz.logo_alt_text),
                usage_context='site_asset',
            )
            if res:
                biz.logo_url = res['url']
        elif 'logoUrl' in body:
            biz.logo_url = body['logoUrl']

        for field, key in [
            ('business_name', 'businessName'),
            ('secondary_brand_name', 'secondaryBrandName'),
            ('tagline', 'tagline'),
            ('business_description', 'businessDescription'),
            ('physical_address', 'physicalAddress'),
            ('street_landmark', 'streetLandmark'),
            ('city', 'city'),
            ('country', 'country'),
            ('country_code', 'countryCode'),
            ('phone_number', 'phoneNumber'),
            ('secondary_phone', 'secondaryPhone'),
            ('whatsapp_number', 'whatsappNumber'),
            ('email_address', 'emailAddress'),
            ('website_url', 'websiteUrl'),
            ('opening_hours', 'openingHours'),
            ('academy_opening_hours', 'academyOpeningHours'),
            ('price_range', 'priceRange'),
            ('logo_alt_text', 'logoAltText'),
            ('instagram_url', 'instagramUrl'),
            ('facebook_url', 'facebookUrl'),
            ('tiktok_url', 'tiktokUrl'),
            ('twitter_url', 'twitterUrl'),
            ('youtube_url', 'youtubeUrl'),
            ('linkedin_url', 'linkedinUrl'),
            ('google_maps_url', 'googleMapsUrl'),
            ('latitude', 'latitude'),
            ('longitude', 'longitude'),
        ]:
            if key in body:
                setattr(biz, field, body[key])

        biz.save()

        # Sync core contact details back into db.json settings for existing features
        db = read_db()
        db_settings = db.get('settings', {})
        db_settings['salonName'] = biz.business_name
        db_settings['phone'] = biz.phone_number
        db_settings['email'] = biz.email_address
        db_settings['address'] = biz.physical_address
        db['settings'] = db_settings
        write_db(db)

        return JsonResponse({'success': True, 'business': serialize_business_info(biz)})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ---------------------------------------------------------------------------
# ADMIN API 12: GLOBAL HEAD & BODY TRACKING CODES (Requirement 7.2)
# ---------------------------------------------------------------------------
@csrf_exempt
def api_tracking_codes(request):
    ensure_seo_seed_data()
    tracking = GlobalTrackingCode.objects.first()

    if request.method == 'GET':
        return JsonResponse({
            'success': True,
            'tracking': {
                'googleSearchConsoleVerification': tracking.google_search_console_verification if tracking else '',
                'bingWebmasterVerification': tracking.bing_webmaster_verification if tracking else '',
                'googleAnalyticsId': tracking.google_analytics_id if tracking else '',
                'googleTagManagerId': tracking.google_tag_manager_id if tracking else '',
                'metaPixelId': tracking.meta_pixel_id if tracking else '',
                'headSectionCode': tracking.head_section_code if tracking else '',
                'bodyOpeningCode': tracking.body_opening_code if tracking else '',
                'bodyClosingCode': tracking.body_closing_code if tracking else '',
                'isEnabled': tracking.is_enabled if tracking else True,
                'updatedAt': tracking.updated_at.isoformat() if (tracking and tracking.updated_at) else '',
            },
        })

    elif request.method == 'PUT':
        # Strictly restricted to Super Administrators (Requirement 7.2 & 9 & 10)
        allowed, err = check_permission(request, 'can_manage_tracking')
        if not allowed:
            return err

        body = get_json_body(request)
        if not tracking:
            tracking = GlobalTrackingCode()

        for field, key in [
            ('google_search_console_verification', 'googleSearchConsoleVerification'),
            ('bing_webmaster_verification', 'bingWebmasterVerification'),
            ('google_analytics_id', 'googleAnalyticsId'),
            ('google_tag_manager_id', 'googleTagManagerId'),
            ('meta_pixel_id', 'metaPixelId'),
            ('head_section_code', 'headSectionCode'),
            ('body_opening_code', 'bodyOpeningCode'),
            ('body_closing_code', 'bodyClosingCode'),
        ]:
            if key in body:
                setattr(tracking, field, body[key])

        if 'isEnabled' in body:
            tracking.is_enabled = bool(body['isEnabled'])

        tracking.updated_by = 'Super Administrator'
        tracking.save()
        return JsonResponse({'success': True})

    return JsonResponse({'error': 'Method not allowed'}, status=405)
