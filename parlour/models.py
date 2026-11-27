import json
import math
import re
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone
from django.utils.text import slugify


def invalidate_seo_cache():
    """Clear public SEO/content caches whenever any SEO or CMS model changes."""
    try:
        cache.clear()
    except Exception:
        pass


class BusinessInfo(models.Model):
    """
    Centralized Business Information Manager (Requirement 7.6).
    Reusable across all website pages, templates, footer, contact sections,
    and automatically injected into Organization / LocalBusiness / EducationalOrganization JSON-LD.
    """
    business_name = models.CharField(max_length=200, default="Joe's Nails Parlour")
    secondary_brand_name = models.CharField(max_length=200, default="Legend K Beauty Academy", blank=True)
    tagline = models.CharField(
        max_length=300,
        default="Beauty is our passion, Perfection is our promise.",
        blank=True,
    )
    business_description = models.TextField(
        default=(
            "Experience premium luxury beauty at Joe's Nails Bar at Joari Building, Lumumba Drive, Roysambu, Nairobi. "
            "Specializing in Gel X Nail Extensions, Acrylics, Eyelash Extensions, Ombré Microshading, "
            "Lip Blush PMU, Facials, and Glam Makeup, plus accredited beauty courses at Legend K Beauty Academy."
        )
    )
    physical_address = models.CharField(max_length=300, default="Joari Building, Lumumba Drive, Roysambu, Nairobi")
    street_landmark = models.CharField(max_length=300, default="Roysambu, Lumumba Drive • Joari Building", blank=True)
    city = models.CharField(max_length=100, default="Nairobi")
    country = models.CharField(max_length=100, default="Kenya")
    country_code = models.CharField(max_length=10, default="KE")
    phone_number = models.CharField(max_length=50, default="0795005029")
    secondary_phone = models.CharField(max_length=50, default="0743226071", blank=True)
    whatsapp_number = models.CharField(max_length=50, default="254795005029", blank=True)
    email_address = models.EmailField(default="info@joesnailsparlour.co.ke")
    website_url = models.URLField(default="https://joesnailsparlour.co.ke", blank=True)
    opening_hours = models.CharField(max_length=250, default="Monday - Sunday: 8:00 AM - 10:00 PM")
    academy_opening_hours = models.CharField(max_length=250, default="Monday – Saturday: 8:30 AM – 6:30 PM", blank=True)
    price_range = models.CharField(max_length=100, default="KSh 150 - KSh 85,000", blank=True)
    logo_url = models.CharField(max_length=500, default="/assets/beauty_salon_hero.png", blank=True)
    logo_alt_text = models.CharField(max_length=250, default="Joe's Nails Bar & Legend K Beauty Academy Official Logo", blank=True)
    instagram_url = models.URLField(blank=True, default="https://www.instagram.com/joesnailsbar")
    facebook_url = models.URLField(blank=True, default="https://www.facebook.com/joesnailsbar")
    tiktok_url = models.URLField(blank=True, default="https://www.tiktok.com/@joesnailsbar")
    twitter_url = models.URLField(blank=True, default="")
    youtube_url = models.URLField(blank=True, default="")
    linkedin_url = models.URLField(blank=True, default="")
    google_maps_url = models.URLField(
        max_length=500,
        default="https://maps.google.com/?q=Joari+Building+Lumumba+Drive+Roysambu",
        blank=True,
    )
    latitude = models.CharField(max_length=50, default="-1.2195", blank=True)
    longitude = models.CharField(max_length=50, default="36.8882", blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Business Information"
        verbose_name_plural = "Business Information"

    def __str__(self):
        return self.business_name

    def get_social_profiles_list(self):
        urls = [
            self.instagram_url,
            self.facebook_url,
            self.tiktok_url,
            self.twitter_url,
            self.youtube_url,
            self.linkedin_url,
        ]
        return [u.strip() for u in urls if u and u.strip()]


class PageSEO(models.Model):
    """
    Individual Page SEO Settings (Requirement 2.1).
    Controls meta title, meta description, custom H1, OG tags, Twitter cards,
    canonical URL, indexing/follow flags, and per-page JSON-LD for every public page.
    """
    TWITTER_CARD_CHOICES = [
        ('summary_large_image', 'Summary Card with Large Image'),
        ('summary', 'Summary Card'),
    ]
    SCHEMA_TYPE_CHOICES = [
        ('BeautySalon', 'BeautySalon / LocalBusiness'),
        ('LocalBusiness', 'LocalBusiness'),
        ('Organization', 'Organization'),
        ('EducationalOrganization', 'EducationalOrganization (Academy)'),
        ('WebSite', 'WebSite'),
        ('WebPage', 'WebPage'),
        ('CollectionPage', 'CollectionPage (Blog Listing)'),
        ('Service', 'Service'),
        ('FAQPage', 'FAQPage'),
    ]

    page_identifier = models.SlugField(max_length=100, unique=True, help_text="Unique page key e.g. 'home', 'academy', 'blog'")
    page_name = models.CharField(max_length=200, help_text="Human readable page name")
    page_path = models.CharField(max_length=255, unique=True, help_text="Public URL path e.g. '/', '/academy.html', '/blog/'")
    meta_title = models.CharField(max_length=255, blank=True, help_text="SEO Page Title (<title>)")
    meta_description = models.TextField(blank=True, help_text="Meta Description (recommended 150-160 chars)")
    meta_keywords = models.CharField(max_length=500, blank=True, help_text="Comma-separated SEO keywords")
    custom_h1 = models.CharField(max_length=300, blank=True, help_text="Custom H1 heading displayed on the page")
    canonical_url = models.CharField(max_length=500, blank=True, help_text="Canonical URL (leave blank for automatic self-canonical)")
    og_title = models.CharField(max_length=255, blank=True, help_text="Open Graph Title (defaults to Meta Title)")
    og_description = models.TextField(blank=True, help_text="Open Graph Description (defaults to Meta Description)")
    og_image = models.CharField(max_length=500, blank=True, help_text="Open Graph Social Sharing Image URL")
    og_image_alt = models.CharField(max_length=300, blank=True, help_text="Alt text for Open Graph image")
    og_type = models.CharField(max_length=50, default='website')
    twitter_card_type = models.CharField(max_length=50, choices=TWITTER_CARD_CHOICES, default='summary_large_image')
    twitter_title = models.CharField(max_length=255, blank=True, help_text="Twitter/X Title (defaults to OG/Meta Title)")
    twitter_description = models.TextField(blank=True, help_text="Twitter/X Description (defaults to OG/Meta Description)")
    twitter_image = models.CharField(max_length=500, blank=True, help_text="Twitter/X Image URL (defaults to OG Image)")
    twitter_image_alt = models.CharField(max_length=300, blank=True, help_text="Alt text for Twitter/X Image")
    index_page = models.BooleanField(default=True, help_text="Allow search engines to index this page (index vs noindex)")
    follow_links = models.BooleanField(default=True, help_text="Allow search engines to follow links on this page (follow vs nofollow)")
    auto_schema_type = models.CharField(max_length=60, choices=SCHEMA_TYPE_CHOICES, default='BeautySalon')
    custom_schema_json = models.TextField(blank=True, help_text="Optional custom JSON-LD structured data for this page")
    sitemap_priority = models.FloatField(default=0.9)
    sitemap_changefreq = models.CharField(max_length=30, default='weekly')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Page SEO Setting"
        verbose_name_plural = "Page SEO Settings"
        ordering = ['page_path']

    def __str__(self):
        return f"{self.page_name} ({self.page_path})"

    def clean(self):
        if self.custom_schema_json and self.custom_schema_json.strip():
            try:
                json.loads(self.custom_schema_json)
            except ValueError as exc:
                raise ValidationError({'custom_schema_json': f"Invalid JSON-LD format: {exc}"})

    def get_robots_content(self):
        idx = 'index' if self.index_page else 'noindex'
        flw = 'follow' if self.follow_links else 'nofollow'
        return f"{idx}, {flw}"

    def get_effective_title(self, default_title="Joe's Nails Bar | Premium Luxury Beauty Salon"):
        return (self.meta_title or '').strip() or default_title

    def get_effective_description(self, default_desc=""):
        return (self.meta_description or '').strip() or default_desc

    def get_effective_og_title(self):
        return (self.og_title or '').strip() or self.get_effective_title()

    def get_effective_og_description(self):
        return (self.og_description or '').strip() or self.get_effective_description()

    def get_effective_twitter_title(self):
        return (self.twitter_title or '').strip() or self.get_effective_og_title()

    def get_effective_twitter_description(self):
        return (self.twitter_description or '').strip() or self.get_effective_og_description()

    def get_effective_twitter_image(self):
        return (self.twitter_image or '').strip() or (self.og_image or '').strip()


class PageContentSection(models.Model):
    """
    Page Content Editor (Requirement 2.2).
    Allows administrators to edit main page headings, section headings, subheadings,
    paragraphs, descriptive text, button labels, button destination URLs, calls to action,
    and image descriptions/alt text for existing website sections without modifying HTML or Python code.
    """
    page_identifier = models.CharField(max_length=100, db_index=True, help_text="e.g. 'home', 'academy', 'blog'")
    section_key = models.CharField(max_length=100, db_index=True, help_text="e.g. 'hero', 'academy_promo', 'loyal_club', 'services'")
    section_label = models.CharField(max_length=200, help_text="Friendly label in Admin Content Editor")
    subtitle = models.CharField(max_length=300, blank=True, help_text="Section subtitle or badge text")
    heading = models.CharField(max_length=350, blank=True, help_text="Main section heading (H1 / H2)")
    subheading = models.CharField(max_length=350, blank=True, help_text="Secondary heading (H3)")
    body_text = models.TextField(blank=True, help_text="Primary paragraph or descriptive content")
    secondary_text = models.TextField(blank=True, help_text="Additional paragraph, highlight note, or tagline")
    cta_primary_label = models.CharField(max_length=150, blank=True, help_text="Primary button / CTA label")
    cta_primary_url = models.CharField(max_length=500, blank=True, help_text="Primary button destination URL")
    cta_secondary_label = models.CharField(max_length=150, blank=True, help_text="Secondary button / CTA label")
    cta_secondary_url = models.CharField(max_length=500, blank=True, help_text="Secondary button destination URL")
    cta_tertiary_label = models.CharField(max_length=150, blank=True, help_text="Third button / CTA label")
    cta_tertiary_url = models.CharField(max_length=500, blank=True, help_text="Third button destination URL")
    image_url = models.CharField(max_length=500, blank=True, help_text="Section showcase image URL")
    image_alt = models.CharField(max_length=300, blank=True, help_text="Meaningful image alt text")
    extra_data_json = models.TextField(blank=True, default="{}", help_text="Structured list items or extra section fields in JSON")
    display_order = models.IntegerField(default=1)
    is_visible = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Page Content Section"
        verbose_name_plural = "Page Content Sections"
        unique_together = ('page_identifier', 'section_key')
        ordering = ['page_identifier', 'display_order', 'id']

    def __str__(self):
        return f"[{self.page_identifier}] {self.section_label}"

    def get_extra_data(self):
        if not self.extra_data_json:
            return {}
        try:
            return json.loads(self.extra_data_json)
        except Exception:
            return {}


class BlogCategory(models.Model):
    """
    Blog Category for organizing articles and category filtering on /blog/ (Requirement 3).
    """
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.TextField(blank=True)
    display_order = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Blog Category"
        verbose_name_plural = "Blog Categories"
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class BlogPost(models.Model):
    """
    Blog Post Model (Requirement 3.1, 3.2, 3.3, 3.4).
    Supports draft, published, and scheduled publication states, rich HTML content,
    full SEO metadata, featured image with alt text & WebP, author, category, and custom schema.
    """
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('scheduled', 'Scheduled for Future Publication'),
    ]
    SCHEMA_CHOICES = [
        ('BlogPosting', 'BlogPosting'),
        ('Article', 'Article'),
        ('NewsArticle', 'NewsArticle'),
    ]

    title = models.CharField(max_length=300)
    slug = models.SlugField(max_length=300, unique=True)
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.TextField(blank=True)
    meta_keywords = models.CharField(max_length=500, blank=True)
    h1_heading = models.CharField(max_length=300, blank=True, help_text="Custom H1 heading (defaults to Post Title)")
    featured_image = models.CharField(max_length=500, blank=True)
    featured_image_webp = models.CharField(max_length=500, blank=True)
    featured_image_alt = models.CharField(max_length=300, blank=True, help_text="Meaningful alt text for featured image")
    category = models.ForeignKey(BlogCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='posts')
    author_name = models.CharField(max_length=150, default="Joe's Nails Bar Editorial Team")
    author_role = models.CharField(max_length=150, default="Master Nail & Beauty Educators", blank=True)
    author_bio = models.TextField(
        blank=True,
        default="Written by the certified beauty specialists and master educators at Joe's Nails Bar & Legend K Beauty Academy in Roysambu, Nairobi.",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', db_index=True)
    published_at = models.DateTimeField(default=timezone.now, db_index=True, help_text="Publication date or scheduled future publish date")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    excerpt = models.TextField(blank=True, help_text="Short article summary displayed on blog listing cards")
    content = models.TextField(help_text="Main article rich HTML content")
    canonical_url = models.CharField(max_length=500, blank=True)
    og_title = models.CharField(max_length=255, blank=True)
    og_description = models.TextField(blank=True)
    og_image = models.CharField(max_length=500, blank=True)
    og_image_alt = models.CharField(max_length=300, blank=True)
    twitter_card_type = models.CharField(max_length=50, default='summary_large_image')
    index_post = models.BooleanField(default=True, help_text="Allow search engines to index this post")
    follow_links = models.BooleanField(default=True, help_text="Allow search engines to follow links in this post")
    schema_type = models.CharField(max_length=50, choices=SCHEMA_CHOICES, default='BlogPosting')
    custom_schema_json = models.TextField(blank=True, help_text="Optional custom JSON-LD structured data")
    reading_time_minutes = models.IntegerField(default=3)
    is_featured = models.BooleanField(default=False)
    view_count = models.IntegerField(default=0)

    class Meta:
        verbose_name = "Blog Post"
        verbose_name_plural = "Blog Posts"
        ordering = ['-published_at', '-created_at']

    def __str__(self):
        return f"{self.title} ({self.status})"

    def clean(self):
        if self.custom_schema_json and self.custom_schema_json.strip():
            try:
                json.loads(self.custom_schema_json)
            except ValueError as exc:
                raise ValidationError({'custom_schema_json': f"Invalid JSON-LD format: {exc}"})

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title) or 'blog-post'
            slug_candidate = base_slug
            counter = 1
            while BlogPost.objects.filter(slug=slug_candidate).exclude(pk=self.pk).exists():
                counter += 1
                slug_candidate = f"{base_slug}-{counter}"
            self.slug = slug_candidate

        # Auto-calculate reading time from plain text word count
        plain_text = re.sub(r'<[^>]+>', ' ', self.content or '')
        words = len(plain_text.split())
        self.reading_time_minutes = max(1, math.ceil(words / 200))

        # Auto-populate excerpt if empty
        if not self.excerpt and plain_text.strip():
            cleaned = ' '.join(plain_text.split())
            self.excerpt = cleaned[:220] + ('...' if len(cleaned) > 220 else '')

        # Auto-promote scheduled post if publish time has passed
        if self.status == 'scheduled' and self.published_at and self.published_at <= timezone.now():
            self.status = 'published'

        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"/blog/{self.slug}/"

    def is_publicly_visible(self):
        now = timezone.now()
        if self.status == 'published':
            return self.published_at <= now if self.published_at else True
        if self.status == 'scheduled' and self.published_at and self.published_at <= now:
            return True
        return False

    def get_effective_h1(self):
        return (self.h1_heading or '').strip() or self.title

    def get_effective_meta_title(self):
        return (self.meta_title or '').strip() or f"{self.title} | Joe's Nails Bar Blog"

    def get_effective_meta_description(self):
        return (self.meta_description or '').strip() or (self.excerpt or '').strip()[:160]

    def get_effective_og_image(self):
        return (self.og_image or '').strip() or (self.featured_image or '').strip() or '/assets/beauty_salon_hero.png'

    def get_effective_og_image_alt(self):
        return (self.og_image_alt or '').strip() or (self.featured_image_alt or '').strip() or self.title

    def get_robots_content(self):
        idx = 'index' if self.index_post else 'noindex'
        flw = 'follow' if self.follow_links else 'nofollow'
        return f"{idx}, {flw}"


class DynamicPage(models.Model):
    """
    Dynamic Pages Management System (Requirement 4.1 & 4.2).
    Allows administrators to create and manage public-facing landing pages, service pages,
    location pages, about pages, and campaign pages with automatic clean URLs and optional
    Main Navigation Menu / Footer integration and ordering.
    """
    STATUS_CHOICES = [
        ('draft', 'Draft (Unpublished)'),
        ('published', 'Published'),
    ]
    TEMPLATE_STYLE_CHOICES = [
        ('salon', "Joe's Nails Bar Luxury Salon Theme"),
        ('academy', 'Legend K Beauty Academy Theme'),
        ('landing', 'High-Conversion SEO Landing Page'),
    ]
    SCHEMA_TYPE_CHOICES = [
        ('Service', 'Service'),
        ('WebPage', 'WebPage'),
        ('LocalBusiness', 'LocalBusiness / Location Page'),
        ('AboutPage', 'AboutPage'),
        ('Course', 'Course / Training Program'),
        ('FAQPage', 'FAQPage'),
    ]
    FOOTER_COLUMN_CHOICES = [
        ('quick_links', 'Quick Links Column'),
        ('academy', 'Legend K Academy Column'),
        ('services', 'Services & Specialties'),
    ]

    title = models.CharField(max_length=300)
    slug = models.SlugField(max_length=300, unique=True, help_text="Clean URL slug e.g. 'gel-x-nails-roysambu'")
    template_style = models.CharField(max_length=30, choices=TEMPLATE_STYLE_CHOICES, default='salon')
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.TextField(blank=True)
    meta_keywords = models.CharField(max_length=500, blank=True)
    h1_heading = models.CharField(max_length=300, blank=True, help_text="Main H1 heading on the page")
    subtitle = models.CharField(max_length=250, blank=True, help_text="Badge or subtitle above H1")
    featured_image = models.CharField(max_length=500, blank=True)
    featured_image_webp = models.CharField(max_length=500, blank=True)
    featured_image_alt = models.CharField(max_length=300, blank=True, help_text="Meaningful alt text for featured image")
    excerpt = models.TextField(blank=True, help_text="Introductory summary / lead paragraph")
    content = models.TextField(help_text="Main rich HTML page content")
    cta_primary_label = models.CharField(max_length=150, default="Book Appointment", blank=True)
    cta_primary_url = models.CharField(max_length=500, default="/#booking-section", blank=True)
    cta_secondary_label = models.CharField(max_length=150, default="Chat on WhatsApp", blank=True)
    cta_secondary_url = models.CharField(max_length=500, default="https://wa.me/254795005029", blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', db_index=True)
    published_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    canonical_url = models.CharField(max_length=500, blank=True)
    og_title = models.CharField(max_length=255, blank=True)
    og_description = models.TextField(blank=True)
    og_image = models.CharField(max_length=500, blank=True)
    og_image_alt = models.CharField(max_length=300, blank=True)
    twitter_card_type = models.CharField(max_length=50, default='summary_large_image')
    index_page = models.BooleanField(default=True)
    follow_links = models.BooleanField(default=True)
    schema_type = models.CharField(max_length=50, choices=SCHEMA_TYPE_CHOICES, default='Service')
    custom_schema_json = models.TextField(blank=True)

    # Menu and Footer Integration (Requirement 4.2)
    show_in_nav = models.BooleanField(default=False, help_text="Display this page in the main navigation menu")
    nav_label = models.CharField(max_length=100, blank=True, help_text="Navigation link text (defaults to Page Title)")
    nav_order = models.IntegerField(default=50, help_text="Display order in main navigation menu (lower numbers first)")
    show_in_footer = models.BooleanField(default=False, help_text="Display this page in the website footer")
    footer_label = models.CharField(max_length=120, blank=True, help_text="Footer link text (defaults to Page Title)")
    footer_column = models.CharField(max_length=40, choices=FOOTER_COLUMN_CHOICES, default='quick_links')
    footer_order = models.IntegerField(default=50, help_text="Display order in footer menu")
    show_booking_banner = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Dynamic Page"
        verbose_name_plural = "Dynamic Pages"
        ordering = ['nav_order', '-published_at']

    def __str__(self):
        return f"{self.title} (/{self.slug}/)"

    def clean(self):
        reserved = {'api', 'blog', 'django-admin', 'static', 'uploads', 'assets', 'css', 'js', 'sitemap.xml', 'robots.txt'}
        if self.slug and self.slug.lower() in reserved:
            raise ValidationError({'slug': f"'{self.slug}' is a reserved system path. Please choose another slug."})
        if self.custom_schema_json and self.custom_schema_json.strip():
            try:
                json.loads(self.custom_schema_json)
            except ValueError as exc:
                raise ValidationError({'custom_schema_json': f"Invalid JSON-LD format: {exc}"})

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title) or 'page'
            slug_candidate = base_slug
            counter = 1
            while DynamicPage.objects.filter(slug=slug_candidate).exclude(pk=self.pk).exists():
                counter += 1
                slug_candidate = f"{base_slug}-{counter}"
            self.slug = slug_candidate
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"/{self.slug}/"

    def is_publicly_visible(self):
        return self.status == 'published'

    def get_effective_h1(self):
        return (self.h1_heading or '').strip() or self.title

    def get_effective_meta_title(self):
        return (self.meta_title or '').strip() or f"{self.title} | Joe's Nails Bar & Legend K Academy"

    def get_effective_meta_description(self):
        if self.meta_description and self.meta_description.strip():
            return self.meta_description.strip()
        if self.excerpt and self.excerpt.strip():
            return self.excerpt.strip()[:160]
        plain = re.sub(r'<[^>]+>', ' ', self.content or '')
        return ' '.join(plain.split())[:160]

    def get_effective_og_image(self):
        return (self.og_image or '').strip() or (self.featured_image or '').strip() or '/assets/beauty_salon_hero.png'

    def get_effective_og_image_alt(self):
        return (self.og_image_alt or '').strip() or (self.featured_image_alt or '').strip() or self.title

    def get_robots_content(self):
        idx = 'index' if self.index_page else 'noindex'
        flw = 'follow' if self.follow_links else 'nofollow'
        return f"{idx}, {flw}"

    def get_nav_text(self):
        return (self.nav_label or '').strip() or self.title

    def get_footer_text(self):
        return (self.footer_label or '').strip() or self.title


class ManagedImage(models.Model):
    """
    Centralized Image SEO Management & Automatic Image Optimization Registry (Requirement 5 & 7.7).
    Tracks every image across Hero, Gallery, Carousel, Services, Blog, and Dynamic Pages,
    storing meaningful alt text, WebP optimized version URL, dimensions, and compression metrics.
    """
    CONTEXT_CHOICES = [
        ('hero', 'Hero Banner Images'),
        ('service', 'Salon Service Images'),
        ('gallery', 'Salon Client Gallery Images'),
        ('carousel', 'Academy Gallery Carousel Images'),
        ('academy_course', 'Academy Course Images'),
        ('blog_featured', 'Blog Featured Images'),
        ('blog_content', 'Blog Article Inline Images'),
        ('dynamic_page', 'Dynamic Landing Page Images'),
        ('site_asset', 'General Website Assets'),
    ]

    title = models.CharField(max_length=250)
    image_url = models.CharField(max_length=500, unique=True, db_index=True)
    webp_url = models.CharField(max_length=500, blank=True, help_text="Automatically generated optimized image path")
    alt_text = models.CharField(max_length=350, help_text="Meaningful SEO alt text description for screen readers & search engines")
    caption = models.TextField(blank=True)
    usage_context = models.CharField(max_length=40, choices=CONTEXT_CHOICES, default='site_asset', db_index=True)
    source_reference = models.CharField(max_length=150, blank=True, help_text="Linked record reference e.g. 'service:srv-1'")
    original_size_bytes = models.IntegerField(default=0)
    optimized_size_bytes = models.IntegerField(default=0)
    webp_size_bytes = models.IntegerField(default=0)
    width = models.IntegerField(default=0)
    height = models.IntegerField(default=0)
    format_name = models.CharField(max_length=30, blank=True)
    is_optimized = models.BooleanField(default=False)
    file_hash = models.CharField(max_length=64, blank=True, db_index=True, help_text="SHA-256 hash to prevent duplicate processing")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Managed SEO Image"
        verbose_name_plural = "Managed SEO Images"
        ordering = ['usage_context', '-updated_at']

    def __str__(self):
        return f"{self.title} ({self.image_url})"

    def get_savings_percent(self):
        if self.original_size_bytes > 0 and self.optimized_size_bytes > 0 and self.original_size_bytes > self.optimized_size_bytes:
            return round(((self.original_size_bytes - self.optimized_size_bytes) / self.original_size_bytes) * 100, 1)
        return 0.0


class SchemaMarkupConfig(models.Model):
    """
    Schema Markup Management (Requirement 7.1).
    Manages global and page-targeted JSON-LD structured data blocks supporting
    Organization, LocalBusiness, WebSite, WebPage, Article, BlogPosting, Service, FAQPage, BreadcrumbList.
    """
    SCHEMA_TYPES = [
        ('Organization', 'Organization'),
        ('LocalBusiness', 'LocalBusiness / BeautySalon'),
        ('EducationalOrganization', 'EducationalOrganization (Academy)'),
        ('WebSite', 'WebSite'),
        ('WebPage', 'WebPage'),
        ('Article', 'Article'),
        ('BlogPosting', 'BlogPosting'),
        ('Service', 'Service'),
        ('FAQPage', 'FAQPage'),
        ('BreadcrumbList', 'BreadcrumbList'),
    ]
    SCOPE_CHOICES = [
        ('global', 'Global (All Public Pages)'),
        ('home', 'Homepage (/)'),
        ('academy', 'Academy Portal (/academy.html)'),
        ('blog', 'Blog Pages (/blog/)'),
        ('specific_path', 'Specific Page Path'),
    ]

    name = models.CharField(max_length=200)
    schema_type = models.CharField(max_length=60, choices=SCHEMA_TYPES, default='LocalBusiness')
    target_scope = models.CharField(max_length=30, choices=SCOPE_CHOICES, default='global')
    target_path = models.CharField(max_length=255, blank=True, help_text="Path if target_scope is 'specific_path', e.g. '/about-us/'")
    schema_json = models.TextField(help_text="Valid JSON-LD structured data object")
    auto_sync_business_info = models.BooleanField(
        default=True,
        help_text="Automatically inject latest BusinessInfo (name, phone, address, hours, socials) into this schema",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Schema Markup Configuration"
        verbose_name_plural = "Schema Markup Configurations"
        ordering = ['target_scope', 'name']

    def __str__(self):
        return f"{self.name} ({self.schema_type} - {self.target_scope})"

    def clean(self):
        if self.schema_json:
            try:
                parsed = json.loads(self.schema_json)
                if not isinstance(parsed, (dict, list)):
                    raise ValidationError({'schema_json': "JSON-LD must be a JSON object or array of objects."})
            except ValueError as exc:
                raise ValidationError({'schema_json': f"Invalid JSON syntax: {exc}"})


class FAQItem(models.Model):
    """
    FAQ Management (Requirement 7.3).
    Allows administrators to add FAQ items to any core page ('home', 'academy', 'blog'),
    individual blog post, or dynamically created page, with display ordering and
    automatic FAQPage JSON-LD generation.
    """
    TARGET_CHOICES = [
        ('page', 'Core Public Page (Home / Academy / Blog)'),
        ('blog_post', 'Individual Blog Post'),
        ('dynamic_page', 'Dynamic Landing Page'),
    ]

    target_type = models.CharField(max_length=30, choices=TARGET_CHOICES, default='page', db_index=True)
    page_identifier = models.CharField(
        max_length=100,
        default='home',
        blank=True,
        db_index=True,
        help_text="Core page identifier ('home', 'academy', 'blog') when target_type is 'page'",
    )
    blog_post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, null=True, blank=True, related_name='faqs')
    dynamic_page = models.ForeignKey(DynamicPage, on_delete=models.CASCADE, null=True, blank=True, related_name='faqs')
    question = models.CharField(max_length=500)
    answer = models.TextField()
    display_order = models.IntegerField(default=1)
    is_active = models.BooleanField(default=True)
    include_in_schema = models.BooleanField(default=True, help_text="Include in automatic FAQPage JSON-LD structured data")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "FAQ Item"
        verbose_name_plural = "FAQ Items"
        ordering = ['target_type', 'page_identifier', 'display_order', 'id']

    def __str__(self):
        return f"[{self.get_target_label()}] {self.question[:60]}"

    def get_target_label(self):
        if self.target_type == 'blog_post' and self.blog_post:
            return f"Blog: {self.blog_post.title}"
        if self.target_type == 'dynamic_page' and self.dynamic_page:
            return f"Page: {self.dynamic_page.title}"
        return f"Page: {self.page_identifier or 'home'}"


class URLRedirect(models.Model):
    """
    URL Redirect Manager (Requirement 7.4).
    Supports 301 Permanent and 302 Temporary redirects with loop & invalid destination validation.
    """
    REDIRECT_TYPES = [
        (301, '301 Permanent Redirect (SEO Recommended)'),
        (302, '302 Temporary Redirect'),
    ]

    old_path = models.CharField(max_length=500, unique=True, db_index=True, help_text="Source relative path e.g. '/old-services'")
    new_destination = models.CharField(max_length=500, help_text="Target relative path e.g. '/#services' or full URL")
    redirect_type = models.IntegerField(choices=REDIRECT_TYPES, default=301)
    is_active = models.BooleanField(default=True)
    hit_count = models.IntegerField(default=0)
    last_accessed = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "URL Redirect"
        verbose_name_plural = "URL Redirects"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.old_path} -> {self.new_destination} ({self.redirect_type})"

    @staticmethod
    def normalize_path(path_str):
        if not path_str:
            return ''
        p = path_str.strip()
        if p.startswith('http://') or p.startswith('https://'):
            return p
        if not p.startswith('/'):
            p = '/' + p
        return p

    def clean(self):
        self.old_path = self.normalize_path(self.old_path)
        self.new_destination = self.normalize_path(self.new_destination)

        if not self.old_path or not self.old_path.startswith('/'):
            raise ValidationError({'old_path': "Old URL path must be a relative path starting with '/'."})

        if not self.new_destination:
            raise ValidationError({'new_destination': "Destination URL cannot be empty."})

        # Prevent blocking core admin/API routes
        protected_prefixes = ('/api/', '/admin.html', '/django-admin')
        if self.old_path in ('/', '/index.html', '/admin.html', '/sitemap.xml', '/robots.txt') or any(
            self.old_path.startswith(pref) for pref in protected_prefixes
        ):
            raise ValidationError({'old_path': f"Cannot redirect protected core route '{self.old_path}'."})

        # Prevent self-redirect loop
        old_clean = self.old_path.rstrip('/') or '/'
        dest_clean = self.new_destination.split('#')[0].split('?')[0].rstrip('/') or '/'
        if old_clean == dest_clean:
            raise ValidationError({'new_destination': "Redirect loop detected: Old URL and Destination URL cannot be the same."})

        # Prevent multi-hop redirect chain loops (A -> B -> ... -> A)
        visited = {old_clean}
        current_target = dest_clean
        hop = 0
        while current_target.startswith('/') and hop < 15:
            hop += 1
            if current_target in visited:
                raise ValidationError(
                    {'new_destination': f"Circular redirect loop detected involving '{current_target}'."}
                )
            visited.add(current_target)
            next_rule = (
                URLRedirect.objects.filter(is_active=True)
                .exclude(pk=self.pk)
                .filter(models.Q(old_path=current_target) | models.Q(old_path=current_target + '/'))
                .first()
            )
            if not next_rule:
                break
            current_target = next_rule.new_destination.split('#')[0].split('?')[0].rstrip('/') or '/'

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class RobotsTxtConfig(models.Model):
    """
    Robots.txt Manager (Requirement 7.5).
    Editable robots.txt configuration with validation to prevent accidental blocking
    of important public pages or static assets, and automatic sitemap inclusion.
    """
    content = models.TextField(
        default=(
            "User-agent: *\n"
            "Allow: /\n"
            "Allow: /css/\n"
            "Allow: /js/\n"
            "Allow: /assets/\n"
            "Allow: /uploads/\n"
            "Disallow: /admin.html\n"
            "Disallow: /django-admin/\n"
            "Disallow: /api/\n\n"
            "Sitemap: https://joesnailsparlour.co.ke/sitemap.xml\n"
        )
    )
    auto_append_sitemap = models.BooleanField(default=True, help_text="Automatically ensure Sitemap URL is included")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.CharField(max_length=150, blank=True)

    class Meta:
        verbose_name = "Robots.txt Configuration"
        verbose_name_plural = "Robots.txt Configuration"

    def __str__(self):
        return f"Robots.txt Configuration (Updated {self.updated_at})"

    @staticmethod
    def validate_robots_content(raw_text):
        """
        Validates robots.txt content and prevents accidental blocking of root (/),
        public pages (/academy.html, /blog/), or static resources (/css/, /js/, /assets/, /uploads/).
        Returns (is_valid, errors_list, warnings_list).
        """
        errors = []
        warnings = []
        if not raw_text or not raw_text.strip():
            errors.append("robots.txt content cannot be empty.")
            return False, errors, warnings

        lines = [line.strip() for line in raw_text.splitlines()]
        has_user_agent = False
        has_sitemap = False

        critical_paths = {'/', '/index.html', '/academy.html', '/blog/', '/blog', '/css/', '/css', '/js/', '/js', '/assets/', '/assets', '/uploads/', '/uploads'}

        for idx, line in enumerate(lines, start=1):
            if not line or line.startswith('#'):
                continue
            if ':' not in line:
                errors.append(f"Line {idx}: Invalid syntax '{line}'. Directives must be 'Directive: value'.")
                continue
            directive, val = [part.strip() for part in line.split(':', 1)]
            d_lower = directive.lower()
            if d_lower not in ('user-agent', 'allow', 'disallow', 'sitemap', 'crawl-delay', 'host'):
                errors.append(f"Line {idx}: Unknown directive '{directive}'.")
            if d_lower == 'user-agent':
                has_user_agent = True
            elif d_lower == 'sitemap':
                has_sitemap = True
            elif d_lower == 'disallow':
                if val in critical_paths:
                    errors.append(
                        f"Line {idx}: Accidental blocking detected! 'Disallow: {val}' would block search engines from crawling critical public pages or static assets."
                    )

        if not has_user_agent:
            errors.append("robots.txt must contain at least one 'User-agent:' directive (e.g. 'User-agent: *').")
        if not has_sitemap:
            warnings.append("No 'Sitemap:' directive found; the system will automatically append the live /sitemap.xml URL.")

        return len(errors) == 0, errors, warnings


class GlobalTrackingCode(models.Model):
    """
    Global Head Code Manager (Requirement 7.2).
    Stores website-wide tracking and verification codes (Google Search Console,
    Google Analytics, Google Tag Manager, custom head & body opening scripts).
    Access is strictly restricted to Super Administrators.
    """
    google_search_console_verification = models.CharField(
        max_length=500,
        blank=True,
        help_text="Google Search Console verification code or full <meta name='google-site-verification' ...> tag",
    )
    bing_webmaster_verification = models.CharField(
        max_length=500,
        blank=True,
        help_text="Bing Webmaster verification code or meta tag",
    )
    google_analytics_id = models.CharField(
        max_length=100,
        blank=True,
        help_text="Google Analytics 4 Measurement ID (e.g. G-XXXXXXXXXX)",
    )
    google_tag_manager_id = models.CharField(
        max_length=100,
        blank=True,
        help_text="Google Tag Manager Container ID (e.g. GTM-XXXXXXX)",
    )
    meta_pixel_id = models.CharField(
        max_length=100,
        blank=True,
        help_text="Meta / Facebook Pixel ID",
    )
    head_section_code = models.TextField(
        blank=True,
        help_text="Custom HTML/scripts injected before </head> across all public pages (Super Admin only)",
    )
    body_opening_code = models.TextField(
        blank=True,
        help_text="Custom HTML/noscript code injected immediately after <body> across all public pages (Super Admin only)",
    )
    body_closing_code = models.TextField(
        blank=True,
        help_text="Custom HTML/scripts injected before </body> across all public pages (Super Admin only)",
    )
    is_enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.CharField(max_length=150, blank=True)

    class Meta:
        verbose_name = "Global Tracking & Verification Code"
        verbose_name_plural = "Global Tracking & Verification Codes"

    def __str__(self):
        return f"Global Tracking Codes (Enabled: {self.is_enabled})"

    def get_gsc_meta_tag(self):
        val = (self.google_search_console_verification or '').strip()
        if not val:
            return ''
        if val.startswith('<meta'):
            return val
        # Escape quotes in code value
        clean_code = re.sub(r'[^a-zA-Z0-9_\-]', '', val)
        return f'<meta name="google-site-verification" content="{clean_code}">'

    def get_bing_meta_tag(self):
        val = (self.bing_webmaster_verification or '').strip()
        if not val:
            return ''
        if val.startswith('<meta'):
            return val
        clean_code = re.sub(r'[^a-zA-Z0-9_\-]', '', val)
        return f'<meta name="msvalidate.01" content="{clean_code}">'


# Register cache invalidation signals on all SEO & CMS models
@receiver([post_save, post_delete], sender=BusinessInfo)
@receiver([post_save, post_delete], sender=PageSEO)
@receiver([post_save, post_delete], sender=PageContentSection)
@receiver([post_save, post_delete], sender=BlogCategory)
@receiver([post_save, post_delete], sender=BlogPost)
@receiver([post_save, post_delete], sender=DynamicPage)
@receiver([post_save, post_delete], sender=ManagedImage)
@receiver([post_save, post_delete], sender=SchemaMarkupConfig)
@receiver([post_save, post_delete], sender=FAQItem)
@receiver([post_save, post_delete], sender=URLRedirect)
@receiver([post_save, post_delete], sender=RobotsTxtConfig)
@receiver([post_save, post_delete], sender=GlobalTrackingCode)
def clear_cache_on_model_change(sender, **kwargs):
    invalidate_seo_cache()
