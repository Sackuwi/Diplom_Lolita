"""
Логика смены статусов заявок и записи в журнал.
"""
from django.db import transaction
from django.utils import timezone

from .models import (
    RepairHistory,
    RequestStatus,
    ServiceRequest,
    StatusLog,
    User,
    UserRole,
)


def _log_status(service_request: ServiceRequest, old: str, new: str, user: User) -> None:
    StatusLog.objects.create(
        request=service_request,
        old_status=old or "",
        new_status=new,
        changed_by=user,
    )


def specialist_may_set(from_status: str, to_status: str) -> bool:
    allowed = {
        (RequestStatus.ASSIGNED, RequestStatus.EN_ROUTE),
        (RequestStatus.EN_ROUTE, RequestStatus.ON_SITE),
        (RequestStatus.ON_SITE, RequestStatus.WAITING_PARTS),
        (RequestStatus.WAITING_PARTS, RequestStatus.ON_SITE),
        (RequestStatus.ON_SITE, RequestStatus.COMPLETED),
    }
    return (from_status, to_status) in allowed


@transaction.atomic
def set_request_status(
    service_request: ServiceRequest,
    new_status: str,
    user: User,
    *,
    repair_data: dict | None = None,
    force: bool = False,
) -> tuple[bool, str]:
    """
    Смена статуса с проверкой прав.
    repair_data — для перехода в completed: repair_details, materials_used, time_spent_minutes.
    """
    old = service_request.status
    if old == new_status:
        return True, "Без изменений"

    if not force and user.role == UserRole.SPECIALIST:
        prof = getattr(user, "specialist_profile", None)
        if not prof or service_request.specialist_id != prof.id:
            return False, "Не ваше назначение"
        if not specialist_may_set(old, new_status):
            return False, "Недопустимый переход статуса для специалиста"

    if new_status == RequestStatus.ASSIGNED and not service_request.specialist_id:
        return False, "Назначьте специалиста"

    if new_status == RequestStatus.COMPLETED:
        rd = repair_data or {}
        details = (rd.get("repair_details") or "").strip()
        if not details:
            if force and user.role == UserRole.DISPATCHER:
                details = "Закрыто диспетчером без отчёта специалиста"
            else:
                return False, "Заполните отчёт о выполненной работе"
        if not force and user.role == UserRole.SPECIALIST and old != RequestStatus.ON_SITE:
            return False, "Завершить можно только находясь «На месте»"
        repair_data = {**rd, "repair_details": details}

    service_request.status = new_status
    if new_status == RequestStatus.COMPLETED:
        service_request.completed_at = timezone.now()
        eq = service_request.equipment
        eq.last_repair_date = timezone.now().date()
        eq.save(update_fields=["last_repair_date"])

    service_request.save()
    _log_status(service_request, old, new_status, user)

    if new_status == RequestStatus.COMPLETED:
        RepairHistory.objects.update_or_create(
            request=service_request,
            defaults={
                "repair_details": repair_data.get("repair_details", "").strip(),
                "materials_used": (repair_data.get("materials_used") or "").strip(),
                "time_spent_minutes": int(repair_data.get("time_spent_minutes") or 0),
            },
        )

    return True, "OK"
