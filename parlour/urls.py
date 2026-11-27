from django.urls import path
from . import seo_views, views

urlpatterns = [
    # Core Public Pages (Server-Side Rendered)
    path('', views.index_page, name='index'),
    path('index.html', views.index_page, name='index_html'),
    path('academy.html', views.academy_page, name='academy_html'),
    path('admin.html', views.admin_page, name='admin_html'),

    # Public Blog Interface (Requirement 3.4)
    path('blog/', seo_views.blog_list_view, name='blog_list'),
    path('blog/<slug:slug>/', seo_views.blog_detail_view, name='blog_detail'),

    # Authentication
    path('api/login', views.api_login, name='api_login'),

    # Settings & SMS
    path('api/settings', views.api_settings, name='api_settings'),
    path('api/homepage/hero', views.api_homepage_hero, name='api_homepage_hero'),
    path('api/sms-logs', views.api_sms_logs, name='api_sms_logs'),
    path('api/send-sms', views.api_send_sms, name='api_send_sms'),

    # Members (Loyal Club VIP)
    path('api/members', views.api_members, name='api_members'),
    path('api/members/<str:member_id>', views.api_member_detail, name='api_member_detail'),

    # Visits
    path('api/visits', views.api_visits, name='api_visits'),

    # Services
    path('api/services', views.api_services, name='api_services'),
    path('api/services/<str:service_id>', views.api_service_detail, name='api_service_detail'),

    # Gallery
    path('api/gallery', views.api_gallery, name='api_gallery'),
    path('api/gallery/<str:gallery_id>', views.api_gallery_detail, name='api_gallery_detail'),

    # Offers
    path('api/offers', views.api_offers, name='api_offers'),
    path('api/offers/<str:offer_id>', views.api_offer_detail, name='api_offer_detail'),

    # Bookings
    path('api/bookings', views.api_bookings, name='api_bookings'),
    path('api/bookings/<str:booking_id>', views.api_booking_detail, name='api_booking_detail'),

    # Academy Students
    path('api/students', views.api_students, name='api_students'),
    path('api/students/<str:student_id>', views.api_student_detail, name='api_student_detail'),

    # Academy Courses
    path('api/academy/courses', views.api_academy_courses, name='api_academy_courses'),
    path('api/academy/courses/<str:course_id>', views.api_academy_course_detail, name='api_academy_course_detail'),

    # Academy Gallery
    path('api/academy/gallery', views.api_academy_gallery, name='api_academy_gallery'),
    path('api/academy/gallery/<str:item_id>', views.api_academy_gallery_detail, name='api_academy_gallery_detail'),

    # Academy Media
    path('api/academy/media', views.api_academy_media, name='api_academy_media'),

    # ------------------------------------------------------------------
    # COMPREHENSIVE SEO & DYNAMIC CMS MANAGEMENT REST APIs
    # ------------------------------------------------------------------
    path('api/seo/dashboard', seo_views.api_seo_dashboard, name='api_seo_dashboard'),
    path('api/seo/pages', seo_views.api_seo_pages, name='api_seo_pages'),
    path('api/seo/pages/<int:pk>', seo_views.api_seo_page_detail, name='api_seo_page_detail'),
    path('api/seo/content-sections', seo_views.api_content_sections, name='api_content_sections'),
    path('api/seo/content-sections/<int:pk>', seo_views.api_content_section_detail, name='api_content_section_detail'),
    path('api/seo/blog/categories', seo_views.api_blog_categories, name='api_blog_categories'),
    path('api/seo/blog/categories/<int:pk>', seo_views.api_blog_category_detail, name='api_blog_category_detail'),
    path('api/seo/blog/posts', seo_views.api_blog_posts, name='api_blog_posts'),
    path('api/seo/blog/posts/<int:pk>', seo_views.api_blog_post_detail, name='api_blog_post_detail'),
    path('api/seo/dynamic-pages', seo_views.api_dynamic_pages, name='api_dynamic_pages'),
    path('api/seo/dynamic-pages/<int:pk>', seo_views.api_dynamic_page_detail, name='api_dynamic_page_detail'),
    path('api/seo/images', seo_views.api_managed_images, name='api_managed_images'),
    path('api/seo/images/optimize-all', seo_views.api_optimize_all_images, name='api_optimize_all_images'),
    path('api/seo/images/<int:pk>', seo_views.api_managed_image_detail, name='api_managed_image_detail'),
    path('api/seo/schemas', seo_views.api_schema_configs, name='api_schema_configs'),
    path('api/seo/schemas/<int:pk>', seo_views.api_schema_config_detail, name='api_schema_config_detail'),
    path('api/seo/faqs', seo_views.api_faqs, name='api_faqs'),
    path('api/seo/faqs/<int:pk>', seo_views.api_faq_detail, name='api_faq_detail'),
    path('api/seo/redirects', seo_views.api_redirects, name='api_redirects'),
    path('api/seo/redirects/<int:pk>', seo_views.api_redirect_detail, name='api_redirect_detail'),
    path('api/seo/robots', seo_views.api_robots_config, name='api_robots_config'),
    path('api/seo/business-info', seo_views.api_business_info, name='api_business_info'),
    path('api/seo/tracking-codes', seo_views.api_tracking_codes, name='api_tracking_codes'),

    # Dynamic Public Landing Pages (Requirement 4 — Clean URLs)
    path('pages/<slug:slug>/', seo_views.dynamic_page_view, name='dynamic_page_prefixed'),
    path('<slug:slug>/', seo_views.dynamic_page_view, name='dynamic_page'),
]
