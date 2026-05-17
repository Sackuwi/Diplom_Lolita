def nav_role(request):
    """Подсветка меню и роль в шаблонах."""
    u = request.user if request.user.is_authenticated else None
    return {
        "is_dispatcher": bool(u and u.is_dispatcher()),
        "is_specialist": bool(u and u.is_specialist_user()),
    }
