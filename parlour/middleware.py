from django.db import models
from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect
from django.utils import timezone


class URLRedirectMiddleware:
    """
    Executes active 301 / 302 redirects managed through the URL Redirect Manager (Requirement 7.4).
    Safely avoids redirect loops and leaves API/admin routes untouched.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if not path.startswith(('/api/', '/admin.html', '/django-admin/', '/css/', '/js/', '/assets/', '/uploads/')):
            try:
                from .models import URLRedirect
                norm_path = path.rstrip('/') or '/'
                alt_path = norm_path + '/' if norm_path != '/' else '/'

                rule = (
                    URLRedirect.objects.filter(is_active=True)
                    .filter(models.Q(old_path=path) | models.Q(old_path=norm_path) | models.Q(old_path=alt_path))
                    .first()
                )
                if rule:
                    dest = rule.new_destination
                    dest_clean = dest.split('#')[0].split('?')[0].rstrip('/') or '/'
                    if dest_clean != norm_path:
                        # Record hit count asynchronously/safely
                        URLRedirect.objects.filter(pk=rule.pk).update(
                            hit_count=models.F('hit_count') + 1,
                            last_accessed=timezone.now(),
                        )
                        if rule.redirect_type == 301:
                            return HttpResponsePermanentRedirect(dest)
                        return HttpResponseRedirect(dest)
            except Exception:
                pass

        return self.get_response(request)
