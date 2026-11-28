"""Opt-in, loopback-only development access for the writing admin tools."""
import hmac
import ipaddress
import json
import uuid
from pathlib import Path

from django.conf import settings
from django.core import signing
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

COOKIE_NAME = 'writing_dev_admin'
COOKIE_SALT = 'writing-dev-admin-v1'
LOCAL_HOSTS = {'localhost', '127.0.0.1', '::1'}


def dev_admin_is_enabled(request):
    if not (settings.DEBUG and getattr(settings, 'WRITING_DEV_ADMIN_ENABLED', False)
            and getattr(settings, 'WRITING_DEV_ADMIN_TOKEN', '')):
        return False
    host = request.get_host().split(':', 1)[0].strip('[]').lower()
    if host not in LOCAL_HOSTS:
        return False
    try:
        return ipaddress.ip_address(request.META.get('REMOTE_ADDR', '')).is_loopback
    except ValueError:
        return False


def dev_admin_user_id(request):
    if not dev_admin_is_enabled(request):
        return None
    try:
        payload = signing.loads(request.COOKIES.get(COOKIE_NAME, ''), salt=COOKIE_SALT, max_age=3600)
        user_id = str(uuid.UUID(payload.get('sub', '')))
        return user_id
    except (signing.BadSignature, TypeError, ValueError, AttributeError):
        return None


def _local_error(status=404):
    return JsonResponse({'detail': 'Local development admin is unavailable.'}, status=status)


@require_GET
def dev_admin_page(request):
    if not dev_admin_is_enabled(request):
        return _local_error()
    page = Path(__file__).resolve().parent / 'templates' / 'dev_admin.html'
    return HttpResponse(page.read_text(encoding='utf-8'), content_type='text/html; charset=utf-8')


@csrf_exempt
@require_POST
def dev_admin_login(request):
    if not dev_admin_is_enabled(request):
        return _local_error()
    origin = request.headers.get('Origin')
    if origin:
        from urllib.parse import urlparse
        parsed = urlparse(origin)
        if parsed.scheme != 'http' or parsed.hostname not in LOCAL_HOSTS:
            return _local_error(403)
    try:
        payload = json.loads(request.body or b'{}')
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'detail': 'Invalid request.'}, status=400)
    token = payload.get('token', '') if isinstance(payload, dict) else ''
    if not isinstance(token, str) or not hmac.compare_digest(token, settings.WRITING_DEV_ADMIN_TOKEN):
        return JsonResponse({'detail': 'Invalid development admin token.'}, status=401)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM auth_users WHERE role = 'admin' AND is_active = TRUE AND email_verified = TRUE ORDER BY id LIMIT 1")
            row = cursor.fetchone()
    except Exception:
        return JsonResponse({'detail': 'Could not verify an active admin account in Supabase.'}, status=503)
    if not row:
        return JsonResponse({'detail': 'No active verified admin account exists in Supabase.'}, status=503)
    response = JsonResponse({'ok': True})
    response.set_cookie(COOKIE_NAME, signing.dumps({'sub': str(row[0])}, salt=COOKIE_SALT),
                        max_age=3600, httponly=True, secure=False, samesite='Strict', path='/')
    return response


@csrf_exempt
@require_POST
def dev_admin_logout(request):
    if not dev_admin_is_enabled(request):
        return _local_error()
    response = JsonResponse({'ok': True})
    response.delete_cookie(COOKIE_NAME, path='/', samesite='Strict')
    return response
