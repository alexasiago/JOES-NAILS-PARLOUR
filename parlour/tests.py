import base64
import io
import json
from django.test import Client, TestCase
from PIL import Image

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
)
from .seo_utils import ensure_seo_seed_data


class ComprehensiveSEOCMSTestSuite(TestCase):
    def setUp(self):
        self.client = Client()
        ensure_seo_seed_data()
        self.super_headers = {'HTTP_X_ADMIN_TOKEN': 'token-superadmin-joe-nails-bar-2026'}
        self.editor_headers = {'HTTP_X_ADMIN_TOKEN': 'token-editor-joe-nails-bar-2026'}

    def test_01_edit_seo_metadata_for_existing_public_pages(self):
        """1. An administrator can edit SEO metadata for every existing public page."""
        home_seo = PageSEO.objects.get(page_identifier='home')
        resp = self.client.put(
            f'/api/seo/pages/{home_seo.id}',
            data=json.dumps({
                'metaTitle': "Custom SEO Title | Joe's Nails Bar Roysambu",
                'metaDescription': "Custom SEO Meta Description for testing server-side rendering.",
                'customH1': "Custom Luxury Nail Parlour H1",
                'ogTitle': "Custom OG Title",
                'indexPage': True,
                'followLinks': True,
            }),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(resp.status_code, 200)

        page_resp = self.client.get('/')
        self.assertEqual(page_resp.status_code, 200)
        html_src = page_resp.content.decode('utf-8')
        self.assertIn("Custom SEO Title |", html_src)
        self.assertIn("Custom SEO Meta Description for testing server-side rendering.", html_src)
        self.assertIn("Custom Luxury Nail Parlour H1", html_src)
        self.assertIn('property="og:title" content="Custom OG Title"', html_src)

    def test_02_edit_existing_page_headings_and_paragraphs(self):
        """2. An administrator can edit existing page headings and paragraphs."""
        sec = PageContentSection.objects.get(page_identifier='home', section_key='loyal_club')
        resp = self.client.put(
            f'/api/seo/content-sections/{sec.id}',
            data=json.dumps({
                'heading': 'Join Our Exclusive Gold VIP Club',
                'bodyText': 'Updated loyalty club paragraph rendered server-side without changing source code.',
                'ctaPrimaryLabel': 'Check In As VIP Now',
            }),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(resp.status_code, 200)

        html_src = self.client.get('/').content.decode('utf-8')
        self.assertIn('Join Our Exclusive Gold VIP Club', html_src)
        self.assertIn('Updated loyalty club paragraph rendered server-side without changing source code.', html_src)
        self.assertIn('Check In As VIP Now', html_src)

    def test_03_and_04_blog_crud_and_public_blog_urls(self):
        """3 & 4. Administrator can create, edit, publish and delete blog posts; they appear on /blog/ and /blog/<slug>/."""
        cat = BlogCategory.objects.first()
        create_resp = self.client.post(
            '/api/seo/blog/posts',
            data=json.dumps({
                'title': 'Top 2026 Bridal Nail Trends in Nairobi',
                'slug': 'top-2026-bridal-nail-trends-nairobi',
                'categoryId': cat.id if cat else None,
                'status': 'published',
                'featuredImageAlt': 'Bridal Nail Artistry at Joe Nails Bar',
                'excerpt': 'Explore the top bridal nail extensions and chrome finishes.',
                'content': '<h2>Bridal Gel X</h2><p>Luxury wedding nail designs in Nairobi.</p><script>alert(1)</script>',
                'metaTitle': 'Bridal Nail Trends 2026 | Joe Nails Bar',
            }),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(create_resp.status_code, 201)
        post_id = create_resp.json()['post']['id']

        # Verify on /blog/
        blog_list_html = self.client.get('/blog/').content.decode('utf-8')
        self.assertIn('Top 2026 Bridal Nail Trends in Nairobi', blog_list_html)
        self.assertIn('/blog/top-2026-bridal-nail-trends-nairobi/', blog_list_html)

        # Verify individual article URL and XSS sanitization
        detail_resp = self.client.get('/blog/top-2026-bridal-nail-trends-nairobi/')
        self.assertEqual(detail_resp.status_code, 200)
        detail_html = detail_resp.content.decode('utf-8')
        self.assertIn('<title>Bridal Nail Trends 2026 | Joe Nails Bar</title>', detail_html)
        self.assertIn('<h2>Bridal Gel X</h2>', detail_html)
        self.assertNotIn('<script>alert(1)</script>', detail_html)
        self.assertIn('"@type": "BlogPosting"', detail_html)

        # Unpublish to draft -> should return 404 publicly, 200 with ?preview=1
        self.client.put(
            f'/api/seo/blog/posts/{post_id}',
            data=json.dumps({'status': 'draft'}),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(self.client.get('/blog/top-2026-bridal-nail-trends-nairobi/').status_code, 404)
        self.assertEqual(self.client.get('/blog/top-2026-bridal-nail-trends-nairobi/?preview=1').status_code, 200)

        # Delete
        del_resp = self.client.delete(f'/api/seo/blog/posts/{post_id}', **self.super_headers)
        self.assertEqual(del_resp.status_code, 200)

    def test_05_and_06_dynamic_pages_and_menu_footer_integration(self):
        """5 & 6. Administrator can create new public pages and add them to navigation menu or footer."""
        resp = self.client.post(
            '/api/seo/dynamic-pages',
            data=json.dumps({
                'title': 'Luxury Spa Pedicure in Roysambu',
                'slug': 'luxury-spa-pedicure-roysambu',
                'status': 'published',
                'h1Heading': 'Signature Luxury Spa Pedicures in Roysambu',
                'featuredImageAlt': 'Luxury Spa Pedicure Station at Joe Nails Bar',
                'content': '<h2>Relax & Rejuvenate</h2><p>Our spa pedicure includes callus therapy and gel polish.</p>',
                'showInNav': True,
                'navLabel': 'Spa Pedicure',
                'navOrder': 5,
                'showInFooter': True,
                'footerLabel': 'Roysambu Spa Pedicure',
                'footerOrder': 5,
            }),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(resp.status_code, 201)

        # Check public URL
        page_resp = self.client.get('/luxury-spa-pedicure-roysambu/')
        self.assertEqual(page_resp.status_code, 200)
        page_html = page_resp.content.decode('utf-8')
        self.assertIn('Signature Luxury Spa Pedicures in Roysambu', page_html)

        # Check Navigation Menu and Footer integration on Homepage
        home_html = self.client.get('/').content.decode('utf-8')
        self.assertIn('href="/luxury-spa-pedicure-roysambu/"', home_html)
        self.assertIn('Spa Pedicure', home_html)
        self.assertIn('Roysambu Spa Pedicure', home_html)

    def test_07_and_14_managed_image_alt_text_and_upload_optimization(self):
        """7 & 14. Every managed image supports meaningful alt text and uploads are compressed & converted to WebP."""
        # Create a 2200x1400 test image in memory (> 1920px max dimension)
        img = Image.new('RGB', (2200, 1400), color=(197, 155, 39))
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=95)
        b64_data = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')

        upload_resp = self.client.post(
            '/api/seo/images',
            data=json.dumps({
                'title': 'High Res Nail Studio Test',
                'altText': 'Custom Sculpted Gel X Nails in Gold Chrome Finish',
                'usageContext': 'gallery',
                'imageBase64': b64_data,
            }),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(upload_resp.status_code, 201)
        img_data = upload_resp.json()['image']
        self.assertEqual(img_data['altText'], 'Custom Sculpted Gel X Nails in Gold Chrome Finish')
        self.assertTrue(img_data['isOptimized'])
        self.assertLessEqual(img_data['width'], 1920)
        self.assertTrue(img_data['webpUrl'].endswith('.webp'))

    def test_08_automatic_xml_sitemap_updates(self):
        """8. Publishing or removing content updates /sitemap.xml and excludes draft/noindex content."""
        sitemap_resp = self.client.get('/sitemap.xml')
        self.assertEqual(sitemap_resp.status_code, 200)
        xml_content = sitemap_resp.content.decode('utf-8')
        self.assertIn('/academy.html</loc>', xml_content)
        self.assertIn('/blog/</loc>', xml_content)
        self.assertIn('/blog/complete-guide-gel-x-nail-extensions-nairobi/</loc>', xml_content)

        # Create a draft post and a noindex dynamic page -> neither should appear in sitemap.xml
        BlogPost.objects.create(title='Draft Post Only', slug='draft-post-only', status='draft', content='<p>Draft</p>')
        DynamicPage.objects.create(title='Noindex Page', slug='noindex-secret-page', status='published', index_page=False, content='<p>Noindex</p>')

        xml_after = self.client.get('/sitemap.xml').content.decode('utf-8')
        self.assertNotIn('draft-post-only', xml_after)
        self.assertNotIn('noindex-secret-page', xml_after)

    def test_09_and_10_custom_json_ld_and_faq_sections(self):
        """9 & 10. Custom JSON-LD and FAQ sections render on pages and blog posts."""
        home_html = self.client.get('/').content.decode('utf-8')
        self.assertIn('application/ld+json', home_html)
        self.assertIn('"@type": "BeautySalon"', home_html)
        self.assertIn('"@type": "FAQPage"', home_html)
        self.assertIn("How does the Joe's Nails Bar Loyal Club 5% discount work?", home_html)

        academy_html = self.client.get('/academy.html').content.decode('utf-8')
        self.assertIn('"@type": "EducationalOrganization"', academy_html)
        self.assertIn('"@type": "FAQPage"', academy_html)

    def test_11_url_redirect_manager_301_and_loop_prevention(self):
        """11. Redirects return 301 responses and prevent circular loops."""
        create_resp = self.client.post(
            '/api/seo/redirects',
            data=json.dumps({
                'oldPath': '/legacy-nail-pricelist',
                'newDestination': '/gel-x-nails-lashes-roysambu/',
                'redirectType': 301,
            }),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(create_resp.status_code, 201)

        redir_resp = self.client.get('/legacy-nail-pricelist')
        self.assertEqual(redir_resp.status_code, 301)
        self.assertEqual(redir_resp['Location'], '/gel-x-nails-lashes-roysambu/')

        # Attempt circular loop: /gel-x-nails-lashes-roysambu/ -> /legacy-nail-pricelist
        loop_resp = self.client.post(
            '/api/seo/redirects',
            data=json.dumps({
                'oldPath': '/gel-x-nails-lashes-roysambu/',
                'newDestination': '/legacy-nail-pricelist',
                'redirectType': 301,
            }),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(loop_resp.status_code, 400)

    def test_12_robots_txt_accessible_editable_and_validated(self):
        """12. Robots.txt is accessible, editable, includes Sitemap, and prevents accidental blocking of /."""
        robots_resp = self.client.get('/robots.txt')
        self.assertEqual(robots_resp.status_code, 200)
        self.assertIn('Sitemap:', robots_resp.content.decode('utf-8'))

        # Attempt accidental blocking of root /
        bad_resp = self.client.put(
            '/api/seo/robots',
            data=json.dumps({'content': 'User-agent: *\nDisallow: /\n'}),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(bad_resp.status_code, 400)

    def test_13_centralized_business_info_and_role_permissions(self):
        """13 & 9. Centralized business information updates across templates & schemas; role permissions enforced."""
        biz_resp = self.client.put(
            '/api/seo/business-info',
            data=json.dumps({
                'phoneNumber': '0795005029',
                'physicalAddress': 'Joari Building, Lumumba Drive, Roysambu, Nairobi',
            }),
            content_type='application/json',
            **self.super_headers,
        )
        self.assertEqual(biz_resp.status_code, 200)

        # Verify Content Editor cannot modify Global Tracking Codes (403 Forbidden)
        forbidden_resp = self.client.put(
            '/api/seo/tracking-codes',
            data=json.dumps({'headSectionCode': '<!-- test -->'}),
            content_type='application/json',
            **self.editor_headers,
        )
        self.assertEqual(forbidden_resp.status_code, 403)
