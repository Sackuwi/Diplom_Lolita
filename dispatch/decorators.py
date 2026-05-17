from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .models import UserRole


def role_required(*roles, login_url=None):
    """Декоратор: только указанные роли (значения UserRole)."""

    def decorator(view_func):
        @wraps(view_func)
        @login_required(login_url=login_url or "dispatch:login_dispatcher")
        def _wrapped(request, *args, **kwargs):
            if request.user.role not in roles:
                if request.user.is_dispatcher():
                    return redirect("dispatch:dashboard_dispatcher")
                return redirect("dispatch:dashboard_specialist")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


dispatcher_required = role_required(UserRole.DISPATCHER, login_url="dispatch:login_dispatcher")
specialist_required = role_required(UserRole.SPECIALIST, login_url="dispatch:login_specialist")
