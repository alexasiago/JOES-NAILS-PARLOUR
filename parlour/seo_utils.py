import html
import json
import re
from html.parser import HTMLParser
from django.contrib.auth.models import Group, User
from django.db import models
from django.utils import timezone

from .db_manager import read_db
from .image_utils import register_or_update_managed_image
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
)


ALLOWED_TAGS = {
    'h2', 'h3', 'h4', 'h5', 'h6',
    'p', 'br', 'hr',
    'strong', 'b', 'em', 'i', 'u', 's', 'mark', 'small', 'sub', 'sup',
    'ul', 'ol', 'li',
    'a', 'img', 'figure', 'figcaption', 'picture', 'source',
    'blockquote', 'cite', 'code', 'pre',
    'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td', 'caption',
    'div', 'span', 'section', 'article',
    'iframe', 'video',
}

VOID_TAGS = {'br', 'hr', 'img', 'source'}

ALLOWED_ATTRIBUTES = {
    'a': {'href', 'title', 'target', 'rel', 'class'},
    'img': {'src', 'alt', 'title', 'width', 'height', 'loading', 'class'},
    'source': {'srcset', 'type', 'media'},
    'iframe': {'src', 'width', 'height', 'title', 'frameborder', 'allow', 'allowfullscreen', 'loading'},
    'video': {'src', 'controls', 'width', 'height', 'poster', 'preload'},
    'table': {'class', 'border', 'cellpadding', 'cellspacing'},
    'th': {'colspan', 'rowspan', 'scope', 'class'},
    'td': {'colspan', 'rowspan', 'class'},
    '*': {'class', 'id'},
}

SAFE_IFRAME_PREFIXES = (
    'https://www.youtube.com/embed/',
    'https://youtube.com/embed/',
    'https://www.youtube-nocookie.com/embed/',
    'https://player.vimeo.com/video/',
    'https://www.google.com/maps/embed',
)


class SemanticHTMLSanitizer(HTMLParser):
    """
    Sanitizes user-submitted rich text HTML to prevent stored XSS while keeping clean,
    semantic SEO-friendly HTML and ensuring every <img> tag has a meaningful alt attribute.
    """
    def __init__(self, default_img_alt="Joe's Nails Bar & Legend K Beauty Academy"):
        super().__init__(convert_charrefs=False)
        self.output = []
        self.skip_depth = 0
        self.default_img_alt = default_img_alt

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        if tag_lower in ('script', 'style', 'object', 'embed', 'applet', 'form', 'input', 'button', 'meta', 'link'):
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return
        if tag_lower == 'h1':
            # Downgrade inline H1 in article body to H2 so the page keeps a single primary H1
            tag_lower = 'h2'
        if tag_lower not in ALLOWED_TAGS:
            return

        allowed_for_tag = ALLOWED_ATTRIBUTES.get(tag_lower, set()) | ALLOWED_ATTRIBUTES['*']
        clean_attrs = []
        has_alt = False
        img_src = ""

        for attr_name, attr_val in attrs:
            if not attr_name:
                continue
            attr_lower = attr_name.lower()
            if attr_lower.startswith('on') or attr_lower not in allowed_for_tag:
                continue
            val = (attr_val or '').strip()

            if attr_lower in ('href', 'src', 'srcset'):
                val_check = re.sub(r'[\s\x00-\x1f]+', '', val).lower()
                if val_check.startswith(('javascript:', 'vbscript:', 'data:text/html')):
                    continue
                if tag_lower == 'iframe' and attr_lower == 'src':
                    if not any(val.startswith(prefix) for prefix in SAFE_IFRAME_PREFIXES):
                        continue

            if tag_lower == 'img' and attr_lower == 'src':
                img_src = val
            if tag_lower == 'img' and attr_lower == 'alt':
                has_alt = True
                if not val:
                    val = self.default_img_alt

            clean_attrs.append((attr_lower, html.escape(val, quote=True)))

        if tag_lower == 'img' and not has_alt:
            clean_attrs.append(('alt', html.escape(self.default_img_alt, quote=True)))
        if tag_lower == 'img' and not any(k == 'loading' for k, _ in clean_attrs):
            clean_attrs.append(('loading', 'lazy'))
        if tag_lower == 'a':
            # Ensure target="_blank" links include rel="noopener noreferrer"
            has_target_blank = any(k == 'target' and v == '_blank' for k, v in clean_attrs)
            if has_target_blank and not any(k == 'rel' for k, _ in clean_attrs):
                clean_attrs.append(('rel', 'noopener noreferrer'))

        attr_str = ''.join(f' {k}="{v}"' for k, v in clean_attrs)
        self.output.append(f"<{tag_lower}{attr_str}>")

        # Register inline blog/page image in ManagedImage
        if tag_lower == 'img' and img_src and not img_src.startswith('data:'):
            alt_val = next((v for k, v in clean_attrs if k == 'alt'), self.default_img_alt)
            try:
                register_or_update_managed_image(
                    image_url=img_src,
                    title=html.unescape(alt_val)[:200],
                    alt_text=html.unescape(alt_val)[:300],
                    usage_context='blog_content',
                )
            except Exception:
                pass

    def handle_endtag(self, tag):
        tag_lower = tag.lower()
        if tag_lower in ('script', 'style', 'object', 'embed', 'applet', 'form', 'input', 'button', 'meta', 'link'):
            if self.skip_depth > 0:
                self.skip_depth -= 1
            return
        if self.skip_depth > 0:
            return
        if tag_lower == 'h1':
            tag_lower = 'h2'
        if tag_lower in ALLOWED_TAGS and tag_lower not in VOID_TAGS:
            self.output.append(f"</{tag_lower}>")

    def handle_data(self, data):
        if self.skip_depth == 0:
            self.output.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        if self.skip_depth == 0:
            self.output.append(f"&{name};")

    def handle_charref(self, name):
        if self.skip_depth == 0:
            self.output.append(f"&#{name};")


def sanitize_rich_html(raw_html, default_img_alt="Joe's Nails Bar & Legend K Beauty Academy"):
    if not raw_html:
        return ""
    sanitizer = SemanticHTMLSanitizer(default_img_alt=default_img_alt)
    try:
        sanitizer.feed(raw_html)
        sanitizer.close()
        return ''.join(sanitizer.output)
    except Exception:
        return html.escape(raw_html)


def get_base_url(request=None, business_info=None):
    if request:
        try:
            scheme = 'https' if request.is_secure() else request.scheme
            host = request.get_host()
            return f"{scheme}://{host}".rstrip('/')
        except Exception:
            pass
    if business_info and business_info.website_url:
        return business_info.website_url.rstrip('/')
    return "https://joesnailsparlour.co.ke"


def make_absolute_url(url_or_path, base_url):
    if not url_or_path:
        return base_url
    u = url_or_path.strip()
    if u.startswith('http://') or u.startswith('https://'):
        return u
    if not u.startswith('/'):
        u = '/' + u
    return f"{base_url}{u}"


def sync_schema_dict_with_business_info(schema_obj, biz, base_url):
    """
    Automatically injects latest centralized BusinessInfo into Organization,
    LocalBusiness, BeautySalon, EducationalOrganization, or WebSite JSON-LD schemas.
    """
    if not isinstance(schema_obj, dict) or not biz:
        return schema_obj

    s_type = schema_obj.get('@type', '')
    if isinstance(s_type, list):
        types_set = set(s_type)
    else:
        types_set = {str(s_type)}

    if types_set & {'Organization', 'LocalBusiness', 'BeautySalon', 'HairSalon', 'DaySpa', 'HealthAndBeautyBusiness'}:
        schema_obj['name'] = biz.business_name
        schema_obj['description'] = biz.business_description
        schema_obj['telephone'] = biz.phone_number
        schema_obj['email'] = biz.email_address
        schema_obj['url'] = base_url
        if biz.logo_url:
            schema_obj['logo'] = make_absolute_url(biz.logo_url, base_url)
            schema_obj['image'] = make_absolute_url(biz.logo_url, base_url)
        if biz.price_range:
            schema_obj['priceRange'] = biz.price_range
        schema_obj['address'] = {
            "@type": "PostalAddress",
            "streetAddress": biz.physical_address,
            "addressLocality": biz.city,
            "addressCountry": biz.country_code or biz.country,
        }
        if biz.latitude and biz.longitude:
            schema_obj['geo'] = {
                "@type": "GeoCoordinates",
                "latitude": biz.latitude,
                "longitude": biz.longitude,
            }
        socials = biz.get_social_profiles_list()
        if socials:
            schema_obj['sameAs'] = socials

    elif 'EducationalOrganization' in types_set:
        schema_obj['name'] = biz.secondary_brand_name or "Legend K Beauty Academy"
        schema_obj['telephone'] = biz.phone_number
        schema_obj['email'] = biz.email_address
        schema_obj['url'] = f"{base_url}/academy.html"
        schema_obj['address'] = {
            "@type": "PostalAddress",
            "streetAddress": biz.physical_address,
            "addressLocality": biz.city,
            "addressCountry": biz.country_code or biz.country,
        }
    elif 'WebSite' in types_set:
        schema_obj['name'] = biz.business_name
        schema_obj['url'] = base_url

    return schema_obj


def build_faq_schema(faq_items):
    """
    Automatically builds valid FAQPage JSON-LD structured data when eligible active FAQs exist.
    """
    eligible = [f for f in faq_items if f.is_active and f.include_in_schema and f.question.strip() and f.answer.strip()]
    if not eligible:
        return None
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": f.question.strip(),
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": f.answer.strip(),
                },
            }
            for f in eligible
        ],
    }


def build_breadcrumb_schema(breadcrumbs, base_url):
    """
    breadcrumbs: list of (name, url_path) tuples
    """
    if not breadcrumbs:
        return None
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx,
                "name": label,
                "item": make_absolute_url(path, base_url),
            }
            for idx, (label, path) in enumerate(breadcrumbs, start=1)
        ],
    }


def safe_parse_and_dump_json_ld(raw_json_str, biz=None, base_url="", auto_sync=False):
    """
    Ensures valid JSON-LD output and prevents malformed markup from breaking page rendering (Requirement 7.1).
    """
    if not raw_json_str or not str(raw_json_str).strip():
        return None
    try:
        parsed = json.loads(raw_json_str)
        if auto_sync and biz and isinstance(parsed, dict):
            parsed = sync_schema_dict_with_business_info(parsed, biz, base_url)
        # Escape '</script>' inside JSON strings to prevent early tag closure XSS
        dumped = json.dumps(parsed, ensure_ascii=False, indent=2)
        return dumped.replace('</', '<\\/')
    except Exception as exc:
        print(f"[SchemaManager] Skipping malformed JSON-LD: {exc}")
        return None


def get_page_json_ld_blocks(
    request,
    page_identifier='home',
    page_seo=None,
    blog_post=None,
    dynamic_page=None,
    faq_items=None,
    breadcrumbs=None,
):
    """
    Collects and validates all JSON-LD structured data blocks for a given request:
    1. Global SchemaMarkupConfig blocks
    2. Page-scoped SchemaMarkupConfig blocks
    3. PageSEO / BlogPost / DynamicPage automatic & custom schema blocks
    4. BreadcrumbList schema
    5. FAQPage schema (when eligible FAQs exist)
    Returns a list of safe JSON strings ready to be placed inside <script type="application/ld+json">.
    """
    biz = BusinessInfo.objects.first()
    base_url = get_base_url(request, biz)
    blocks = []

    # 1. Global & matching scoped SchemaMarkupConfig records
    scopes = ['global']
    if page_identifier in ('home', 'academy', 'blog'):
        scopes.append(page_identifier)

    configs = SchemaMarkupConfig.objects.filter(is_active=True).filter(
        models.Q(target_scope__in=scopes)
        | models.Q(target_scope='specific_path', target_path=request.path if request else '')
    ) if hasattr(models, 'Q') else SchemaMarkupConfig.objects.filter(is_active=True, target_scope__in=scopes)

    for cfg in configs:
        dumped = safe_parse_and_dump_json_ld(
            cfg.schema_json,
            biz=biz,
            base_url=base_url,
            auto_sync=cfg.auto_sync_business_info,
        )
        if dumped:
            blocks.append(dumped)

    # 2. Custom schema on PageSEO
    if page_seo and page_seo.custom_schema_json and page_seo.custom_schema_json.strip():
        dumped = safe_parse_and_dump_json_ld(page_seo.custom_schema_json, biz=biz, base_url=base_url)
        if dumped:
            blocks.append(dumped)

    # 3. BlogPost automatic BlogPosting/Article schema + custom schema
    if blog_post:
        post_url = make_absolute_url(blog_post.get_absolute_url(), base_url)
        img_url = make_absolute_url(blog_post.get_effective_og_image(), base_url)
        post_schema = {
            "@context": "https://schema.org",
            "@type": blog_post.schema_type or "BlogPosting",
            "headline": blog_post.get_effective_h1(),
            "description": blog_post.get_effective_meta_description(),
            "image": [img_url],
            "datePublished": (blog_post.published_at or blog_post.created_at).isoformat(),
            "dateModified": blog_post.updated_at.isoformat(),
            "author": {
                "@type": "Person",
                "name": blog_post.author_name or (biz.business_name if biz else "Joe's Nails Bar"),
            },
            "publisher": {
                "@type": "Organization",
                "name": biz.business_name if biz else "Joe's Nails Bar",
                "logo": {
                    "@type": "ImageObject",
                    "url": make_absolute_url(biz.logo_url if biz else "/assets/beauty_salon_hero.png", base_url),
                },
            },
            "mainEntityOfPage": {
                "@type": "WebPage",
                "@id": post_url,
            },
        }
        if blog_post.category:
            post_schema["articleSection"] = blog_post.category.name
        blocks.append(json.dumps(post_schema, ensure_ascii=False, indent=2).replace('</', '<\\/'))

        if blog_post.custom_schema_json and blog_post.custom_schema_json.strip():
            dumped = safe_parse_and_dump_json_ld(blog_post.custom_schema_json, biz=biz, base_url=base_url)
            if dumped:
                blocks.append(dumped)

    # 4. DynamicPage automatic Service / WebPage schema + custom schema
    if dynamic_page:
        page_url = make_absolute_url(dynamic_page.get_absolute_url(), base_url)
        img_url = make_absolute_url(dynamic_page.get_effective_og_image(), base_url)
        if dynamic_page.schema_type == 'Service':
            dyn_schema = {
                "@context": "https://schema.org",
                "@type": "Service",
                "name": dynamic_page.get_effective_h1(),
                "description": dynamic_page.get_effective_meta_description(),
                "url": page_url,
                "image": img_url,
                "provider": {
                    "@type": "BeautySalon",
                    "name": biz.business_name if biz else "Joe's Nails Bar",
                    "telephone": biz.phone_number if biz else "0795005029",
                    "address": {
                        "@type": "PostalAddress",
                        "streetAddress": biz.physical_address if biz else "Joari Building, Lumumba Drive, Roysambu, Nairobi",
                        "addressLocality": biz.city if biz else "Nairobi",
                        "addressCountry": biz.country_code if biz else "KE",
                    },
                },
                "areaServed": {
                    "@type": "City",
                    "name": biz.city if biz else "Nairobi",
                },
            }
        else:
            dyn_schema = {
                "@context": "https://schema.org",
                "@type": dynamic_page.schema_type or "WebPage",
                "name": dynamic_page.get_effective_h1(),
                "description": dynamic_page.get_effective_meta_description(),
                "url": page_url,
                "image": img_url,
            }
        blocks.append(json.dumps(dyn_schema, ensure_ascii=False, indent=2).replace('</', '<\\/'))

        if dynamic_page.custom_schema_json and dynamic_page.custom_schema_json.strip():
            dumped = safe_parse_and_dump_json_ld(dynamic_page.custom_schema_json, biz=biz, base_url=base_url)
            if dumped:
                blocks.append(dumped)

    # 5. BreadcrumbList schema
    if breadcrumbs:
        bc_schema = build_breadcrumb_schema(breadcrumbs, base_url)
        if bc_schema:
            blocks.append(json.dumps(bc_schema, ensure_ascii=False, indent=2).replace('</', '<\\/'))

    # 6. FAQPage schema
    if faq_items:
        faq_schema = build_faq_schema(faq_items)
        if faq_schema:
            blocks.append(json.dumps(faq_schema, ensure_ascii=False, indent=2).replace('</', '<\\/'))

    return blocks


_seed_completed = False


def ensure_seo_seed_data():
    """
    Populates initial SEO, Content Sections, Roles/Users, BusinessInfo, Images, FAQs,
    Blog Posts, Dynamic Pages, Schema Markup, and Robots.txt if they haven't been seeded yet.
    Safe and idempotent.
    """
    global _seed_completed
    try:
        if _seed_completed and PageSEO.objects.exists() and BusinessInfo.objects.exists() and PageContentSection.objects.exists():
            return
    except Exception:
        pass

    try:
        # 1. Seed Roles (Django Groups) & Admin Users (Requirement 9)
        super_group, _ = Group.objects.get_or_create(name='Super Administrator')
        seo_group, _ = Group.objects.get_or_create(name='SEO Manager')
        editor_group, _ = Group.objects.get_or_create(name='Content Editor')

        default_users = [
            ('info@joesnailsparlour.co.ke', 'admin123', 'Super Administrator', True, True, super_group),
            ('admin@joenailsbar.co.ke', 'admin123', 'Super Administrator', True, True, super_group),
            ('admin@joenailsparlour.co.ke', 'admin123', 'Super Administrator', True, True, super_group),
            ('seo@joesnailsparlour.co.ke', 'seo123', 'SEO Specialist', False, True, seo_group),
            ('editor@joesnailsparlour.co.ke', 'editor123', 'Content Editor', False, True, editor_group),
        ]
        for email, pwd, first_name, is_super, is_staff, grp in default_users:
            user = User.objects.filter(username=email).first()
            if not user:
                user = User.objects.create_user(
                    username=email,
                    email=email,
                    password=pwd,
                    first_name=first_name,
                    is_superuser=is_super,
                    is_staff=is_staff,
                )
                user.groups.add(grp)

        # 2. Seed BusinessInfo (Requirement 7.6)
        biz = BusinessInfo.objects.first()
        if not biz:
            db = read_db()
            settings_data = db.get('settings', {})
            biz = BusinessInfo.objects.create(
                business_name=settings_data.get('salonName', "Joe's Nails Parlour"),
                secondary_brand_name="Legend K Beauty Academy",
                tagline="Beauty is our passion, Perfection is our promise.",
                business_description=(
                    "Experience premium luxury beauty at Joe's Nails Bar at Joari Building, Lumumba Drive, Roysambu, Nairobi. "
                    "High-quality Gel X Nails, Acrylics, Eyelash Extensions, Ombré Microshading, Lip Blush PMU, "
                    "Facials, and Glam Makeup. Home to Legend K Beauty Academy."
                ),
                physical_address=settings_data.get('address', "Joari Building, Lumumba Drive, Roysambu, Nairobi"),
                street_landmark="Roysambu, Lumumba Drive • Joari Building",
                city="Nairobi",
                country="Kenya",
                country_code="KE",
                phone_number=settings_data.get('phone', "0795005029"),
                secondary_phone="0743226071",
                whatsapp_number="254795005029",
                email_address=settings_data.get('email', "info@joesnailsparlour.co.ke"),
                website_url="https://joesnailsparlour.co.ke",
                opening_hours="Monday - Sunday: 8:00 AM - 10:00 PM",
                academy_opening_hours="Monday – Saturday: 8:30 AM – 6:30 PM",
                price_range="KSh 150 - KSh 85,000",
                logo_url=settings_data.get('mainHeroImage', "/assets/beauty_salon_hero.png"),
                logo_alt_text="Joe's Nails Bar & Legend K Beauty Academy Luxury Studio in Roysambu, Nairobi",
            )

        # 3. Seed PageSEO for core public pages (Requirement 2.1)
        core_pages = [
            {
                'page_identifier': 'home',
                'page_name': "Salon Homepage (Joe's Nails Parlour)",
                'page_path': '/',
                'meta_title': "Joe's Nails Parlour | Premium Luxury Beauty Salon & Loyal Club Membership",
                'meta_description': (
                    "Experience premium beauty at Joe's Nails Parlour at Joari Building, Lumumba Drive, Roysambu. High-quality Nails, "
                    "Eyelashes, Microshading, Facials, and Makeup. Join the Loyal Club for VIP rewards."
                ),
                'meta_keywords': (
                    "Nail Salon Roysambu, Best Nail Salon Nairobi, Gel X Nails Roysambu, Eyelashes Roysambu, "
                    "Microshading Roysambu, Joe's Nails Parlour, Lumumba Drive Beauty Salon"
                ),
                'custom_h1': "Joe's Nails Parlour",
                'og_title': "Joe's Nails Parlour | Luxury Nail & Beauty Parlour in Roysambu, Nairobi",
                'og_description': (
                    "Visit Joe's Nails Bar at Joari Building, Lumumba Drive, Roysambu for luxury Gel X nails, volume lashes, "
                    "ombre microshading, lip blush PMU, and glam makeup. Join our Loyal Club for 5% VIP rewards!"
                ),
                'og_image': '/assets/beauty_salon_hero.png',
                'og_image_alt': "Joe's Nails Bar Luxury Salon Interior at Joari Building, Lumumba Drive, Roysambu",
                'auto_schema_type': 'BeautySalon',
                'sitemap_priority': 1.0,
                'sitemap_changefreq': 'daily',
            },
            {
                'page_identifier': 'academy',
                'page_name': 'Legend K Beauty Academy Portal',
                'page_path': '/academy.html',
                'meta_title': 'Legend K Beauty Academy | Professional Nail & Beauty School in Nairobi',
                'meta_description': (
                    "Accredited masterclasses in Nail Technology, Lash Artistry, Ombré Microshading, Lip Blush PMU, "
                    "and Glam Makeup at Legend K Beauty Academy (affiliated with Joe's Nails Bar). Hands-on studio training, "
                    "accredited certification, and flexible intakes in Roysambu."
                ),
                'meta_keywords': (
                    "Legend K Beauty Academy, beauty school Nairobi, nail technology course, lash extension training, "
                    "microshading school Kenya, Joe's Nails Bar, Roysambu beauty classes"
                ),
                'custom_h1': 'Launch Your Career in Luxury Beauty & Nail Artistry',
                'og_title': 'Legend K Beauty Academy | Accredited Nail, Lash & PMU School in Nairobi',
                'og_description': (
                    '100% hands-on studio training in Nail Technology, Lash Extensions, Ombré Microshading, '
                    'Lip Blush PMU, and Bridal Makeup with live model practice and salon business mentorship!'
                ),
                'og_image': '/assets/legend_k_academy_interior.jpg',
                'og_image_alt': 'Legend K Beauty Academy Practical Training Studio in Roysambu',
                'auto_schema_type': 'EducationalOrganization',
                'sitemap_priority': 0.9,
                'sitemap_changefreq': 'weekly',
            },
            {
                'page_identifier': 'blog',
                'page_name': 'Beauty & Nail Artistry Blog (/blog/)',
                'page_path': '/blog/',
                'meta_title': "Beauty, Nail Artistry & Academy Blog | Joe's Nails Bar Nairobi",
                'meta_description': (
                    "Read expert beauty guides, Gel X nail care tips, lash extension aftercare, microshading tutorials, "
                    "and salon entrepreneurship insights from Joe's Nails Bar & Legend K Beauty Academy."
                ),
                'meta_keywords': (
                    "Nail Art Blog Kenya, Gel X Nails Guide Nairobi, Lash Extension Aftercare, Microshading Healing Process, "
                    "Beauty School Tips Kenya"
                ),
                'custom_h1': 'Luxury Beauty & Nail Artistry Journal',
                'og_title': "Luxury Beauty & Nail Artistry Journal | Joe's Nails Bar & Legend K Academy",
                'og_description': 'Expert tutorials, trend reports, aftercare guides, and beauty career advice from Nairobi’s leading nail bar and beauty academy.',
                'og_image': '/assets/beauty_salon_hero.png',
                'og_image_alt': "Joe's Nails Bar Beauty & Nail Artistry Journal",
                'auto_schema_type': 'CollectionPage',
                'sitemap_priority': 0.85,
                'sitemap_changefreq': 'daily',
            },
        ]
        for pdata in core_pages:
            PageSEO.objects.get_or_create(
                page_identifier=pdata['page_identifier'],
                defaults=pdata,
            )

        # 4. Seed PageContentSection for Homepage, Academy, and Blog (Requirement 2.2)
        if PageContentSection.objects.count() == 0:
            db = read_db()
            home_hero_img = db.get('settings', {}).get('mainHeroImage', '/assets/beauty_salon_hero.png')
            acad_home_img = db.get('academy_media', {}).get('homeImage', '/uploads/upload-1791448416438-714.jpg')
            acad_hero_img = db.get('academy_media', {}).get('heroImage', '/assets/legend_k_academy_interior.jpg')

            sections = [
                # HOMEPAGE SECTIONS
                {
                    'page_identifier': 'home',
                    'section_key': 'hero',
                    'section_label': 'Homepage Section 1: Main Hero Banner',
                    'subtitle': 'Luxury Nails & Beauty Parlour • Joari Building, Lumumba Drive, Roysambu',
                    'heading': "Joe's Nails Parlour",
                    'subheading': 'Nails • Eyelashes • Eyebrows • Makeup',
                    'body_text': 'Experience luxury nail artistry, custom lash extensions, precision microshading, and radiant bridal makeup at Joari Building, Lumumba Drive, Roysambu.',
                    'cta_primary_label': 'Join Loyal Club',
                    'cta_primary_url': '#loyal-club',
                    'cta_secondary_label': 'Book Appointment',
                    'cta_secondary_url': '#booking-section',
                    'cta_tertiary_label': 'Get Directions',
                    'cta_tertiary_url': "https://maps.google.com/?q=Joari+Building+Lumumba+Drive+Roysambu",
                    'image_url': home_hero_img,
                    'image_alt': "Joe's Nails Bar Luxury Beauty Salon Hero Background",
                    'display_order': 1,
                },
                {
                    'page_identifier': 'home',
                    'section_key': 'academy_promo',
                    'section_label': 'Homepage Section 2: Legend K Beauty Academy Showcase',
                    'subtitle': 'Enroll Today • Certified Beauty & Tech School',
                    'heading': 'Legend K Beauty Academy',
                    'subheading': 'Master Professional Beauty & Tech',
                    'body_text': (
                        'Learn specialized beauty and nails entrepreneurship directly from industry leading experts at '
                        'Legend K Beauty Academy. Our accredited courses combine in-depth practical hands-on studio training '
                        'with live model sessions and beauty business monetization coaching.'
                    ),
                    'secondary_text': "Affiliated with Joe's Nails Bar",
                    'cta_primary_label': 'Visit Legend K Academy Portal',
                    'cta_primary_url': 'academy.html',
                    'cta_secondary_label': 'Register & Enroll',
                    'cta_secondary_url': '#enroll',
                    'cta_tertiary_label': 'WhatsApp Academy',
                    'cta_tertiary_url': 'https://wa.me/254795005029?text=Hi%20Legend%20K%20Beauty%20Academy,%20I%20am%20interested%20in%20enrolling%20for%20your%20courses.',
                    'image_url': acad_home_img,
                    'image_alt': 'Legend K Beauty Academy Practical Nail & Lash Training Studio',
                    'display_order': 2,
                },
                {
                    'page_identifier': 'home',
                    'section_key': 'loyal_club',
                    'section_label': 'Homepage Section 3: Loyal Club VIP Rewards',
                    'subtitle': 'VIP Loyalty Rewards',
                    'heading': 'Join the Loyal Club',
                    'subheading': 'Client Check-in / Registration',
                    'body_text': (
                        "Register as a VIP guest at Joe's Nails Bar and earn rewards automatically. Log your phone number "
                        "at check-in on every visit to unlock a premium 5% discount code on your 5th visit!"
                    ),
                    'secondary_text': 'Remember to check in every time you visit!',
                    'cta_primary_label': 'Submit Client Log',
                    'cta_primary_url': '#loyal-club',
                    'display_order': 3,
                },
                {
                    'page_identifier': 'home',
                    'section_key': 'services',
                    'section_label': 'Homepage Section 4: Beauty Services Showcase',
                    'subtitle': 'Premium Menu',
                    'heading': 'Beauty Services',
                    'body_text': 'Explore our signature nail extensions, eyelash styling, eyebrow architecture, and professional makeup artistry.',
                    'cta_primary_label': 'View Rates',
                    'cta_primary_url': '#pricelist',
                    'display_order': 4,
                },
                {
                    'page_identifier': 'home',
                    'section_key': 'pricelist',
                    'section_label': 'Homepage Section 5: Official Rate Card / Price List',
                    'subtitle': "Official Rate Card • Joe's Nails Bar",
                    'heading': 'PRICE LIST',
                    'subheading': 'Beauty is our passion, Perfection is our promise.',
                    'body_text': 'Roysambu, Lumumba Drive • Joari Building',
                    'cta_primary_label': 'Book Appointment',
                    'cta_primary_url': '#booking-section',
                    'cta_secondary_label': 'Chat on WhatsApp',
                    'cta_secondary_url': "https://wa.me/254743226071?text=Hi%20Joe's%20Nails%20Bar,%20I%20would%20like%20to%20inquire%20and%20book%20a%20service%20from%20your%20price%20list.",
                    'cta_tertiary_label': 'View Rate Card Flyer',
                    'cta_tertiary_url': 'assets/official_price_list.jpg',
                    'image_url': '/assets/official_price_list.jpg',
                    'image_alt': "Joe's Nails Bar Official Salon Price List Flyer",
                    'display_order': 5,
                },
                {
                    'page_identifier': 'home',
                    'section_key': 'gallery',
                    'section_label': 'Homepage Section 6: Client Gallery Portfolio',
                    'subtitle': 'Visual Spotlight',
                    'heading': 'Client Gallery',
                    'body_text': 'Browse real client nail designs, volume lash sets, microshading transformations, and bridal glam from our studio.',
                    'cta_primary_label': 'See More',
                    'cta_primary_url': '#gallery',
                    'display_order': 6,
                },
                {
                    'page_identifier': 'home',
                    'section_key': 'offers',
                    'section_label': 'Homepage Section 7: Exclusive Offers & Deals',
                    'subtitle': 'Limited Campaigns',
                    'heading': 'Exclusive Deals',
                    'body_text': 'Take advantage of our seasonal discounts and VIP Loyal Club promotional offers.',
                    'cta_primary_label': 'Claim Coupon & Book',
                    'cta_primary_url': '#booking-section',
                    'display_order': 7,
                },
                {
                    'page_identifier': 'home',
                    'section_key': 'booking',
                    'section_label': 'Homepage Section 8: Dedicated Booking Portal',
                    'subtitle': 'Reserve a Session',
                    'heading': 'Book Appointment',
                    'subheading': 'Experience Pure Service',
                    'body_text': (
                        'Select your preferred date and time slot. Our team opens at 8:00 AM and hosts 2-hour premium '
                        'sessions to ensure you get undivided attention and a relaxed luxury experience at our Joari Building, Lumumba Drive salon.'
                    ),
                    'cta_primary_label': 'Book VIP Session',
                    'cta_primary_url': '#booking-section',
                    'display_order': 8,
                },
                {
                    'page_identifier': 'home',
                    'section_key': 'contact',
                    'section_label': 'Homepage Section 9: Location & Contact Us',
                    'subtitle': 'Reach Out',
                    'heading': 'Contact & Location',
                    'subheading': 'Salon Location Details',
                    'body_text': 'Visit us at our luxury salon location at Joari Building, Lumumba Drive, Roysambu or call ahead to book private services.',
                    'cta_primary_label': 'Open Google Maps',
                    'cta_primary_url': "https://maps.google.com/?q=Joari+Building+Lumumba+Drive+Roysambu",
                    'cta_secondary_label': 'Submit Message',
                    'cta_secondary_url': '#contact',
                    'display_order': 9,
                },
                # ACADEMY SECTIONS
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_hero',
                    'section_label': 'Academy Section 1: Hero Banner & Main Headline',
                    'subtitle': "Affiliated with Joe's Nails Bar • Roysambu Campus",
                    'heading': 'Launch Your Career in Luxury Beauty & Nail Artistry',
                    'subheading': 'Certified Mastery • Recognized Industry Diploma',
                    'body_text': (
                        'Gain mastery in Nail Technology, Lash Artistry, Ombré Microshading, and Glam Makeup at '
                        'Legend K Beauty Academy. Learn directly under award-winning master educators with 100% '
                        'practical studio training, all professional classroom equipment provided, and client monetization guidance.'
                    ),
                    'cta_primary_label': 'Apply for Upcoming Intake',
                    'cta_primary_url': '#enroll',
                    'cta_secondary_label': 'WhatsApp Registrar',
                    'cta_secondary_url': 'https://wa.me/254795005029?text=Hi%20Legend%20K%20Beauty%20Academy,%20I%20am%20interested%20in%20enrolling%20for%20your%20upcoming%20classes.',
                    'image_url': acad_hero_img,
                    'image_alt': 'Legend K Beauty Academy Training Studio in Roysambu',
                    'display_order': 1,
                },
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_why',
                    'section_label': 'Academy Section 2: Why Choose Legend K Academy',
                    'subtitle': 'Excellence in Beauty Education',
                    'heading': 'Why Choose Legend K Beauty Academy',
                    'body_text': (
                        "We don't just teach theory. We train future salon owners, top-earning nail technicians, "
                        "and independent beauty artists ready to dominate the luxury market."
                    ),
                    'display_order': 2,
                },
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_courses',
                    'section_label': 'Academy Section 3: Courses, Curriculum & Tuition',
                    'subtitle': 'Professional Certification Programs',
                    'heading': 'Courses, Curriculum & Tuition',
                    'body_text': (
                        'Select your specialty or combine programs for comprehensive salon mastery. All courses include '
                        'hands-on studio equipment access, live model sessions, and lifetime alumni support.'
                    ),
                    'cta_primary_label': 'Enroll in this Program',
                    'cta_primary_url': '#enroll',
                    'display_order': 3,
                },
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_campus_life',
                    'section_label': 'Academy Section 4: Life at Legend K Academy',
                    'subtitle': 'Student Experience & Activities',
                    'heading': 'Life at Legend K Academy',
                    'body_text': (
                        'Discover what everyday training looks like in our studio. From interactive practical workshops '
                        'and live trainer demos to workstation mastery and graduation ceremonies.'
                    ),
                    'display_order': 4,
                },
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_gallery',
                    'section_label': 'Academy Section 5: Interactive Academy Gallery Carousel',
                    'subtitle': 'Student Artistry & Campus Showcase',
                    'heading': 'Academy Gallery',
                    'body_text': (
                        'Swipe through our interactive carousel to view practical sessions, student transformations, '
                        'live demonstrations, and graduation ceremonies.'
                    ),
                    'display_order': 5,
                },
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_enroll',
                    'section_label': 'Academy Section 6: Online Enrollment Portal',
                    'subtitle': 'Step Into Your Future',
                    'heading': 'Legend K Beauty Academy Enrollment Portal',
                    'body_text': (
                        'Fill out the application below to secure your intake slot. Your registration is saved directly '
                        'into our student portal, and you will receive instant confirmation.'
                    ),
                    'cta_primary_label': 'Submit Application & Reserve Intake Slot',
                    'cta_primary_url': '#enroll',
                    'display_order': 6,
                },
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_reviews',
                    'section_label': 'Academy Section 7: Alumni Reviews & Testimonials',
                    'subtitle': 'Student Success Stories',
                    'heading': 'Hear From Our Graduates',
                    'body_text': (
                        'See how alumni from Legend K Beauty Academy went from zero experience to thriving beauty '
                        'entrepreneurs and VIP artists.'
                    ),
                    'display_order': 7,
                },
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_faq',
                    'section_label': 'Academy Section 8: Frequently Asked Questions',
                    'subtitle': 'Got Questions?',
                    'heading': 'Frequently Asked Questions',
                    'body_text': 'Everything you need to know about enrollments, payments, equipment, and certifications.',
                    'display_order': 8,
                },
                {
                    'page_identifier': 'academy',
                    'section_key': 'acad_contact',
                    'section_label': 'Academy Section 9: Campus Location & Contact',
                    'subtitle': 'Visit Our Studio Campus',
                    'heading': 'Contact Legend K Beauty Academy',
                    'body_text': 'Directly adjacent to Joe’s Nails Bar at Joari Building, Lumumba Drive, Roysambu, Nairobi.',
                    'cta_primary_label': 'Book a Campus Tour with Advisor',
                    'cta_primary_url': 'https://wa.me/254795005029?text=Hi%20Legend%20K%20Beauty%20Academy,%20I%20would%20like%20to%20visit%20the%20campus%20for%20a%20tour.',
                    'display_order': 9,
                },
                # BLOG LISTING HEADER SECTION
                {
                    'page_identifier': 'blog',
                    'section_key': 'blog_hero',
                    'section_label': 'Blog Page Hero & Intro Banner',
                    'subtitle': "Joe's Nails Bar & Legend K Academy Editorial",
                    'heading': 'Luxury Beauty & Nail Artistry Journal',
                    'body_text': (
                        'Discover expert nail care guides, lash extension secrets, microshading aftercare, and '
                        'professional beauty career advice curated by our master educators in Roysambu, Nairobi.'
                    ),
                    'cta_primary_label': 'Book Salon Session',
                    'cta_primary_url': '/#booking-section',
                    'cta_secondary_label': 'Explore Beauty Academy',
                    'cta_secondary_url': '/academy.html',
                    'display_order': 1,
                },
            ]
            for sdata in sections:
                PageContentSection.objects.create(**sdata)

        # 5. Seed ManagedImage for all existing images in db.json and core assets (Requirement 5)
        if ManagedImage.objects.count() == 0:
            db = read_db()
            # Hero & core assets
            register_or_update_managed_image(
                image_url=db.get('settings', {}).get('mainHeroImage', '/assets/beauty_salon_hero.png'),
                title="Homepage Main Hero Banner",
                alt_text="Joe's Nails Bar Luxury Salon Hero Banner at Joari Building, Lumumba Drive, Roysambu",
                usage_context='hero',
                source_reference='settings:mainHeroImage',
            )
            acad_media = db.get('academy_media', {})
            if acad_media.get('homeImage'):
                register_or_update_managed_image(
                    image_url=acad_media['homeImage'],
                    title="Legend K Academy Homepage Showcase Photo",
                    alt_text="Legend K Beauty Academy Students in Practical Training Studio",
                    usage_context='hero',
                    source_reference='academy_media:homeImage',
                )
            if acad_media.get('heroImage'):
                register_or_update_managed_image(
                    image_url=acad_media['heroImage'],
                    title="Legend K Academy Portal Hero Studio Photo",
                    alt_text="Legend K Beauty Academy Luxury Training Studio Interior in Roysambu",
                    usage_context='hero',
                    source_reference='academy_media:heroImage',
                )
            if acad_media.get('kitImage'):
                register_or_update_managed_image(
                    image_url=acad_media['kitImage'],
                    title="Professional Studio Training Equipment & Workstations",
                    alt_text="Commercial Nail Tech, Lash Artistry and PMU Studio Training Equipment at Legend K Academy",
                    usage_context='site_asset',
                    source_reference='academy_media:kitImage',
                )

            # Services
            for srv in db.get('services', []):
                if srv.get('image'):
                    register_or_update_managed_image(
                        image_url=srv['image'],
                        title=srv.get('title', 'Salon Service'),
                        alt_text=srv.get('altText') or f"{srv.get('title', 'Beauty Service')} at Joe's Nails Bar Roysambu",
                        usage_context='service',
                        source_reference=f"service:{srv.get('id')}",
                    )

            # Salon Gallery
            for gal in db.get('gallery', []):
                if gal.get('image'):
                    srv_title = gal.get('service') or gal.get('title') or 'Nail & Beauty Design'
                    register_or_update_managed_image(
                        image_url=gal['image'],
                        title=srv_title,
                        alt_text=gal.get('altText') or f"{srv_title} — {gal.get('description') or 'Client Portfolio at Joe’s Nails Bar'}",
                        usage_context='gallery',
                        source_reference=f"gallery:{gal.get('id')}",
                    )

            # Academy Courses
            for crs in db.get('academy_courses', []):
                if crs.get('image'):
                    register_or_update_managed_image(
                        image_url=crs['image'],
                        title=crs.get('name', 'Academy Course'),
                        alt_text=crs.get('altText') or f"{crs.get('name', 'Beauty Course')} at Legend K Beauty Academy Nairobi",
                        usage_context='academy_course',
                        source_reference=f"academy_course:{crs.get('id')}",
                    )

            # Academy Gallery Carousel
            for agal in db.get('academy_gallery', []):
                if agal.get('image'):
                    register_or_update_managed_image(
                        image_url=agal['image'],
                        title=agal.get('title', 'Academy Carousel Photo'),
                        alt_text=agal.get('altText') or f"{agal.get('title', 'Academy Workshop')} — {agal.get('categoryLabel', 'Legend K Beauty Academy')}",
                        usage_context='carousel',
                        source_reference=f"academy_gallery:{agal.get('id')}",
                    )

        # 6. Seed FAQs for Academy and Homepage (Requirement 7.3)
        if FAQItem.objects.count() == 0:
            academy_faqs = [
                (
                    "Do I need any prior experience or qualifications to enroll?",
                    "No prior experience is required! All of our masterclasses start from fundamental sanitation, hand posture, tool mechanics, and core concepts before progressing to advanced salon artistry.",
                ),
                (
                    "Are payment installments allowed for tuition?",
                    "Yes! We offer flexible installment plans. You can pay a 50% deposit upon registration to secure your intake slot and begin your practical studio classes, with the balance payable across your training weeks.",
                ),
                (
                    "Are training tools and products provided during my practical classes?",
                    "Yes! All professional studio equipment, UV/LED lamps, electric e-file drills, Kolinsky brushes, acrylic systems, lash trays, PMU machines, and sanitizing supplies are provided for your use during practical training sessions at the academy. We also guide students on sourcing personal salon gear at wholesale supplier rates.",
                ),
                (
                    "What certificate will I receive upon completing the course?",
                    "You will graduate with an official Certificate of Professional Mastery from Legend K Beauty Academy, certifying your practical hours and techniques for employment or licensing your own salon.",
                ),
                (
                    "Where is Legend K Beauty Academy physically located?",
                    "We are conveniently located at Joari Building along Lumumba Drive in Roysambu, Nairobi — right alongside our sister luxury salon Joe's Nails Bar. Safe parking and easy public transit access are available.",
                ),
            ]
            for idx, (q, a) in enumerate(academy_faqs, start=1):
                FAQItem.objects.create(
                    target_type='page',
                    page_identifier='academy',
                    question=q,
                    answer=a,
                    display_order=idx,
                    is_active=True,
                    include_in_schema=True,
                )

            home_faqs = [
                (
                    "How does the Joe's Nails Bar Loyal Club 5% discount work?",
                    "Every time you visit Joe's Nails Bar, simply check in with your name and WhatsApp phone number on our Loyal Club form. On your 5th visit, you automatically unlock a 5% VIP loyalty discount on your services, plus special birthday week treats!",
                ),
                (
                    "Where is Joe's Nails Bar located and what are your opening hours?",
                    "We are located at Joari Building along Lumumba Drive in Roysambu, Nairobi. Our salon is open Monday through Saturday from 8:00 AM to 10:00 PM.",
                ),
                (
                    "How long do Gel X nail extensions and ombré microshading last?",
                    "Our premium Gel X soft gel extensions last 3 to 4+ weeks without lifting or chipping when applied with our Russian dry manicure prep. Our semi-permanent Ombré Microshading brows last 18 to 24 months with proper aftercare.",
                ),
                (
                    "Can I book an appointment online before visiting?",
                    "Yes! Use our online Booking Portal on the homepage to select your preferred date and 2-hour session slot, or message our reservation desk directly on WhatsApp at 0795 005 029.",
                ),
            ]
            for idx, (q, a) in enumerate(home_faqs, start=1):
                FAQItem.objects.create(
                    target_type='page',
                    page_identifier='home',
                    question=q,
                    answer=a,
                    display_order=idx,
                    is_active=True,
                    include_in_schema=True,
                )

        # 7. Seed Blog Categories & Initial Published Blog Posts (Requirement 3)
        if BlogCategory.objects.count() == 0:
            cat_nails = BlogCategory.objects.create(
                name="Nail Artistry & Gel X",
                slug="nail-artistry-gel-x",
                description="Expert guides on Gel X extensions, acrylic sculpting, builder gel, and nail health.",
                display_order=1,
            )
            cat_lashes_brows = BlogCategory.objects.create(
                name="Lashes & PMU Brows",
                slug="lashes-pmu-brows",
                description="Everything about classic & volume eyelash extensions, ombré microshading, and lip blush PMU.",
                display_order=2,
            )
            cat_academy = BlogCategory.objects.create(
                name="Beauty Academy & Career",
                slug="beauty-academy-career",
                description="Career guides, salon startup tips, and training insights from Legend K Beauty Academy.",
                display_order=3,
            )

            if BlogPost.objects.count() == 0:
                post1 = BlogPost.objects.create(
                    title="The Complete Guide to Gel X Nail Extensions in Nairobi: Why VIP Clients Love Them",
                    slug="complete-guide-gel-x-nail-extensions-nairobi",
                    meta_title="Gel X Nail Extensions in Nairobi: Benefits, Cost & Aftercare | Joe's Nails Bar",
                    meta_description=(
                        "Discover why Gel X soft gel nail extensions are the top luxury nail treatment at Joe's Nails Bar "
                        "in Roysambu, Nairobi. Compare Gel X vs acrylics, pricing, and retention tips."
                    ),
                    h1_heading="The Complete Guide to Gel X Nail Extensions in Nairobi: Why VIP Clients Love Them",
                    featured_image="/uploads/upload-1791450482946-560.jpg",
                    featured_image_alt="Luxury Chrome Gel X Nail Extensions sculpted at Joe's Nails Bar in Roysambu, Nairobi",
                    category=cat_nails,
                    author_name="Joe's Nails Bar Master Techs",
                    status='published',
                    published_at=timezone.now(),
                    is_featured=True,
                    excerpt=(
                        "Looking for lightweight, natural-feeling nail extensions that last up to 4 weeks without damaging "
                        "your natural nail bed? Discover why Gel X is Nairobi's most requested nail service."
                    ),
                    content=(
                        "<h2>What Are Gel X Soft Gel Nail Extensions?</h2>"
                        "<p>At <strong>Joe's Nails Bar</strong> at Joari Building, Lumumba Drive, Roysambu, <strong>Gel X nail extensions</strong> "
                        "have become our most requested signature nail service. Unlike traditional hard acrylics that require "
                        "monomer liquid and heavy filing, Gel X utilizes full-coverage soft gel tips cured directly over a "
                        "flexible builder gel base after precision Russian dry cuticle preparation.</p>"
                        "<h3>Top 5 Benefits of Choosing Gel X Extensions</h3>"
                        "<ul>"
                        "<li><strong>Zero Odor &amp; Non-Damaging:</strong> Formulated from 100% soft gel without harsh methyl methacrylate (MMA) monomers.</li>"
                        "<li><strong>Feather-Light Comfort:</strong> Flexible apex architecture that moves naturally with your nail bed.</li>"
                        "<li><strong>3 to 4+ Weeks Retention:</strong> When paired with our e-file cuticle prep, Gel X stays chip-free for weeks.</li>"
                        "<li><strong>Flawless Shape Consistency:</strong> Available in Almond, Coffin, Square, Stiletto, and Short Natural silhouettes.</li>"
                        "<li><strong>Gentle Soak-Off Removal:</strong> Soaks off cleanly in acetone without prying or thinning your natural nails.</li>"
                        "</ul>"
                        "<h2>Gel X vs. Traditional Acrylics: Comparison Table</h2>"
                        "<table>"
                        "<thead><tr><th>Feature</th><th>Gel X Extensions</th><th>Traditional Acrylics</th></tr></thead>"
                        "<tbody>"
                        "<tr><td>Feel &amp; Weight</td><td>Ultra-light &amp; flexible</td><td>Firm &amp; structured</td></tr>"
                        "<tr><td>Application Time</td><td>60 – 75 Minutes</td><td>90 – 120 Minutes</td></tr>"
                        "<tr><td>Price at Joe's Nails Bar</td><td>KSh 2,000</td><td>KSh 2,000 – 2,500</td></tr>"
                        "<tr><td>Natural Nail Health</td><td>Preserves nail plate strength</td><td>Requires careful professional removal</td></tr>"
                        "</tbody>"
                        "</table>"
                        "<blockquote>“Beauty is our passion, Perfection is our promise. Proper cuticle prep and apex balance "
                        "are the secrets to a 4-week Gel X set.” — Joe's Nails Bar Lead Nail Educator</blockquote>"
                        "<h3>Essential Aftercare Tips for Maximum Retention</h3>"
                        "<ol>"
                        "<li>Apply nourishing cuticle oil daily to keep the surrounding skin supple and prevent lifting.</li>"
                        "<li>Wear protective gloves when washing dishes or handling household cleaning agents.</li>"
                        "<li>Never use your nail extensions as tools to open cans; use the pads of your fingers instead.</li>"
                        "<li>Schedule a professional infill or soak-off at <strong>Joe's Nails Bar</strong> every 3 to 4 weeks.</li>"
                        "</ol>"
                        "<p>Ready to experience flawless nails? <a href=\"/#booking-section\">Book your Gel X appointment online</a> "
                        "or remember to check in with our <a href=\"/#loyal-club\">Loyal Club</a> to earn 5% off on your 5th visit!</p>"
                    ),
                )
                FAQItem.objects.create(
                    target_type='blog_post',
                    blog_post=post1,
                    question="How much do Gel X nail extensions cost at Joe's Nails Bar?",
                    answer="A full set of Gel X nail extensions at Joe's Nails Bar in Roysambu costs KSh 2,000, including Russian dry cuticle preparation, custom shaping, and gel polish finish.",
                    display_order=1,
                    is_active=True,
                    include_in_schema=True,
                )

                BlogPost.objects.create(
                    title="Ombré Microshading & Lip Blush PMU: What to Expect Before & After Your Session",
                    slug="ombre-microshading-lip-blush-pmu-guide-nairobi",
                    meta_title="Ombré Microshading & Lip Blush PMU Guide in Nairobi | Joe's Nails Bar",
                    meta_description=(
                        "Learn how semi-permanent Ombré Microshading eyebrows and Lip Blush PMU work, healing stages, "
                        "dark lip neutralization, and pricing in Nairobi at Joe's Nails Bar."
                    ),
                    h1_heading="Ombré Microshading & Lip Blush PMU: What to Expect Before & After Your Session",
                    featured_image="/uploads/upload-1791449951236-799.jpg",
                    featured_image_alt="Gradient Ombré Microshading Eyebrows performed at Joe's Nails Bar Nairobi",
                    category=cat_lashes_brows,
                    author_name="Legend K PMU Specialists",
                    status='published',
                    published_at=timezone.now(),
                    excerpt=(
                        "Wake up every morning with symmetrically mapped powder brows and naturally rosy, defined lips. "
                        "Here is everything you need to know about our semi-permanent cosmetic treatments."
                    ),
                    content=(
                        "<h2>Why Ombré Microshading Outperforms Traditional Microblading</h2>"
                        "<p>Unlike microblading—which uses a manual blade to create hair-like cuts that can blur on oily or "
                        "melanin-rich skin—<strong>Ombré Microshading</strong> uses a precision wireless rotary PMU machine to "
                        "deposit microscopic pixel dots of pigment into the upper dermal layer. The result is a soft, "
                        "airy makeup-powder gradient that heals crisply on all skin types.</p>"
                        "<h3>The 4-Step Golden Ratio Mapping Process</h3>"
                        "<ol>"
                        "<li><strong>Facial Bone Structure Analysis:</strong> We use golden ratio calipers and mapping string to design brows tailored to your eyes and cheekbones.</li>"
                        "<li><strong>Topical Numbing Comfort:</strong> Medical-grade topical anesthetic ensures a calm, virtually painless session.</li>"
                        "<li><strong>Custom Pigment Blending:</strong> Warm and neutral organic pigments selected specifically for your skin undertone.</li>"
                        "<li><strong>Pixel Gradient Shading:</strong> Denser definition at the tail transitioning into a soft, natural mist at the front bulb.</li>"
                        "</ol>"
                        "<h2>Lip Blush PMU &amp; Dark Lip Neutralization</h2>"
                        "<p>Our <strong>Lip Blush PMU</strong> treatment (KSh 15,000) restores youthful symmetry to the Cupid's bow "
                        "and neutralizes cool or hyperpigmented tones in melanin-rich lips into a soft coral, rose, or nude tint "
                        "that lasts 2 to 3 years.</p>"
                        "<p>Interested in booking a consultation or learning PMU artistry professionally? "
                        "<a href=\"/#booking-section\">Reserve a salon session</a> or explore our accredited "
                        "<a href=\"/academy.html#courses\">Semi-Permanent PMU Masterclasses at Legend K Beauty Academy</a>.</p>"
                    ),
                )

                BlogPost.objects.create(
                    title="How to Launch a Thriving Nail & Beauty Career in Kenya with Legend K Beauty Academy",
                    slug="how-to-launch-nail-beauty-career-kenya-legend-k-academy",
                    meta_title="Start a Nail & Lash Career in Kenya | Legend K Beauty Academy Roysambu",
                    meta_description=(
                        "Step-by-step guide to becoming a certified nail technician, lash artist, or PMU specialist in Kenya. "
                        "Learn about hands-on studio training and career mentorship at Legend K Beauty Academy."
                    ),
                    h1_heading="How to Launch a Thriving Nail & Beauty Career in Kenya with Legend K Beauty Academy",
                    featured_image="/uploads/upload-1791448370074-541.jpg",
                    featured_image_alt="Graduating students holding accredited diplomas at Legend K Beauty Academy Nairobi",
                    category=cat_academy,
                    author_name="Legend K Academy Deans",
                    status='published',
                    published_at=timezone.now(),
                    excerpt=(
                        "From mastering Russian dry manicures and volume lash fans to practicing on live models "
                        "and pricing your services—here is how our graduates build profitable beauty businesses."
                    ),
                    content=(
                        "<h2>Why Practical Studio Training Is the Fastest Path to Financial Independence</h2>"
                        "<p>The luxury beauty industry in Nairobi is booming, with high demand for skilled nail technicians, "
                        "volume lash stylists, and semi-permanent makeup artists. At <strong>Legend K Beauty Academy</strong> "
                        "(affiliated with <strong>Joe's Nails Bar</strong> in Roysambu), our curriculum is built around 100% "
                        "practical studio execution rather than passive classroom theory.</p>"
                        "<h3>What Every Enrolled Student Receives</h3>"
                        "<ul>"
                        "<li><strong>Full Studio Equipment Access:</strong> Train directly with professional UV/LED curing lamps, electric e-file drills, monomers, acrylics, wireless PMU machines, and lash workstations provided during class.</li>"
                        "<li><strong>Live Model Practice:</strong> Build real client confidence under 1-on-1 master educator supervision.</li>"
                        "<li><strong>Salon Business &amp; Social Media Coaching:</strong> Learn how to shoot high-converting TikTok and Instagram reels, price your menu, and retain VIP clients.</li>"
                        "<li><strong>Recognized Diploma Certification:</strong> Graduate ready to work in top salons or launch your own beauty studio.</li>"
                        "</ul>"
                        "<p>Ready to enroll in our next intake? <a href=\"/academy.html#enroll\">Apply online at the Legend K Beauty Academy Portal</a> today!</p>"
                    ),
                )

        # 8. Seed Initial Dynamic Pages (Requirement 4)
        if DynamicPage.objects.count() == 0:
            page_services = DynamicPage.objects.create(
                title="Gel X Nails & Luxury Lash Extensions in Roysambu",
                slug="gel-x-nails-lashes-roysambu",
                template_style='salon',
                meta_title="Best Gel X Nails & Eyelash Extensions in Roysambu, Nairobi | Joe's Nails Bar",
                meta_description=(
                    "Visit Joe's Nails Bar at Joari Building, Lumumba Drive, Roysambu for Nairobi's best Gel X nail extensions, builder gel, "
                    "Russian volume lashes, ombré microshading, and bridal makeup. Book online today!"
                ),
                h1_heading="Premier Gel X Nails, Lash Extensions & Microshading in Roysambu",
                subtitle="Joari Building • Lumumba Drive • Roysambu, Nairobi",
                featured_image="/uploads/upload-1791452714588-242.jpg",
                featured_image_alt="Signature Gel X Nail Extensions and Lash Styling at Joe's Nails Bar Roysambu",
                excerpt=(
                    "Conveniently located at Joari Building along Lumumba Drive in Roysambu, Joe's Nails Bar delivers 5-star nail artistry, "
                    "custom eyelash extensions, semi-permanent brows, and VIP loyalty rewards."
                ),
                content=(
                    "<h2>Experience Nairobi's Gold Standard in Nail &amp; Lash Artistry</h2>"
                    "<p>Whether you are preparing for a wedding, refreshing your monthly signature set, or treating yourself "
                    "to a relaxing spa pedicure, <strong>Joe's Nails Bar</strong> combines hospital-grade sterilization with "
                    "trend-setting aesthetics.</p>"
                    "<h3>Our Most Popular Roysambu Salon Treatments</h3>"
                    "<ul>"
                    "<li><strong>Gel X &amp; Gumgel Extensions (KSh 2,000 – 2,500):</strong> Custom sculpted lengths with chrome, French tip, or 3D crystal art.</li>"
                    "<li><strong>Builder Gel &amp; Plain Gel Overlays (KSh 500 – 1,000):</strong> Strength and mirror shine for natural nails.</li>"
                    "<li><strong>Classic &amp; Russian Volume Lashes (KSh 1,000 – 2,000):</strong> Lightweight, eye-opening lash mapping customized to your eye shape.</li>"
                    "<li><strong>Ombré Microshading &amp; Lip Blush PMU (KSh 4,000 – 15,000):</strong> Long-lasting semi-permanent beauty by certified specialists.</li>"
                    "</ul>"
                    "<h3>Why Clients Across Thika Road &amp; Roysambu Choose Us</h3>"
                    "<p>Every guest enjoys complimentary high-speed WiFi, refreshments, and automatic enrollment in our "
                    "<strong>Loyal Club</strong>—giving you a <strong>5% discount on every 5th visit</strong> plus exclusive birthday treats.</p>"
                ),
                cta_primary_label="Book Your Session Now",
                cta_primary_url="/#booking-section",
                cta_secondary_label="Join VIP Loyal Club",
                cta_secondary_url="/#loyal-club",
                status='published',
                schema_type='Service',
                show_in_nav=False,
                nav_label="Roysambu Studio",
                nav_order=20,
                show_in_footer=True,
                footer_label="Gel X & Lashes Roysambu",
                footer_column='quick_links',
                footer_order=10,
            )
            FAQItem.objects.create(
                target_type='dynamic_page',
                dynamic_page=page_services,
                question="Do you accept walk-ins at your Roysambu salon?",
                answer="Yes, we welcome walk-in clients daily from 8:00 AM to 10:00 PM! However, booking your 2-hour slot online guarantees zero waiting time.",
                display_order=1,
                is_active=True,
                include_in_schema=True,
            )

            DynamicPage.objects.create(
                title="About Joe's Nails Bar & Legend K Beauty Academy",
                slug="about-us",
                template_style='salon',
                meta_title="About Joe's Nails Bar & Legend K Beauty Academy | Luxury Salon Nairobi",
                meta_description=(
                    "Learn the story behind Joe's Nails Bar and Legend K Beauty Academy at Joari Building, Lumumba Drive, Roysambu. "
                    "Discover our commitment to luxury beauty, hygiene, and empowering beauty entrepreneurs."
                ),
                h1_heading="About Joe's Nails Bar & Legend K Beauty Academy",
                subtitle="Our Story • Luxury Artistry & Accredited Education",
                featured_image="/assets/beauty_salon_hero.png",
                featured_image_alt="Inside Joe's Nails Bar and Legend K Beauty Academy in Roysambu, Nairobi",
                excerpt=(
                    "Founded with the mission to elevate beauty standards and empower the next generation of nail and "
                    "beauty professionals across Kenya."
                ),
                content=(
                    "<h2>Where Luxury Beauty Meets Professional Mastery</h2>"
                    "<p><strong>Joe's Nails Bar</strong> was established in Roysambu, Nairobi with a clear promise: "
                    "<em>“Beauty is our passion, Perfection is our promise.”</em> Over the years, we have served over 1,000+ "
                    "happy clients with precision nail technology, eyelash extensions, eyebrow microshading, and professional makeup.</p>"
                    "<h2>Empowering Entrepreneurs Through Legend K Beauty Academy</h2>"
                    "<p>Recognizing the need for practical, hands-on beauty education in Kenya, we launched "
                    "<strong>Legend K Beauty Academy</strong> right alongside our flagship salon. Our students train in a real, "
                    "high-energy luxury salon environment with live models and salon business mentorship, graduating ready to earn immediately.</p>"
                ),
                cta_primary_label="Book a Salon Appointment",
                cta_primary_url="/#booking-section",
                cta_secondary_label="Explore Academy Courses",
                cta_secondary_url="/academy.html",
                status='published',
                schema_type='AboutPage',
                show_in_nav=False,
                nav_label="About Us",
                nav_order=30,
                show_in_footer=True,
                footer_label="About Us",
                footer_column='quick_links',
                footer_order=15,
            )

        # 9. Seed SchemaMarkupConfig (Requirement 7.1)
        if SchemaMarkupConfig.objects.count() == 0:
            local_biz_schema = {
                "@context": "https://schema.org",
                "@type": "BeautySalon",
                "name": biz.business_name,
                "alternateName": biz.secondary_brand_name,
                "description": biz.business_description,
                "url": "https://joesnailsparlour.co.ke",
                "telephone": biz.phone_number,
                "email": biz.email_address,
                "priceRange": biz.price_range,
                "image": "https://joesnailsparlour.co.ke/assets/beauty_salon_hero.png",
                "address": {
                    "@type": "PostalAddress",
                    "streetAddress": biz.physical_address,
                    "addressLocality": biz.city,
                    "addressCountry": "KE",
                },
                "geo": {
                    "@type": "GeoCoordinates",
                    "latitude": "-1.2195",
                    "longitude": "36.8882",
                },
                "openingHoursSpecification": [
                    {
                        "@type": "OpeningHoursSpecification",
                        "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
                        "opens": "08:00",
                        "closes": "22:00",
                    }
                ],
                "sameAs": biz.get_social_profiles_list(),
            }
            SchemaMarkupConfig.objects.create(
                name="Joe's Nails Bar — Global LocalBusiness / BeautySalon Schema",
                schema_type='LocalBusiness',
                target_scope='global',
                schema_json=json.dumps(local_biz_schema, indent=2),
                auto_sync_business_info=True,
                is_active=True,
            )

            website_schema = {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": biz.business_name,
                "alternateName": "Legend K Beauty Academy",
                "url": "https://joesnailsparlour.co.ke",
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": "https://joesnailsparlour.co.ke/blog/?q={search_term_string}",
                    "query-input": "required name=search_term_string",
                },
            }
            SchemaMarkupConfig.objects.create(
                name="Global WebSite & SearchAction Schema",
                schema_type='WebSite',
                target_scope='global',
                schema_json=json.dumps(website_schema, indent=2),
                auto_sync_business_info=True,
                is_active=True,
            )

            academy_schema = {
                "@context": "https://schema.org",
                "@type": "EducationalOrganization",
                "name": "Legend K Beauty Academy",
                "description": "Accredited Nail Technology, Lash Artistry, Ombré Microshading, Lip Blush PMU, and Makeup School in Roysambu, Nairobi.",
                "url": "https://joesnailsparlour.co.ke/academy.html",
                "telephone": biz.phone_number,
                "email": biz.email_address,
                "address": {
                    "@type": "PostalAddress",
                    "streetAddress": biz.physical_address,
                    "addressLocality": biz.city,
                    "addressCountry": "KE",
                },
            }
            SchemaMarkupConfig.objects.create(
                name="Legend K Beauty Academy — EducationalOrganization Schema",
                schema_type='EducationalOrganization',
                target_scope='academy',
                schema_json=json.dumps(academy_schema, indent=2),
                auto_sync_business_info=True,
                is_active=True,
            )

        # 10. Seed RobotsTxtConfig (Requirement 7.5)
        if not RobotsTxtConfig.objects.exists():
            RobotsTxtConfig.objects.create(
                content=(
                    "User-agent: *\n"
                    "Allow: /\n"
                    "Allow: /blog/\n"
                    "Allow: /academy.html\n"
                    "Allow: /css/\n"
                    "Allow: /js/\n"
                    "Allow: /assets/\n"
                    "Allow: /uploads/\n"
                    "Disallow: /admin.html\n"
                    "Disallow: /django-admin/\n"
                    "Disallow: /api/\n\n"
                    "Sitemap: https://joesnailsparlour.co.ke/sitemap.xml\n"
                ),
                auto_append_sitemap=True,
                updated_by="System Default",
            )

        # 11. Seed GlobalTrackingCode (Requirement 7.2)
        if not GlobalTrackingCode.objects.exists():
            GlobalTrackingCode.objects.create(
                is_enabled=True,
                updated_by="System Default",
            )

        _seed_completed = True
    except Exception as exc:
        print(f"[SEO Seeder] Notice during seed check: {exc}")
