import base64
import hashlib
import io
import random
import re
import threading
import time
from pathlib import Path
from PIL import Image, ImageOps

from .db_manager import read_db, write_db
from .models import BlogPost, DynamicPage, ManagedImage, PageContentSection, PageSEO

BASE_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = BASE_DIR / 'public'
UPLOADS_DIR = PUBLIC_DIR / 'uploads'

ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp', 'gif'}
MAX_IMAGE_DIMENSION = 1600
WEBP_QUALITY = 80

_bg_opt_started = False
_bg_lock = threading.Lock()


def derive_meaningful_alt_from_title(title_or_context, fallback="Joe's Nails Bar & Legend K Beauty Academy"):
    """
    Derive a clean, human-readable description if custom alt text is not provided.
    """
    text = (title_or_context or '').strip()
    if not text or re.match(r'^(upload|img|image|photo|pic)[\-_]?\d+', text, re.IGNORECASE):
        return fallback
    text = re.sub(r'\.(jpg|jpeg|png|webp|gif)$', '', text, flags=re.IGNORECASE)
    text = text.replace('_', ' ').replace('-', ' ').strip()
    return text or fallback


def save_and_optimize_base64_image(
    base64_str,
    title="Uploaded Image",
    alt_text="",
    usage_context="site_asset",
    source_reference="",
    max_dimension=MAX_IMAGE_DIMENSION,
    quality=WEBP_QUALITY,
):
    """
    Validates, resizes, compresses, and converts uploaded base64 images directly
    into optimized format in real time. Deduplicates via SHA-256 hash.
    """
    if not base64_str or not isinstance(base64_str, str):
        return None

    match = re.match(r'^data:image/([a-zA-Z0-9\+\.]+);base64,(.+)$', base64_str.strip(), re.DOTALL)
    if not match:
        return None

    raw_ext = match.group(1).lower()
    if '+' in raw_ext:
        raw_ext = raw_ext.split('+')[0]
    if raw_ext == 'jpeg':
        raw_ext = 'jpg'

    if raw_ext not in ALLOWED_EXTENSIONS:
        return None

    try:
        raw_bytes = base64.b64decode(match.group(2).strip())
    except Exception:
        return None

    return process_and_store_image_bytes(
        raw_bytes=raw_bytes,
        ext=raw_ext,
        title=title,
        alt_text=alt_text,
        usage_context=usage_context,
        source_reference=source_reference,
        max_dimension=max_dimension,
        quality=quality,
    )


def process_and_store_image_bytes(
    raw_bytes,
    ext='jpg',
    title="Uploaded Image",
    alt_text="",
    usage_context="site_asset",
    source_reference="",
    max_dimension=MAX_IMAGE_DIMENSION,
    quality=WEBP_QUALITY,
):
    """
    Validates image bytes with Pillow, deduplicates by SHA-256 hash,
    resizes oversized dimensions, and saves directly as an optimized .webp file in real time.
    """
    if not raw_bytes:
        return None

    original_size = len(raw_bytes)
    file_hash = hashlib.sha256(raw_bytes).hexdigest()

    existing = ManagedImage.objects.filter(file_hash=file_hash).first()
    meaningful_alt = (alt_text or '').strip() or derive_meaningful_alt_from_title(title)

    if existing and (PUBLIC_DIR / existing.image_url.lstrip('/')).exists():
        if alt_text and alt_text.strip():
            existing.alt_text = meaningful_alt
        if title and title.strip() and existing.title == "Uploaded Image":
            existing.title = title.strip()
        if source_reference and not existing.source_reference:
            existing.source_reference = source_reference
        existing.save()
        fast_url = existing.webp_url if (existing.webp_url and (PUBLIC_DIR / existing.webp_url.lstrip('/')).exists()) else existing.image_url
        return {
            'url': fast_url,
            'webp_url': fast_url,
            'alt_text': existing.alt_text,
            'width': existing.width,
            'height': existing.height,
            'original_size': existing.original_size_bytes,
            'optimized_size': existing.optimized_size_bytes,
            'managed_id': existing.id,
        }

    try:
        verify_img = Image.open(io.BytesIO(raw_bytes))
        verify_img.verify()
        img = Image.open(io.BytesIO(raw_bytes))
        img = ImageOps.exif_transpose(img)
    except Exception as exc:
        print(f"[ImageOptimizer] Invalid image rejected: {exc}")
        return None

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    width, height = img.size
    if width > max_dimension or height > max_dimension:
        img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
        width, height = img.size

    timestamp_slug = f"{int(time.time() * 1000)}-{random.randint(100, 999)}"
    base_filename = f"upload-{timestamp_slug}"
    webp_filename = f"{base_filename}.webp"
    webp_path = UPLOADS_DIR / webp_filename

    out_buffer = io.BytesIO()
    webp_img = img.convert('RGBA') if img.mode in ('RGBA', 'LA', 'P') else img.convert('RGB')
    webp_img.save(out_buffer, format='WEBP', quality=quality, method=4)
    webp_bytes = out_buffer.getvalue()

    with open(webp_path, 'wb') as wf:
        wf.write(webp_bytes)

    primary_url = f"/uploads/{webp_filename}"
    optimized_size = len(webp_bytes)

    managed, _ = ManagedImage.objects.update_or_create(
        image_url=primary_url,
        defaults={
            'title': (title or 'Uploaded Image').strip(),
            'webp_url': primary_url,
            'alt_text': meaningful_alt,
            'usage_context': usage_context,
            'source_reference': source_reference,
            'original_size_bytes': original_size,
            'optimized_size_bytes': optimized_size,
            'webp_size_bytes': optimized_size,
            'width': width,
            'height': height,
            'format_name': 'WEBP',
            'is_optimized': True,
            'file_hash': file_hash,
        },
    )

    return {
        'url': primary_url,
        'webp_url': primary_url,
        'alt_text': managed.alt_text,
        'width': width,
        'height': height,
        'original_size': original_size,
        'optimized_size': optimized_size,
        'managed_id': managed.id,
    }


def optimize_existing_managed_image(managed_image):
    """
    Compresses an existing disk image tracked by ManagedImage and generates its fast .webp version.
    """
    if not managed_image or not managed_image.image_url:
        return False

    rel_path = managed_image.image_url.lstrip('/')
    disk_path = PUBLIC_DIR / rel_path
    if not disk_path.exists() or not disk_path.is_file():
        return False

    # Skip if already optimized and webp file exists on disk
    if managed_image.is_optimized and managed_image.webp_url:
        webp_check = PUBLIC_DIR / managed_image.webp_url.lstrip('/')
        if webp_check.exists():
            return True

    try:
        raw_bytes = disk_path.read_bytes()
        orig_size = len(raw_bytes)
        if managed_image.original_size_bytes == 0:
            managed_image.original_size_bytes = orig_size

        file_hash = hashlib.sha256(raw_bytes).hexdigest()
        img = Image.open(io.BytesIO(raw_bytes))
        img = ImageOps.exif_transpose(img)
        width, height = img.size

        if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
            img.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION), Image.Resampling.LANCZOS)
            width, height = img.size

        webp_url = managed_image.webp_url
        webp_size = managed_image.webp_size_bytes
        if disk_path.suffix.lower() != '.webp':
            webp_disk_path = disk_path.with_suffix('.webp')
            webp_buf = io.BytesIO()
            webp_img = img.convert('RGBA') if img.mode in ('RGBA', 'LA', 'P') else img.convert('RGB')
            webp_img.save(webp_buf, format='WEBP', quality=WEBP_QUALITY, method=4)
            webp_bytes = webp_buf.getvalue()
            webp_disk_path.write_bytes(webp_bytes)
            webp_rel = '/' + webp_disk_path.relative_to(PUBLIC_DIR).as_posix()
            webp_url = webp_rel
            webp_size = len(webp_bytes)
        else:
            out_buf = io.BytesIO()
            webp_img = img.convert('RGBA') if img.mode in ('RGBA', 'LA', 'P') else img.convert('RGB')
            webp_img.save(out_buf, format='WEBP', quality=WEBP_QUALITY, method=4)
            comp_bytes = out_buf.getvalue()
            if len(comp_bytes) < orig_size:
                disk_path.write_bytes(comp_bytes)
                webp_size = len(comp_bytes)
            else:
                webp_size = orig_size
            webp_url = managed_image.image_url

        managed_image.width = width
        managed_image.height = height
        managed_image.webp_url = webp_url
        managed_image.webp_size_bytes = webp_size
        managed_image.optimized_size_bytes = min(orig_size, webp_size) if webp_size > 0 else orig_size
        managed_image.format_name = 'WEBP'
        managed_image.file_hash = file_hash
        managed_image.is_optimized = True
        managed_image.save()
        return True
    except Exception as exc:
        print(f"[ImageOptimizer] Failed to optimize {managed_image.image_url}: {exc}")
        return False


def convert_all_public_images_in_background():
    """
    Runs silently in a background thread to ensure every image in public/uploads/ and public/assets/
    has a fast .webp companion file on disk and all ManagedImage records are optimized.
    """
    try:
        for folder in (PUBLIC_DIR / 'uploads', PUBLIC_DIR / 'assets'):
            if not folder.exists():
                continue
            for img_path in folder.iterdir():
                if not img_path.is_file():
                    continue
                if img_path.suffix.lower() not in ('.jpg', '.jpeg', '.png'):
                    continue
                webp_companion = img_path.with_suffix('.webp')
                if webp_companion.exists() and webp_companion.stat().st_size > 0:
                    continue
                try:
                    raw_bytes = img_path.read_bytes()
                    img = Image.open(io.BytesIO(raw_bytes))
                    img = ImageOps.exif_transpose(img)
                    if img.width > MAX_IMAGE_DIMENSION or img.height > MAX_IMAGE_DIMENSION:
                        img.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION), Image.Resampling.LANCZOS)
                    webp_img = img.convert('RGBA') if img.mode in ('RGBA', 'LA', 'P') else img.convert('RGB')
                    buf = io.BytesIO()
                    webp_img.save(buf, format='WEBP', quality=WEBP_QUALITY, method=4)
                    webp_companion.write_bytes(buf.getvalue())
                except Exception:
                    pass

        for managed in ManagedImage.objects.filter(is_optimized=False):
            optimize_existing_managed_image(managed)
    except Exception:
        pass


def ensure_background_optimization_started():
    global _bg_opt_started
    if _bg_opt_started:
        return
    with _bg_lock:
        if _bg_opt_started:
            return
        _bg_opt_started = True
        t = threading.Thread(target=convert_all_public_images_in_background, daemon=True)
        t.start()


def get_fast_image_url(image_url):
    """
    Given an image URL like '/uploads/photo.jpg' or '/assets/hero.png',
    returns the compressed .webp path if it exists on disk for faster loading.
    """
    if not image_url or not isinstance(image_url, str) or image_url.startswith(('http://', 'https://', 'data:')):
        return image_url
    norm = '/' + image_url.lstrip('/')
    if norm.lower().endswith('.webp'):
        return norm
    rel = norm.lstrip('/')
    disk_path = PUBLIC_DIR / rel
    webp_path = disk_path.with_suffix('.webp')
    if webp_path.exists():
        return '/' + webp_path.relative_to(PUBLIC_DIR).as_posix()
    return norm


def get_alt_text_map():
    """
    Returns a dictionary mapping normalized image_url (and its .webp equivalent) -> meaningful alt_text.
    """
    ensure_background_optimization_started()
    mapping = {}
    for img in ManagedImage.objects.all():
        if img.image_url and img.alt_text:
            url_norm = '/' + img.image_url.lstrip('/')
            mapping[url_norm] = img.alt_text
            mapping[img.image_url] = img.alt_text
            mapping[img.image_url.lstrip('/')] = img.alt_text
            if img.webp_url:
                w_norm = '/' + img.webp_url.lstrip('/')
                mapping[w_norm] = img.alt_text
                mapping[img.webp_url.lstrip('/')] = img.alt_text
    return mapping


def sync_alt_text_across_records(managed_image):
    if not managed_image or not managed_image.image_url:
        return

    target_urls = {
        '/' + managed_image.image_url.lstrip('/'),
        managed_image.image_url.lstrip('/'),
    }
    if managed_image.webp_url:
        target_urls.add('/' + managed_image.webp_url.lstrip('/'))
        target_urls.add(managed_image.webp_url.lstrip('/'))

    new_alt = managed_image.alt_text

    db = read_db()
    changed = False

    for srv in db.get('services', []):
        if srv.get('image', '') in target_urls:
            srv['altText'] = new_alt
            changed = True

    for gal in db.get('gallery', []):
        if gal.get('image', '') in target_urls:
            gal['altText'] = new_alt
            changed = True

    for crs in db.get('academy_courses', []):
        if crs.get('image', '') in target_urls:
            crs['altText'] = new_alt
            changed = True

    for agal in db.get('academy_gallery', []):
        if agal.get('image', '') in target_urls:
            agal['altText'] = new_alt
            changed = True

    settings_dict = db.get('settings', {})
    if settings_dict.get('mainHeroImage') in target_urls:
        settings_dict['mainHeroImageAlt'] = new_alt
        db['settings'] = settings_dict
        changed = True

    acad_media = db.get('academy_media', {})
    if acad_media.get('heroImage') in target_urls:
        acad_media['heroImageAlt'] = new_alt
        changed = True
    if acad_media.get('homeImage') in target_urls:
        acad_media['homeImageAlt'] = new_alt
        changed = True
    if acad_media.get('kitImage') in target_urls:
        acad_media['kitImageAlt'] = new_alt
        changed = True
    if changed:
        write_db(db)

    url_list = list(target_urls)
    BlogPost.objects.filter(featured_image__in=url_list).update(featured_image_alt=new_alt)
    DynamicPage.objects.filter(featured_image__in=url_list).update(featured_image_alt=new_alt)
    PageContentSection.objects.filter(image_url__in=url_list).update(image_alt=new_alt)
    PageSEO.objects.filter(og_image__in=url_list).update(og_image_alt=new_alt)


def register_or_update_managed_image(image_url, title, alt_text="", usage_context="site_asset", source_reference=""):
    if not image_url or not isinstance(image_url, str) or image_url.startswith('data:'):
        return None

    norm_url = image_url if image_url.startswith('http') else ('/' + image_url.lstrip('/'))
    meaningful_alt = (alt_text or '').strip() or derive_meaningful_alt_from_title(title)

    managed = ManagedImage.objects.filter(image_url=norm_url).first()
    if managed:
        updated = False
        if alt_text and alt_text.strip() and managed.alt_text != alt_text.strip():
            managed.alt_text = alt_text.strip()
            updated = True
        if title and title.strip() and managed.title != title.strip():
            managed.title = title.strip()
            updated = True
        if usage_context and managed.usage_context == 'site_asset' and usage_context != 'site_asset':
            managed.usage_context = usage_context
            updated = True
        if source_reference and not managed.source_reference:
            managed.source_reference = source_reference
            updated = True
        if updated:
            managed.save()
        if not managed.is_optimized and not norm_url.startswith('http'):
            threading.Thread(target=optimize_existing_managed_image, args=(managed,), daemon=True).start()
        return managed

    width = 0
    height = 0
    orig_size = 0
    fmt = ''
    if not norm_url.startswith('http'):
        disk_path = PUBLIC_DIR / norm_url.lstrip('/')
        if disk_path.exists() and disk_path.is_file():
            try:
                orig_size = disk_path.stat().st_size
                with Image.open(disk_path) as im:
                    width, height = im.size
                    fmt = (im.format or '').upper()
            except Exception:
                pass

    managed = ManagedImage.objects.create(
        title=(title or 'Website Image').strip(),
        image_url=norm_url,
        alt_text=meaningful_alt,
        usage_context=usage_context,
        source_reference=source_reference,
        original_size_bytes=orig_size,
        optimized_size_bytes=orig_size,
        width=width,
        height=height,
        format_name=fmt,
        is_optimized=False,
    )
    if not norm_url.startswith('http'):
        optimize_existing_managed_image(managed)
    return managed
