from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .models import Profile

from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login

def login_required_message(message):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.warning(request, message)
                return redirect_to_login(request.get_full_path())  # добавит ?next=
            return view(request, *args, **kwargs)
        return wrapper
    return decorator

def get_profile(user):
    """Профиль пользователя; создаётся, если его нет (например, у суперпользователя)."""
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile


def safe_redirect_url(request, url, default='base'):
    """Возвращает url, только если он ведёт на наш сайт, иначе страницу по умолчанию."""
    if url and url_has_allowed_host_and_scheme(
        url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return url
    return reverse(default)
