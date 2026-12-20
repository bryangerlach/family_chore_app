import secrets
from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

from .models import FamilySettings


class FamilyGateMiddleware:
    """Require the household passcode before any app page is shown.

    Static files and the family login/logout pages stay reachable so the login
    screen can render. If no family passcode has been configured yet, the gate
    is inactive (a parent sets it from the Management Hub).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        exempt_prefixes = (
            settings.STATIC_URL,
            '/static/',
        )
        exempt_paths = {
            reverse('family_login'),
            reverse('family_logout'),
        }

        if path.startswith(tuple(prefix for prefix in exempt_prefixes if prefix)) or path in exempt_paths:
            return self.get_response(request)

        family_settings = FamilySettings.get_settings()
        if family_settings and family_settings.has_passcode:
            session_token = str(request.session.get('family_auth_token', ''))
            expected_token = family_settings.session_token()
            if (
                not request.session.get('is_family_authenticated')
                or not secrets.compare_digest(session_token, expected_token)
            ):
                query = urlencode({'next': request.get_full_path()}) if request.method == 'GET' else ''
                login_url = reverse('family_login')
                if query:
                    login_url = f"{login_url}?{query}"
                return redirect(login_url)

        return self.get_response(request)
