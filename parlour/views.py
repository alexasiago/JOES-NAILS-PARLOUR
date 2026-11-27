import json
import random
from datetime import datetime
from pathlib import Path

from django.contrib.auth import authenticate, login
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .db_manager import read_db, write_db
from .image_utils import (
    get_alt_text_map,
    register_or_update_managed_image,
    save_and_optimize_base64_image,
)
from .models import BlogPost, FAQItem, PageContentSection, PageSEO
from .seo_utils import ensure_seo_seed_data, get_page_json_ld_blocks
from .seo_views import ROLE_PERMISSIONS, build_seo_meta_context

BASE_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = BASE_DIR / 'public'


import base64
import re
import time


def get_json_body(request):
    try:
        if request.body:
            return json.loads(request.body.decode('utf-8'))
        return {}
    except Exception:
        return {}


def save_base64_image(base64_str, title="Uploaded Image", alt_text="", usage_context="site_asset", source_reference=""):
    if not base64_str or not isinstance(base64_str, str):
        return None
    try:
        optimized = save_and_optimize_base64_image(
            base64_str=base64_str,
            title=title,
            alt_text=alt_text,
            usage_context=usage_context,
            source_reference=source_reference,
        )
        if optimized and optimized.get('url'):
            return optimized['url']
    except Exception as e:
        print(f"Error in save_and_optimize_base64_image: {e}")

    # Fallback direct save if needed
    try:
        match = re.match(r'^data:image/([a-zA-Z0-9\+\.]+);base64,(.+)$', base64_str, re.DOTALL)
        if not match:
            return None
        ext = match.group(1).lower()
        if ext == 'jpeg':
            ext = 'jpg'
        if '+' in ext:
            ext = ext.split('+')[0]
        data_bytes = base64.b64decode(match.group(2).strip())

        uploads_dir = PUBLIC_DIR / 'uploads'
        uploads_dir.mkdir(parents=True, exist_ok=True)

        file_name = f"upload-{int(time.time()*1000)}-{random.randint(1, 999)}.{ext}"
        file_path = uploads_dir / file_name
        with open(file_path, 'wb') as f:
            f.write(data_bytes)
        return f"/uploads/{file_name}"
    except Exception as e:
        print(f"Error saving base64 image: {e}")
        return None


# ----------------------------------------------------
# HTML PAGE VIEWS (SERVER-SIDE SEO RENDERED)
# ----------------------------------------------------
def index_page(request):
    ensure_seo_seed_data()
    db = read_db()
    alt_map = get_alt_text_map()

    page_seo = PageSEO.objects.filter(page_identifier='home').first()
    sections_qs = PageContentSection.objects.filter(page_identifier='home')
    sections_dict = {s.section_key: s for s in sections_qs}

    settings_dict = db.get('settings', {})
    acad_media = db.get('academy_media', {})

    hero_sec = sections_dict.get('hero')
    hero_image_url = (
        (hero_sec.image_url if (hero_sec and hero_sec.image_url) else None)
        or settings_dict.get('mainHeroImage')
        or '/assets/beauty_salon_hero.png'
    )
    hero_image_alt = (
        alt_map.get(hero_image_url)
        or (hero_sec.image_alt if (hero_sec and hero_sec.image_alt) else None)
        or settings_dict.get('mainHeroImageAlt')
        or "Joe's Nails Bar Luxury Beauty Salon Hero Banner"
    )

    acad_sec = sections_dict.get('academy_promo')
    academy_home_image = (
        acad_media.get('homeImage')
        or (acad_sec.image_url if (acad_sec and acad_sec.image_url) else '')
    )
    academy_home_image_alt = (
        alt_map.get(academy_home_image)
        or (acad_sec.image_alt if (acad_sec and acad_sec.image_alt) else None)
        or acad_media.get('homeImageAlt')
        or "Legend K Beauty Academy Practical Training Studio"
    )

    # Enrich services & gallery with managed altText
    services_list = []
    for s in db.get('services', []):
        item = {k: v for k, v in s.items() if k not in ('imageFile', 'imageBase64')}
        img_u = item.get('image', '')
        item['altText'] = alt_map.get(img_u) or item.get('altText') or item.get('title') or "Joe's Nails Bar Service"
        services_list.append(item)

    gallery_list = []
    for g in db.get('gallery', []):
        item = {k: v for k, v in g.items() if k not in ('imageFile', 'imageBase64')}
        img_u = item.get('image', '')
        item['altText'] = alt_map.get(img_u) or item.get('altText') or item.get('service') or item.get('title') or "Joe's Nails Bar Client Work"
        gallery_list.append(item)

    today_str = timezone.now().strftime('%Y-%m-%d')
    active_offers = [
        o for o in db.get('offers', [])
        if o.get('active') and str(o.get('expiryDate', '9999-12-31')) >= today_str
    ]

    now = timezone.now()
    BlogPost.objects.filter(status='scheduled', published_at__lte=now).update(status='published')
    latest_posts = list(BlogPost.objects.filter(status='published', published_at__lte=now).select_related('category')[:3])
    faq_items = list(FAQItem.objects.filter(target_type='page', page_identifier='home', is_active=True).order_by('display_order', 'id'))

    default_title = "Joe's Nails Bar | Premium Luxury Beauty Salon & Loyal Club Membership"
    default_desc = (
        "Experience premium beauty at Joe's Nails Bar at Joari Building, Lumumba Drive, Roysambu. High-quality Nails, Eyelashes, "
        "Microshading, Facials, and Makeup. Join the Loyal Club for VIP rewards."
    )

    h1_val = (
        (page_seo.custom_h1 if (page_seo and page_seo.custom_h1) else None)
        or (hero_sec.heading if (hero_sec and hero_sec.heading) else "Joe's Nails Parlour")
    )

    seo_meta = build_seo_meta_context(
        request=request,
        title=page_seo.get_effective_title(default_title) if page_seo else default_title,
        description=page_seo.get_effective_description(default_desc) if page_seo else default_desc,
        keywords=page_seo.meta_keywords if page_seo else "Nail Salon Roysambu, Best Nail Salon Nairobi, Gel X Nails Roysambu",
        h1=h1_val,
        canonical_url=(page_seo.canonical_url if page_seo else "") or "/",
        og_title=page_seo.get_effective_og_title() if page_seo else default_title,
        og_description=page_seo.get_effective_og_description() if page_seo else default_desc,
        og_image=(page_seo.og_image if (page_seo and page_seo.og_image) else hero_image_url),
        og_image_alt=(page_seo.og_image_alt if (page_seo and page_seo.og_image_alt) else hero_image_alt),
        og_type=page_seo.og_type if page_seo else "website",
        twitter_card_type=page_seo.twitter_card_type if page_seo else "summary_large_image",
        twitter_title=page_seo.get_effective_twitter_title() if page_seo else default_title,
        twitter_description=page_seo.get_effective_twitter_description() if page_seo else default_desc,
        twitter_image=page_seo.get_effective_twitter_image() if page_seo else hero_image_url,
        twitter_image_alt=(page_seo.twitter_image_alt if (page_seo and page_seo.twitter_image_alt) else hero_image_alt),
        robots=page_seo.get_robots_content() if page_seo else "index, follow",
    )

    json_ld_blocks = get_page_json_ld_blocks(
        request=request,
        page_identifier='home',
        page_seo=page_seo,
        faq_items=faq_items,
        breadcrumbs=[('Home', '/')],
    )

    return render(
        request,
        'parlour/index.html',
        {
            'seo_meta': seo_meta,
            'json_ld_blocks': json_ld_blocks,
            'sections': sections_dict,
            'hero_image_url': hero_image_url,
            'hero_image_alt': hero_image_alt,
            'academy_home_image': academy_home_image,
            'academy_home_image_alt': academy_home_image_alt,
            'services_list': services_list,
            'gallery_list': gallery_list,
            'active_offers': active_offers,
            'latest_posts': latest_posts,
            'faq_items': faq_items,
        },
    )


def academy_page(request):
    ensure_seo_seed_data()
    db = read_db()
    alt_map = get_alt_text_map()

    page_seo = PageSEO.objects.filter(page_identifier='academy').first()
    sections_qs = PageContentSection.objects.filter(page_identifier='academy')
    sections_dict = {s.section_key: s for s in sections_qs}

    acad_media = db.get('academy_media', {})
    acad_hero_sec = sections_dict.get('acad_hero')

    academy_hero_image = (
        acad_media.get('heroImage')
        or (acad_hero_sec.image_url if (acad_hero_sec and acad_hero_sec.image_url) else '/assets/legend_k_academy_interior.jpg')
    )
    academy_hero_image_alt = (
        alt_map.get(academy_hero_image)
        or (acad_hero_sec.image_alt if (acad_hero_sec and acad_hero_sec.image_alt) else None)
        or acad_media.get('heroImageAlt')
        or "Legend K Beauty Academy Training Studio"
    )

    courses_list = []
    for c in db.get('academy_courses', []):
        item = dict(c)
        img_u = item.get('image', '')
        item['altText'] = alt_map.get(img_u) or item.get('altText') or item.get('name') or "Legend K Beauty Academy Course"
        courses_list.append(item)

    gallery_list = []
    for g in db.get('academy_gallery', []):
        item = dict(g)
        img_u = item.get('image', '')
        item['altText'] = alt_map.get(img_u) or item.get('altText') or item.get('title') or "Legend K Beauty Academy Activity"
        gallery_list.append(item)

    faq_items = list(FAQItem.objects.filter(target_type='page', page_identifier='academy', is_active=True).order_by('display_order', 'id'))

    default_title = "Legend K Beauty Academy | Professional Nail & Beauty School"
    default_desc = (
        "Accredited masterclasses in Nail Technology, Lash Artistry, Ombré Microshading, and Glam Makeup at "
        "Legend K Beauty Academy (affiliated with Joe's Nails Bar). Hands-on studio training, accredited certification, and flexible intakes in Roysambu."
    )

    h1_val = (
        (page_seo.custom_h1 if (page_seo and page_seo.custom_h1) else None)
        or (acad_hero_sec.heading if (acad_hero_sec and acad_hero_sec.heading) else "Launch Your Career in Luxury Beauty & Nail Artistry")
    )

    seo_meta = build_seo_meta_context(
        request=request,
        title=page_seo.get_effective_title(default_title) if page_seo else default_title,
        description=page_seo.get_effective_description(default_desc) if page_seo else default_desc,
        keywords=page_seo.meta_keywords if page_seo else "Legend K Beauty Academy, beauty school Nairobi, nail technology course",
        h1=h1_val,
        canonical_url=(page_seo.canonical_url if page_seo else "") or "/academy.html",
        og_title=page_seo.get_effective_og_title() if page_seo else default_title,
        og_description=page_seo.get_effective_og_description() if page_seo else default_desc,
        og_image=(page_seo.og_image if (page_seo and page_seo.og_image) else academy_hero_image),
        og_image_alt=(page_seo.og_image_alt if (page_seo and page_seo.og_image_alt) else academy_hero_image_alt),
        og_type=page_seo.og_type if page_seo else "website",
        twitter_card_type=page_seo.twitter_card_type if page_seo else "summary_large_image",
        twitter_title=page_seo.get_effective_twitter_title() if page_seo else default_title,
        twitter_description=page_seo.get_effective_twitter_description() if page_seo else default_desc,
        twitter_image=page_seo.get_effective_twitter_image() if page_seo else academy_hero_image,
        twitter_image_alt=(page_seo.twitter_image_alt if (page_seo and page_seo.twitter_image_alt) else academy_hero_image_alt),
        robots=page_seo.get_robots_content() if page_seo else "index, follow",
    )

    json_ld_blocks = get_page_json_ld_blocks(
        request=request,
        page_identifier='academy',
        page_seo=page_seo,
        faq_items=faq_items,
        breadcrumbs=[('Home', '/'), ('Legend K Beauty Academy', '/academy.html')],
    )

    return render(
        request,
        'parlour/academy.html',
        {
            'seo_meta': seo_meta,
            'json_ld_blocks': json_ld_blocks,
            'sections': sections_dict,
            'academy_hero_image': academy_hero_image,
            'academy_hero_image_alt': academy_hero_image_alt,
            'academy_courses_list': courses_list,
            'academy_gallery_list': gallery_list,
            'faq_items': faq_items,
        },
    )


def admin_page(request):
    html_file = PUBLIC_DIR / 'admin.html'
    if html_file.exists():
        return HttpResponse(html_file.read_text(encoding='utf-8'), content_type='text/html; charset=utf-8')
    return HttpResponse("<h1>Admin Portal</h1><p>admin.html not found.</p>", status=404)


# ----------------------------------------------------
# AUTHENTICATION API (WITH ROLES & PERMISSIONS)
# ----------------------------------------------------
@csrf_exempt
def api_login(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    ensure_seo_seed_data()
    body = get_json_body(request)
    email = body.get('email', '').strip().lower()
    password = body.get('password', '')

    # 1. Try Django native user authentication
    user = authenticate(request, username=email, password=password)
    if user is not None and user.is_active:
        login(request, user)
        if user.is_superuser:
            role_key = 'super_admin'
            token = 'token-superadmin-joe-nails-bar-2026'
        else:
            groups = set(user.groups.values_list('name', flat=True))
            if 'Super Administrator' in groups:
                role_key = 'super_admin'
                token = 'token-superadmin-joe-nails-bar-2026'
            elif 'SEO Manager' in groups:
                role_key = 'seo_manager'
                token = 'token-seomanager-joe-nails-bar-2026'
            else:
                role_key = 'content_editor'
                token = 'token-editor-joe-nails-bar-2026'

        perms = ROLE_PERMISSIONS[role_key]
        return JsonResponse({
            'success': True,
            'token': token,
            'email': email,
            'role': role_key,
            'roleLabel': perms['roleLabel'],
            'permissions': perms,
        }, status=200)

    # 2. Fallback check for default credentials
    allowed_super_emails = [
        'info@joesnailsparlour.co.ke',
        'admin@joenailsbar.co.ke',
        'admin@joenailsparlour.co.ke',
    ]
    if email in allowed_super_emails and password == 'admin123':
        perms = ROLE_PERMISSIONS['super_admin']
        return JsonResponse({
            'success': True,
            'token': 'token-superadmin-joe-nails-bar-2026',
            'email': email,
            'role': 'super_admin',
            'roleLabel': perms['roleLabel'],
            'permissions': perms,
        }, status=200)

    if email == 'seo@joesnailsparlour.co.ke' and password in ('seo123', 'admin123'):
        perms = ROLE_PERMISSIONS['seo_manager']
        return JsonResponse({
            'success': True,
            'token': 'token-seomanager-joe-nails-bar-2026',
            'email': email,
            'role': 'seo_manager',
            'roleLabel': perms['roleLabel'],
            'permissions': perms,
        }, status=200)

    if email == 'editor@joesnailsparlour.co.ke' and password in ('editor123', 'admin123'):
        perms = ROLE_PERMISSIONS['content_editor']
        return JsonResponse({
            'success': True,
            'token': 'token-editor-joe-nails-bar-2026',
            'email': email,
            'role': 'content_editor',
            'roleLabel': perms['roleLabel'],
            'permissions': perms,
        }, status=200)

    return JsonResponse({'success': False, 'message': 'Invalid email or password'}, status=401)


# ----------------------------------------------------
# SETTINGS API
# ----------------------------------------------------
@csrf_exempt
def api_settings(request):
    db = read_db()
    if request.method == 'GET':
        return JsonResponse(db.get('settings', {}), safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        db['settings'] = {**db.get('settings', {}), **body}
        write_db(db)
        return JsonResponse(db['settings'], safe=False)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ----------------------------------------------------
# SMS CAMPAIGN API
# ----------------------------------------------------
@csrf_exempt
def api_sms_logs(request):
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    db = read_db()
    return JsonResponse(db.get('sms_logs', []), safe=False)


@csrf_exempt
def api_send_sms(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    body = get_json_body(request)
    recipients = body.get('recipients', [])
    message = body.get('message', '')

    db = read_db()
    logs = db.get('sms_logs', [])
    for rec in recipients:
        logs.append({
            'id': f"sms-{random.randint(10000, 99999)}",
            'recipientName': rec.get('fullName', 'Client'),
            'phoneNumber': rec.get('phoneNumber', ''),
            'message': message,
            'timestamp': datetime.now().isoformat(),
            'status': 'delivered'
        })
    db['sms_logs'] = logs
    write_db(db)
    return JsonResponse({'success': True, 'count': len(recipients)}, status=200)


# ----------------------------------------------------
# MEMBERS (LOYALTY CLUB) API
# ----------------------------------------------------
@csrf_exempt
def api_members(request):
    db = read_db()
    if request.method == 'GET':
        return JsonResponse(db.get('members', []), safe=False)
    
    elif request.method == 'POST':
        body = get_json_body(request)
        full_name = body.get('fullName', '').strip()
        phone_number = body.get('phoneNumber', '').strip()
        birthday = body.get('birthday', '')
        services = body.get('services', [])

        if not full_name or not phone_number:
            return JsonResponse({'success': False, 'message': 'Full name and phone number required'}, status=400)

        members = db.get('members', [])
        existing_idx = next((i for i, m in enumerate(members) if m.get('phoneNumber') == phone_number), None)

        now_str = datetime.now().strftime('%Y-%m-%d')

        if existing_idx is not None:
            # Existing member visit check-in
            member = members[existing_idx]
            member['visitCount'] = member.get('visitCount', 1) + 1
            member['lastVisit'] = now_str
            # Add services
            existing_services = set(member.get('services', []))
            for s in services:
                existing_services.add(s)
            member['services'] = list(existing_services)
            members[existing_idx] = member
            is_first_time = False
        else:
            # New member registration
            member = {
                'id': f"MBR-{random.randint(1000, 9999)}",
                'fullName': full_name,
                'phoneNumber': phone_number,
                'birthday': birthday,
                'services': services,
                'visitCount': 1,
                'registrationDate': now_str,
                'lastVisit': now_str
            }
            members.append(member)
            is_first_time = True

        # Record visit in visits log
        visits = db.get('visits', [])
        visits.append({
            'id': f"vis-{random.randint(1000, 9999)}",
            'memberId': member['id'],
            'memberName': member['fullName'],
            'phoneNumber': member['phoneNumber'],
            'date': now_str,
            'services': services,
            'visitNumber': member['visitCount']
        })
        db['visits'] = visits
        db['members'] = members
        write_db(db)

        return JsonResponse({'success': True, 'member': member, 'isFirstTime': is_first_time}, status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_member_detail(request, member_id):
    db = read_db()
    members = db.get('members', [])
    idx = next((i for i, m in enumerate(members) if str(m.get('id')) == str(member_id)), None)

    if idx is None:
        return JsonResponse({'error': 'Member not found'}, status=404)

    if request.method == 'GET':
        return JsonResponse(members[idx], safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        members[idx] = {**members[idx], **body}
        db['members'] = members
        write_db(db)
        return JsonResponse({'success': True, 'member': members[idx], 'id': members[idx]['id'], **members[idx]}, safe=False)
    elif request.method == 'DELETE':
        deleted = members.pop(idx)
        db['members'] = members
        write_db(db)
        return JsonResponse({'success': True, 'deleted': deleted})
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ----------------------------------------------------
# VISITS API
# ----------------------------------------------------
@csrf_exempt
def api_visits(request):
    db = read_db()
    if request.method == 'GET':
        date_filter = request.GET.get('date')
        visits = db.get('visits', [])
        if date_filter:
            visits = [v for v in visits if v.get('date') == date_filter]
        return JsonResponse(visits, safe=False)
    elif request.method == 'POST':
        body = get_json_body(request)
        visit = {
            'id': f"vis-{random.randint(1000, 9999)}",
            'memberId': body.get('memberId', ''),
            'memberName': body.get('memberName', 'Walk-in Client'),
            'phoneNumber': body.get('phoneNumber', ''),
            'date': body.get('date', datetime.now().strftime('%Y-%m-%d')),
            'services': body.get('services', []),
            'visitNumber': body.get('visitNumber', 1)
        }
        visits = db.get('visits', [])
        visits.append(visit)
        db['visits'] = visits
        write_db(db)
        return JsonResponse(visit, status=201)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ----------------------------------------------------
# SERVICES API
# ----------------------------------------------------
@csrf_exempt
def api_services(request):
    db = read_db()
    if request.method == 'GET':
        alt_map = get_alt_text_map()
        services = db.get('services', [])
        cleaned = []
        for s in services:
            item = {k: v for k, v in s.items() if k not in ('imageFile', 'imageBase64')}
            img_u = item.get('image', '')
            item['altText'] = alt_map.get(img_u) or item.get('altText') or item.get('title') or "Joe's Nails Bar Service"
            cleaned.append(item)
        return JsonResponse(cleaned, safe=False)
    elif request.method == 'POST':
        body = get_json_body(request)
        title = body.get('title', '').strip() or 'New Service'
        category = body.get('category', 'Nails').strip()
        description = body.get('description', '').strip()
        alt_text = body.get('altText', '').strip() or f"{title} at Joe's Nails Bar Roysambu"
        final_image = body.get('image', '')

        srv_id = f"srv-{int(time.time()*1000)}"
        if body.get('imageFile') or body.get('imageBase64'):
            b64 = body.get('imageFile') or body.get('imageBase64')
            saved = save_base64_image(b64, title=title, alt_text=alt_text, usage_context='service', source_reference=f"service:{srv_id}")
            if saved:
                final_image = saved
        elif final_image:
            register_or_update_managed_image(final_image, title, alt_text, 'service', f"service:{srv_id}")

        item = {
            'id': srv_id,
            'title': title,
            'category': category,
            'description': description,
            'image': final_image,
            'altText': alt_text,
        }
        services = db.get('services', [])
        services.append(item)
        db['services'] = services
        write_db(db)
        return JsonResponse({'success': True, 'service': item, 'id': item['id'], **item}, status=201)
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


@csrf_exempt
def api_service_detail(request, service_id):
    db = read_db()
    services = db.get('services', [])
    idx = next((i for i, s in enumerate(services) if str(s.get('id')) == str(service_id)), None)

    if idx is None:
        return JsonResponse({'error': 'Service not found', 'success': False}, status=404)

    if request.method == 'GET':
        alt_map = get_alt_text_map()
        item = dict(services[idx])
        item['altText'] = alt_map.get(item.get('image', '')) or item.get('altText') or item.get('title', '')
        return JsonResponse(item, safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        title = body.get('title', services[idx].get('title', 'Service'))
        alt_text = body.get('altText', services[idx].get('altText', '')) or title
        final_image = body.get('image', services[idx].get('image', ''))
        if body.get('imageFile') or body.get('imageBase64'):
            b64 = body.get('imageFile') or body.get('imageBase64')
            saved = save_base64_image(b64, title=title, alt_text=alt_text, usage_context='service', source_reference=f"service:{service_id}")
            if saved:
                final_image = saved
            body.pop('imageFile', None)
            body.pop('imageBase64', None)
        elif final_image:
            register_or_update_managed_image(final_image, title, alt_text, 'service', f"service:{service_id}")

        services[idx] = {
            **services[idx],
            **body,
            'image': final_image,
            'altText': alt_text,
        }
        db['services'] = services
        write_db(db)
        return JsonResponse({'success': True, 'service': services[idx], 'id': services[idx]['id'], **services[idx]}, safe=False)
    elif request.method == 'DELETE':
        deleted = services.pop(idx)
        db['services'] = services
        write_db(db)
        return JsonResponse({'success': True, 'deleted': deleted})
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


# ----------------------------------------------------
# GALLERY API
# ----------------------------------------------------
@csrf_exempt
def api_gallery(request):
    db = read_db()
    if request.method == 'GET':
        alt_map = get_alt_text_map()
        gallery = db.get('gallery', [])
        cleaned = []
        for g in gallery:
            item = {k: v for k, v in g.items() if k not in ('imageFile', 'imageBase64')}
            img_u = item.get('image', '')
            item['altText'] = alt_map.get(img_u) or item.get('altText') or item.get('service') or item.get('title') or "Joe's Nails Bar Portfolio"
            cleaned.append(item)
        return JsonResponse(cleaned, safe=False)
    elif request.method == 'POST':
        body = get_json_body(request)
        srv_title = body.get('service') or body.get('title', 'Salon Work')
        alt_text = body.get('altText', '').strip() or f"{srv_title} — Client Gallery at Joe's Nails Bar"
        final_image = body.get('image', 'assets/gel_x_nails.jpg')
        gal_id = f"gal-{int(time.time()*1000)}"
        if body.get('imageFile') or body.get('imageBase64'):
            b64 = body.get('imageFile') or body.get('imageBase64')
            saved = save_base64_image(b64, title=srv_title, alt_text=alt_text, usage_context='gallery', source_reference=f"gallery:{gal_id}")
            if saved:
                final_image = saved
        elif final_image:
            register_or_update_managed_image(final_image, srv_title, alt_text, 'gallery', f"gallery:{gal_id}")

        item = {
            'id': gal_id,
            'service': srv_title,
            'title': body.get('title') or srv_title,
            'category': body.get('category', 'Nails'),
            'price': float(body.get('price', 0) or 0),
            'description': body.get('description', ''),
            'image': final_image,
            'altText': alt_text,
            'featured': body.get('featured', False),
        }
        gallery = db.get('gallery', [])
        gallery.append(item)
        db['gallery'] = gallery
        write_db(db)
        return JsonResponse({'success': True, 'photo': item, 'item': item}, status=201)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def api_gallery_detail(request, gallery_id):
    db = read_db()
    gallery = db.get('gallery', [])
    idx = next((i for i, g in enumerate(gallery) if str(g.get('id')) == str(gallery_id)), None)

    if idx is None:
        return JsonResponse({'error': 'Gallery item not found'}, status=404)

    if request.method == 'GET':
        alt_map = get_alt_text_map()
        item = dict(gallery[idx])
        item['altText'] = alt_map.get(item.get('image', '')) or item.get('altText') or item.get('service', '')
        return JsonResponse(item, safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        srv_title = body.get('service') or body.get('title', gallery[idx].get('service', 'Salon Work'))
        alt_text = body.get('altText', gallery[idx].get('altText', '')) or srv_title
        final_image = gallery[idx].get('image')
        if body.get('image'):
            final_image = body.get('image')
        if body.get('imageFile') or body.get('imageBase64'):
            b64 = body.get('imageFile') or body.get('imageBase64')
            saved = save_base64_image(b64, title=srv_title, alt_text=alt_text, usage_context='gallery', source_reference=f"gallery:{gallery_id}")
            if saved:
                final_image = saved
            body.pop('imageFile', None)
            body.pop('imageBase64', None)
        elif final_image:
            register_or_update_managed_image(final_image, srv_title, alt_text, 'gallery', f"gallery:{gallery_id}")

        gallery[idx] = {
            **gallery[idx],
            **body,
            'image': final_image,
            'altText': alt_text,
            'service': srv_title,
            'title': body.get('title') or srv_title,
        }
        db['gallery'] = gallery
        write_db(db)
        return JsonResponse({'success': True, 'photo': gallery[idx], 'item': gallery[idx]}, safe=False)
    elif request.method == 'DELETE':
        deleted = gallery.pop(idx)
        db['gallery'] = gallery
        write_db(db)
        return JsonResponse({'success': True, 'deleted': deleted})
    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ----------------------------------------------------
# OFFERS API
# ----------------------------------------------------
@csrf_exempt
def api_offers(request):
    db = read_db()
    if request.method == 'GET':
        return JsonResponse(db.get('offers', []), safe=False)
    elif request.method == 'POST':
        body = get_json_body(request)
        item = {
            'id': f"off-{random.randint(1000, 9999)}",
            'title': body.get('title', ''),
            'category': body.get('category', 'Special Offer'),
            'description': body.get('description', ''),
            'deal': body.get('deal', ''),
            'originalPrice': body.get('originalPrice', 0),
            'dealPrice': body.get('dealPrice', 0),
            'active': body.get('active', True)
        }
        offers = db.get('offers', [])
        offers.append(item)
        db['offers'] = offers
        write_db(db)
        return JsonResponse({'success': True, 'offer': item, 'id': item['id'], **item}, status=201)
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


@csrf_exempt
def api_offer_detail(request, offer_id):
    db = read_db()
    offers = db.get('offers', [])
    idx = next((i for i, o in enumerate(offers) if str(o.get('id')) == str(offer_id)), None)

    if idx is None:
        return JsonResponse({'error': 'Offer not found', 'success': False}, status=404)

    if request.method == 'GET':
        return JsonResponse(offers[idx], safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        offers[idx] = {**offers[idx], **body}
        db['offers'] = offers
        write_db(db)
        return JsonResponse({'success': True, 'offer': offers[idx], 'id': offers[idx]['id'], **offers[idx]}, safe=False)
    elif request.method == 'DELETE':
        deleted = offers.pop(idx)
        db['offers'] = offers
        write_db(db)
        return JsonResponse({'success': True, 'deleted': deleted})
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


# ----------------------------------------------------
# BOOKINGS API
# ----------------------------------------------------
@csrf_exempt
def api_bookings(request):
    db = read_db()
    if request.method == 'GET':
        return JsonResponse(db.get('bookings', []), safe=False)
    elif request.method == 'POST':
        body = get_json_body(request)
        full_name = body.get('fullName', '').strip()
        phone_number = body.get('phoneNumber', '').strip()
        booking_date = body.get('bookingDate', '')
        slot = body.get('slot', '')

        if not full_name or not phone_number:
            return JsonResponse({'success': False, 'message': 'Name and phone number required'}, status=400)

        booking = {
            'id': f"BKG-{random.randint(1000, 9999)}",
            'fullName': full_name,
            'phoneNumber': phone_number,
            'bookingDate': booking_date,
            'slot': slot,
            'status': 'confirmed',
            'createdAt': datetime.now().isoformat()
        }
        bookings = db.get('bookings', [])
        bookings.append(booking)
        db['bookings'] = bookings
        write_db(db)
        return JsonResponse({'success': True, 'booking': booking, 'id': booking['id'], **booking}, status=201)
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


@csrf_exempt
def api_booking_detail(request, booking_id):
    db = read_db()
    bookings = db.get('bookings', [])
    idx = next((i for i, b in enumerate(bookings) if str(b.get('id')) == str(booking_id)), None)

    if idx is None:
        return JsonResponse({'error': 'Booking not found', 'success': False}, status=404)

    if request.method == 'GET':
        return JsonResponse(bookings[idx], safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        bookings[idx] = {**bookings[idx], **body}
        db['bookings'] = bookings
        write_db(db)
        return JsonResponse({'success': True, 'booking': bookings[idx], 'id': bookings[idx]['id'], **bookings[idx]}, safe=False)
    elif request.method == 'DELETE':
        deleted = bookings.pop(idx)
        db['bookings'] = bookings
        write_db(db)
        return JsonResponse({'success': True, 'deleted': deleted})
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


# ----------------------------------------------------
# STUDENTS (LEGEND K ACADEMY) API
# ----------------------------------------------------
@csrf_exempt
def api_students(request):
    db = read_db()
    if request.method == 'GET':
        return JsonResponse(db.get('students', []), safe=False)
    elif request.method == 'POST':
        body = get_json_body(request)
        full_name = body.get('fullName', '').strip()
        phone_number = body.get('phoneNumber', '').strip()
        course = body.get('course', '').strip()
        preferred_batch = body.get('preferredBatch', 'Morning Batch (9AM - 12PM)')
        experience_level = body.get('experienceLevel', 'Beginner')

        if not full_name or not phone_number:
            return JsonResponse({'success': False, 'message': 'Name and phone required'}, status=400)

        student = {
            'id': f"STU-{random.randint(1000, 9999)}",
            'fullName': full_name,
            'phoneNumber': phone_number,
            'course': course,
            'preferredBatch': preferred_batch,
            'experienceLevel': experience_level,
            'status': 'enrolled',
            'enrollmentDate': datetime.now().strftime('%Y-%m-%d')
        }
        students = db.get('students', [])
        students.append(student)
        db['students'] = students
        write_db(db)
        return JsonResponse({'success': True, 'student': student, 'id': student['id'], **student}, status=201)
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


@csrf_exempt
def api_student_detail(request, student_id):
    db = read_db()
    students = db.get('students', [])
    idx = next((i for i, s in enumerate(students) if str(s.get('id')) == str(student_id)), None)

    if idx is None:
        return JsonResponse({'error': 'Student not found', 'success': False}, status=404)

    if request.method == 'GET':
        return JsonResponse(students[idx], safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        students[idx] = {**students[idx], **body}
        db['students'] = students
        write_db(db)
        return JsonResponse({'success': True, 'student': students[idx], 'id': students[idx]['id'], **students[idx]}, safe=False)
    elif request.method == 'DELETE':
        deleted = students.pop(idx)
        db['students'] = students
        write_db(db)
        return JsonResponse({'success': True, 'deleted': deleted})
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


# ----------------------------------------------------
# ACADEMY COURSES API
# ----------------------------------------------------
@csrf_exempt
def api_academy_courses(request):
    db = read_db()
    if request.method == 'GET':
        alt_map = get_alt_text_map()
        courses = []
        for c in db.get('academy_courses', []):
            item = dict(c)
            img_u = item.get('image', '')
            item['altText'] = alt_map.get(img_u) or item.get('altText') or item.get('name') or 'Legend K Beauty Academy Course'
            courses.append(item)
        return JsonResponse(courses, safe=False)
    elif request.method == 'POST':
        body = get_json_body(request)
        crs_id = f"crs-{int(time.time()*1000)}"
        crs_name = body.get('name', 'Untitled Course')
        alt_text = body.get('altText', '').strip() or f"{crs_name} at Legend K Beauty Academy Nairobi"
        image_url = body.get('image', '/assets/academy_students_practical.jpg')
        if body.get('imageBase64'):
            saved = save_base64_image(body.get('imageBase64'), title=crs_name, alt_text=alt_text, usage_context='academy_course', source_reference=f"academy_course:{crs_id}")
            if saved:
                image_url = saved
        elif image_url:
            register_or_update_managed_image(image_url, crs_name, alt_text, 'academy_course', f"academy_course:{crs_id}")

        fee_val = body.get('fee', 0)
        try:
            fee_val = float(fee_val) if fee_val else 0
        except (ValueError, TypeError):
            fee_val = 0

        modules = body.get('modules', [])
        if isinstance(modules, str):
            modules = [m.strip() for m in modules.split('\n') if m.strip()]

        course = {
            'id': crs_id,
            'name': crs_name,
            'category': body.get('category', 'Specialized Masterclass'),
            'duration': body.get('duration', '1 Month'),
            'classSize': body.get('classSize', 'Max 8 Students/Batch'),
            'fee': fee_val,
            'ribbon': body.get('ribbon', ''),
            'overview': body.get('overview', ''),
            'modules': modules,
            'kitIncluded': body.get('kitIncluded', 'All Studio Training Equipment Provided in Class'),
            'image': image_url,
            'altText': alt_text,
        }
        courses = db.get('academy_courses', [])
        courses.append(course)
        db['academy_courses'] = courses
        write_db(db)
        return JsonResponse({'success': True, 'course': course, 'id': course['id'], **course}, status=201)
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


@csrf_exempt
def api_academy_course_detail(request, course_id):
    db = read_db()
    courses = db.get('academy_courses', [])
    idx = next((i for i, c in enumerate(courses) if str(c.get('id')) == str(course_id)), None)

    if idx is None:
        return JsonResponse({'error': 'Course not found', 'success': False}, status=404)

    if request.method == 'GET':
        alt_map = get_alt_text_map()
        item = dict(courses[idx])
        item['altText'] = alt_map.get(item.get('image', '')) or item.get('altText') or item.get('name', '')
        return JsonResponse(item, safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        crs_name = body.get('name', courses[idx].get('name', 'Academy Course'))
        alt_text = body.get('altText', courses[idx].get('altText', '')) or crs_name
        if body.get('imageBase64'):
            saved = save_base64_image(body.get('imageBase64'), title=crs_name, alt_text=alt_text, usage_context='academy_course', source_reference=f"academy_course:{course_id}")
            if saved:
                body['image'] = saved
            body.pop('imageBase64', None)

        if 'fee' in body:
            try:
                body['fee'] = float(body['fee']) if body['fee'] else 0
            except (ValueError, TypeError):
                body['fee'] = 0

        if 'modules' in body and isinstance(body['modules'], str):
            body['modules'] = [m.strip() for m in body['modules'].split('\n') if m.strip()]

        courses[idx] = {**courses[idx], **body, 'altText': alt_text}
        db['academy_courses'] = courses
        write_db(db)
        return JsonResponse({'success': True, 'course': courses[idx], 'id': courses[idx]['id'], **courses[idx]}, safe=False)
    elif request.method == 'DELETE':
        deleted = courses.pop(idx)
        db['academy_courses'] = courses
        write_db(db)
        return JsonResponse({'success': True, 'deleted': deleted})
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


# ----------------------------------------------------
# ACADEMY GALLERY API
# ----------------------------------------------------
@csrf_exempt
def api_academy_gallery(request):
    db = read_db()
    if request.method == 'GET':
        alt_map = get_alt_text_map()
        items = []
        for g in db.get('academy_gallery', []):
            item = dict(g)
            img_u = item.get('image', '')
            item['altText'] = alt_map.get(img_u) or item.get('altText') or item.get('title') or 'Legend K Beauty Academy Activity'
            items.append(item)
        return JsonResponse(items, safe=False)
    elif request.method == 'POST':
        body = get_json_body(request)
        acad_id = f"acad-{int(time.time()*1000)}"
        title = body.get('title', 'Academy Activity')
        alt_text = body.get('altText', '').strip() or f"{title} — Legend K Beauty Academy"
        final_image = body.get('image', '/assets/academy_students_practical.jpg')
        if body.get('imageBase64') or body.get('imageFile'):
            b64 = body.get('imageBase64') or body.get('imageFile')
            saved = save_base64_image(b64, title=title, alt_text=alt_text, usage_context='carousel', source_reference=f"academy_gallery:{acad_id}")
            if saved:
                final_image = saved
        elif final_image:
            register_or_update_managed_image(final_image, title, alt_text, 'carousel', f"academy_gallery:{acad_id}")

        item = {
            'id': acad_id,
            'title': title,
            'category': body.get('category', 'campus'),
            'categoryLabel': body.get('categoryLabel', body.get('category', 'Campus Life')),
            'description': body.get('description', ''),
            'image': final_image,
            'altText': alt_text,
            'ribbonTitle': body.get('ribbonTitle', title),
        }
        items = db.get('academy_gallery', [])
        items.append(item)
        db['academy_gallery'] = items
        write_db(db)
        return JsonResponse({'success': True, 'item': item, 'id': item['id'], **item}, status=201)
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


@csrf_exempt
def api_academy_gallery_detail(request, item_id):
    db = read_db()
    items = db.get('academy_gallery', [])
    idx = next((i for i, g in enumerate(items) if str(g.get('id')) == str(item_id)), None)

    if idx is None:
        return JsonResponse({'error': 'Academy gallery item not found', 'success': False}, status=404)

    if request.method == 'GET':
        alt_map = get_alt_text_map()
        item = dict(items[idx])
        item['altText'] = alt_map.get(item.get('image', '')) or item.get('altText') or item.get('title', '')
        return JsonResponse(item, safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        title = body.get('title', items[idx].get('title', 'Academy Activity'))
        alt_text = body.get('altText', items[idx].get('altText', '')) or title
        final_image = items[idx].get('image')
        if body.get('image'):
            final_image = body.get('image')
        if body.get('imageBase64') or body.get('imageFile'):
            b64 = body.get('imageBase64') or body.get('imageFile')
            saved = save_base64_image(b64, title=title, alt_text=alt_text, usage_context='carousel', source_reference=f"academy_gallery:{item_id}")
            if saved:
                final_image = saved
            body.pop('imageBase64', None)
            body.pop('imageFile', None)
        elif final_image:
            register_or_update_managed_image(final_image, title, alt_text, 'carousel', f"academy_gallery:{item_id}")

        items[idx] = {
            **items[idx],
            **body,
            'image': final_image,
            'altText': alt_text,
        }
        db['academy_gallery'] = items
        write_db(db)
        return JsonResponse({'success': True, 'item': items[idx], 'id': items[idx]['id'], **items[idx]}, safe=False)
    elif request.method == 'DELETE':
        deleted = items.pop(idx)
        db['academy_gallery'] = items
        write_db(db)
        return JsonResponse({'success': True, 'deleted': deleted})
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


# ----------------------------------------------------
# ACADEMY MEDIA API
# ----------------------------------------------------
@csrf_exempt
def api_academy_media(request):
    db = read_db()
    if request.method == 'GET':
        alt_map = get_alt_text_map()
        media = dict(db.get('academy_media', {}))
        if media.get('heroImage'):
            media['heroImageAlt'] = alt_map.get(media['heroImage']) or media.get('heroImageAlt') or 'Legend K Beauty Academy Training Studio'
        if media.get('homeImage'):
            media['homeImageAlt'] = alt_map.get(media['homeImage']) or media.get('homeImageAlt') or 'Legend K Beauty Academy Practical Training'
        if media.get('kitImage'):
            media['kitImageAlt'] = alt_map.get(media['kitImage']) or media.get('kitImageAlt') or 'Professional Studio Training Equipment'
        return JsonResponse(media, safe=False)
    elif request.method == 'PUT':
        body = get_json_body(request)
        if body.get('heroImageBase64'):
            saved = save_base64_image(body.get('heroImageBase64'), title="Academy Portal Hero Image", alt_text=body.get('heroImageAlt', 'Legend K Beauty Academy Training Studio'), usage_context='hero', source_reference='academy_media:heroImage')
            if saved:
                body['heroImage'] = saved
            body.pop('heroImageBase64', None)
        if body.get('homeImageBase64'):
            saved = save_base64_image(body.get('homeImageBase64'), title="Homepage Academy Showcase Image", alt_text=body.get('homeImageAlt', 'Legend K Beauty Academy Practical Training'), usage_context='hero', source_reference='academy_media:homeImage')
            if saved:
                body['homeImage'] = saved
            body.pop('homeImageBase64', None)
        if body.get('kitImageBase64'):
            saved = save_base64_image(body.get('kitImageBase64'), title="Professional Studio Training Equipment", alt_text=body.get('kitImageAlt', 'Commercial Nail Tech and Lash Artistry Studio Equipment'), usage_context='site_asset', source_reference='academy_media:kitImage')
            if saved:
                body['kitImage'] = saved
            body.pop('kitImageBase64', None)

        db['academy_media'] = {**db.get('academy_media', {}), **body}
        write_db(db)
        return JsonResponse({'success': True, 'media': db['academy_media'], **db['academy_media']}, safe=False)
    return JsonResponse({'error': 'Method not allowed', 'success': False}, status=405)


# ----------------------------------------------------
# HOMEPAGE HERO (1ST SECTION) IMAGE API
# ----------------------------------------------------
@csrf_exempt
def api_homepage_hero(request):
    db = read_db()
    default_hero_image = '/assets/beauty_salon_hero.png'
    settings_dict = db.get('settings', {})
    if request.method == 'GET':
        alt_map = get_alt_text_map()
        hero_image = settings_dict.get('mainHeroImage', default_hero_image) if settings_dict else default_hero_image
        hero_alt = alt_map.get(hero_image) or settings_dict.get('mainHeroImageAlt') or "Joe's Nails Bar Luxury Beauty Salon Hero Banner"
        return JsonResponse({'success': True, 'heroImage': hero_image, 'heroImageAlt': hero_alt})
    elif request.method == 'PUT':
        body = get_json_body(request)
        final_image = body.get('heroImage')
        alt_text = body.get('heroImageAlt', '').strip() or "Joe's Nails Bar Luxury Beauty Salon Hero Banner"
        b64 = body.get('heroImageBase64') or body.get('imageFile')
        if b64:
            saved = save_base64_image(b64, title="Homepage Main Hero Banner", alt_text=alt_text, usage_context='hero', source_reference='settings:mainHeroImage')
            if saved:
                final_image = saved
        elif final_image:
            register_or_update_managed_image(final_image, "Homepage Main Hero Banner", alt_text, 'hero', 'settings:mainHeroImage')
        if 'settings' not in db or not isinstance(db['settings'], dict):
            db['settings'] = {}
        db['settings']['mainHeroImage'] = final_image if final_image is not None else default_hero_image
        db['settings']['mainHeroImageAlt'] = alt_text
        write_db(db)
        return JsonResponse({'success': True, 'heroImage': db['settings']['mainHeroImage'], 'heroImageAlt': alt_text})
    return JsonResponse({'error': 'Method not allowed'}, status=405)
