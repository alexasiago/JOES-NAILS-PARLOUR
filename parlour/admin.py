from django.contrib import admin
from .models import (
    BusinessInfo,
    PageSEO,
    PageContentSection,
    BlogCategory,
    BlogPost,
    DynamicPage,
    ManagedImage,
    SchemaMarkupConfig,
    FAQItem,
    URLRedirect,
    RobotsTxtConfig,
    GlobalTrackingCode,
)

admin.site.site_header = "Joe's Nails Bar & Legend K Academy — SEO & CMS Administration"
admin.site.site_title = "Joe's Nails Bar SEO Admin"
admin.site.index_title = "Comprehensive SEO & Dynamic Content Management"


@admin.register(BusinessInfo)
class BusinessInfoAdmin(admin.ModelAdmin):
    list_display = ('business_name', 'secondary_brand_name', 'phone_number', 'email_address', 'city', 'updated_at')


@admin.register(PageSEO)
class PageSEOAdmin(admin.ModelAdmin):
    list_display = ('page_name', 'page_path', 'meta_title', 'index_page', 'follow_links', 'auto_schema_type', 'updated_at')
    list_filter = ('index_page', 'follow_links', 'auto_schema_type')
    search_fields = ('page_name', 'page_path', 'meta_title', 'meta_description', 'custom_h1')


@admin.register(PageContentSection)
class PageContentSectionAdmin(admin.ModelAdmin):
    list_display = ('page_identifier', 'section_key', 'section_label', 'heading', 'display_order', 'is_visible', 'updated_at')
    list_filter = ('page_identifier', 'is_visible')
    search_fields = ('section_label', 'heading', 'subheading', 'body_text')


@admin.register(BlogCategory)
class BlogCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'display_order', 'created_at')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'slug', 'category', 'status', 'author_name', 'published_at', 'index_post', 'updated_at')
    list_filter = ('status', 'category', 'index_post', 'is_featured')
    search_fields = ('title', 'slug', 'meta_title', 'meta_description', 'excerpt', 'content')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(DynamicPage)
class DynamicPageAdmin(admin.ModelAdmin):
    list_display = ('title', 'slug', 'status', 'template_style', 'show_in_nav', 'nav_order', 'show_in_footer', 'index_page', 'updated_at')
    list_filter = ('status', 'template_style', 'show_in_nav', 'show_in_footer', 'index_page')
    search_fields = ('title', 'slug', 'meta_title', 'meta_description', 'h1_heading', 'content')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(ManagedImage)
class ManagedImageAdmin(admin.ModelAdmin):
    list_display = ('title', 'image_url', 'alt_text', 'usage_context', 'width', 'height', 'is_optimized', 'updated_at')
    list_filter = ('usage_context', 'is_optimized')
    search_fields = ('title', 'image_url', 'alt_text', 'source_reference')


@admin.register(SchemaMarkupConfig)
class SchemaMarkupConfigAdmin(admin.ModelAdmin):
    list_display = ('name', 'schema_type', 'target_scope', 'auto_sync_business_info', 'is_active', 'updated_at')
    list_filter = ('schema_type', 'target_scope', 'is_active')
    search_fields = ('name', 'schema_json')


@admin.register(FAQItem)
class FAQItemAdmin(admin.ModelAdmin):
    list_display = ('question', 'target_type', 'page_identifier', 'blog_post', 'dynamic_page', 'display_order', 'is_active', 'include_in_schema')
    list_filter = ('target_type', 'page_identifier', 'is_active', 'include_in_schema')
    search_fields = ('question', 'answer')


@admin.register(URLRedirect)
class URLRedirectAdmin(admin.ModelAdmin):
    list_display = ('old_path', 'new_destination', 'redirect_type', 'is_active', 'hit_count', 'last_accessed', 'updated_at')
    list_filter = ('redirect_type', 'is_active')
    search_fields = ('old_path', 'new_destination', 'notes')


@admin.register(RobotsTxtConfig)
class RobotsTxtConfigAdmin(admin.ModelAdmin):
    list_display = ('id', 'auto_append_sitemap', 'updated_by', 'updated_at')


@admin.register(GlobalTrackingCode)
class GlobalTrackingCodeAdmin(admin.ModelAdmin):
    list_display = ('id', 'google_analytics_id', 'google_tag_manager_id', 'is_enabled', 'updated_by', 'updated_at')

    def has_module_permission(self, request):
        return bool(request.user and request.user.is_superuser)

    def has_change_permission(self, request, obj=None):
        return bool(request.user and request.user.is_superuser)

    def has_add_permission(self, request):
        return bool(request.user and request.user.is_superuser)
