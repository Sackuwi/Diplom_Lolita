import csv
import json
from collections import Counter
from datetime import timedelta
from io import BytesIO

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from openpyxl import Workbook

from .decorators import dispatcher_required, specialist_required
from .forms import (
    AssignSpecialistForm,
    ClientForm,
    DispatcherStatusForm,
    EquipmentForm,
    RepairCompleteForm,
    ReportFilterForm,
    RequestCommentForm,
    RoleLoginForm,
    ServiceRequestForm,
    SpecialistCreateForm,
)
from .models import (
    Client,
    Equipment,
    RepairHistory,
    RequestPriority,
    RequestStatus,
    ServiceRequest,
    Specialist,
    StatusLog,
    UserRole,
)
from .status_service import set_request_status


def root_redirect(request):
    if request.user.is_authenticated:
        if request.user.is_dispatcher():
            return redirect("dispatch:dashboard_dispatcher")
        return redirect("dispatch:dashboard_specialist")
    return redirect("dispatch:login_dispatcher")


def login_dispatcher(request):
    if request.user.is_authenticated and request.user.is_dispatcher():
        return redirect("dispatch:dashboard_dispatcher")
    if request.method == "POST":
        form = RoleLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if not user.is_dispatcher():
                messages.error(request, "Эта страница входа только для диспетчеров.")
                return redirect("dispatch:login_dispatcher")
            login(request, user)
            return redirect("dispatch:dashboard_dispatcher")
    else:
        form = RoleLoginForm(request)
    return render(request, "dispatch/login_dispatcher.html", {"form": form})


def login_specialist(request):
    if request.user.is_authenticated and request.user.is_specialist_user():
        return redirect("dispatch:dashboard_specialist")
    if request.method == "POST":
        form = RoleLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if not user.is_specialist_user():
                messages.error(request, "Эта страница входа только для выездных специалистов.")
                return redirect("dispatch:login_specialist")
            login(request, user)
            return redirect("dispatch:dashboard_specialist")
    else:
        form = RoleLoginForm(request)
    return render(request, "dispatch/login_specialist.html", {"form": form})


@login_required
def logout_view(request):
    logout(request)
    return redirect("dispatch:login_dispatcher")


# ——— Диспетчер ———


@dispatcher_required
def dashboard_dispatcher(request):
    today = timezone.now().date()
    week_ago = today - timedelta(days=13)
    new_count = ServiceRequest.objects.filter(status=RequestStatus.NEW).count()
    active_statuses = RequestStatus.active_statuses()
    active_count = ServiceRequest.objects.filter(status__in=active_statuses).count()
    specialists = Specialist.objects.filter(is_active=True).select_related("user")
    spec_load = [(s, s.active_requests_count()) for s in specialists]

    daily = (
        ServiceRequest.objects.filter(created_at__date__gte=week_ago)
        .values("created_at__date")
        .annotate(c=Count("id"))
        .order_by("created_at__date")
    )
    day_map = {row["created_at__date"]: row["c"] for row in daily}
    labels = []
    data = []
    for i in range(14):
        d = week_ago + timedelta(days=i)
        labels.append(d.strftime("%d.%m"))
        data.append(day_map.get(d, 0))

    return render(
        request,
        "dispatch/dispatcher_dashboard.html",
        {
            "new_count": new_count,
            "active_count": active_count,
            "spec_load": spec_load,
            "chart_labels": json.dumps(labels),
            "chart_data": json.dumps(data),
        },
    )


@dispatcher_required
def client_list(request):
    q = request.GET.get("q", "").strip()
    qs = Client.objects.all()
    if q:
        qs = qs.filter(
            Q(name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q) | Q(address__icontains=q)
        )
    return render(request, "dispatch/client_list.html", {"clients": qs, "q": q})


@dispatcher_required
def client_edit(request, pk=None):
    obj = get_object_or_404(Client, pk=pk) if pk else None
    if request.method == "POST":
        form = ClientForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Клиент сохранён.")
            return redirect("dispatch:client_list")
    else:
        form = ClientForm(instance=obj)
    return render(request, "dispatch/client_form.html", {"form": form, "object": obj})


@dispatcher_required
def client_delete(request, pk):
    obj = get_object_or_404(Client, pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(request, "Клиент удалён.")
        return redirect("dispatch:client_list")
    return render(request, "dispatch/confirm_delete.html", {"object": obj, "title": "Удалить клиента?"})


@dispatcher_required
def equipment_list(request):
    q = request.GET.get("q", "").strip()
    qs = Equipment.objects.select_related("client")
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(serial_number__icontains=q)
            | Q(type__icontains=q)
            | Q(client__name__icontains=q)
        )
    return render(request, "dispatch/equipment_list.html", {"items": qs, "q": q})


@dispatcher_required
def equipment_edit(request, pk=None):
    obj = get_object_or_404(Equipment, pk=pk) if pk else None
    if request.method == "POST":
        form = EquipmentForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Оборудование сохранено.")
            return redirect("dispatch:equipment_list")
    else:
        form = EquipmentForm(instance=obj)
    return render(request, "dispatch/equipment_form.html", {"form": form, "object": obj})


@dispatcher_required
def equipment_delete(request, pk):
    obj = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(request, "Оборудование удалено.")
        return redirect("dispatch:equipment_list")
    return render(request, "dispatch/confirm_delete.html", {"object": obj, "title": "Удалить оборудование?"})


@dispatcher_required
def equipment_history(request, pk):
    eq = get_object_or_404(Equipment, pk=pk)
    repairs = (
        ServiceRequest.objects.filter(equipment=eq)
        .select_related("specialist__user", "repair_report")
        .order_by("-created_at")
    )
    return render(
        request,
        "dispatch/equipment_history.html",
        {"equipment": eq, "repairs": repairs},
    )


@dispatcher_required
def specialist_list(request):
    specs = Specialist.objects.select_related("user").order_by("-is_active", "user__last_name")
    rows = [(s, s.active_requests_count(), ServiceRequest.objects.filter(specialist=s).count()) for s in specs]
    return render(request, "dispatch/specialist_list.html", {"rows": rows})


@dispatcher_required
def specialist_add(request):
    if request.method == "POST":
        form = SpecialistCreateForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Специалист создан.")
            return redirect("dispatch:specialist_list")
    else:
        form = SpecialistCreateForm()
    return render(request, "dispatch/specialist_form.html", {"form": form})


def _filter_requests(qs, request):
    st = request.GET.get("status")
    if st == "in_progress":
        qs = qs.filter(status__in=RequestStatus.active_statuses())
    elif st:
        qs = qs.filter(status=st)
    df = request.GET.get("date_from")
    dt = request.GET.get("date_to")
    if df:
        qs = qs.filter(created_at__date__gte=df)
    if dt:
        qs = qs.filter(created_at__date__lte=dt)
    sid = request.GET.get("specialist")
    if sid:
        qs = qs.filter(specialist_id=sid)
    cid = request.GET.get("client")
    if cid:
        qs = qs.filter(client_id=cid)
    return qs


@dispatcher_required
def request_list_dispatcher(request):
    qs = ServiceRequest.objects.select_related("client", "equipment", "specialist__user")
    qs = _filter_requests(qs, request)
    return render(
        request,
        "dispatch/request_list_dispatcher.html",
        {
            "requests": qs.order_by("-created_at"),
            "filters": request.GET,
            "status_choices": RequestStatus.choices,
            "specialists": Specialist.objects.filter(is_active=True),
            "clients": Client.objects.all(),
        },
    )


@dispatcher_required
def request_create(request):
    if request.method == "POST":
        form = ServiceRequestForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Заявка создана.")
            return redirect("dispatch:request_list_dispatcher")
    else:
        form = ServiceRequestForm()
    return render(request, "dispatch/request_form.html", {"form": form, "title": "Новая заявка"})


@dispatcher_required
def request_edit(request, pk):
    obj = get_object_or_404(ServiceRequest, pk=pk)
    if request.method == "POST":
        form = ServiceRequestForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Заявка обновлена.")
            return redirect("dispatch:request_detail_dispatcher", pk=pk)
    else:
        form = ServiceRequestForm(instance=obj)
    return render(request, "dispatch/request_form.html", {"form": form, "title": f"Заявка #{pk}", "object": obj})


@dispatcher_required
def request_detail_dispatcher(request, pk):
    obj = get_object_or_404(
        ServiceRequest.objects.select_related("client", "equipment", "specialist__user"),
        pk=pk,
    )
    assign_form = AssignSpecialistForm(request_obj=obj)
    status_form = DispatcherStatusForm(initial={"status": obj.status})
    comment_form = RequestCommentForm()
    repair_form = RepairCompleteForm()
    logs = obj.status_logs.select_related("changed_by").order_by("-changed_at")
    comments = obj.comments.select_related("author").order_by("created_at")
    if request.method == "POST":
        if "assign" in request.POST:
            assign_form = AssignSpecialistForm(request.POST, request_obj=obj)
            if assign_form.is_valid():
                spec = assign_form.cleaned_data["specialist"]
                obj.specialist = spec
                obj.save(update_fields=["specialist", "updated_at"])
                ok, msg = set_request_status(obj, RequestStatus.ASSIGNED, request.user, force=True)
                if ok:
                    messages.success(request, "Специалист назначен.")
                else:
                    messages.error(request, msg)
                return redirect("dispatch:request_detail_dispatcher", pk=pk)
        elif "reassign" in request.POST:
            assign_form = AssignSpecialistForm(request.POST, request_obj=obj)
            if assign_form.is_valid():
                obj.specialist = assign_form.cleaned_data["specialist"]
                obj.save(update_fields=["specialist", "updated_at"])
                messages.success(request, "Специалист переназначен.")
                return redirect("dispatch:request_detail_dispatcher", pk=pk)
        elif "set_status" in request.POST:
            status_form = DispatcherStatusForm(request.POST)
            if status_form.is_valid():
                new_st = status_form.cleaned_data["status"]
                rd = None
                if new_st == RequestStatus.COMPLETED:
                    repair_form = RepairCompleteForm(request.POST)
                    rd = repair_form.cleaned_data if repair_form.is_valid() else {}
                ok, msg = set_request_status(obj, new_st, request.user, repair_data=rd, force=True)
                if ok:
                    obj.refresh_from_db()
                    messages.success(request, "Статус обновлён.")
                else:
                    messages.error(request, msg)
                return redirect("dispatch:request_detail_dispatcher", pk=pk)
        elif "comment" in request.POST:
            comment_form = RequestCommentForm(request.POST)
            if comment_form.is_valid():
                from .models import RequestComment

                RequestComment.objects.create(
                    request=obj,
                    author=request.user,
                    text=comment_form.cleaned_data["text"],
                )
                messages.success(request, "Комментарий добавлен.")
                return redirect("dispatch:request_detail_dispatcher", pk=pk)
    return render(
        request,
        "dispatch/request_detail_dispatcher.html",
        {
            "object": obj,
            "assign_form": assign_form,
            "status_form": status_form,
            "comment_form": comment_form,
            "repair_form": repair_form,
            "logs": logs,
            "comments": comments,
        },
    )


@dispatcher_required
def request_delete(request, pk):
    obj = get_object_or_404(ServiceRequest, pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(request, "Заявка удалена.")
        return redirect("dispatch:request_list_dispatcher")
    return render(request, "dispatch/confirm_delete.html", {"object": obj, "title": "Удалить заявку?"})


@dispatcher_required
def reports(request):
    form = ReportFilterForm(request.GET or None)
    table_rows = []
    chart_labels = []
    chart_values = []
    report_type = None
    if form.is_bound and form.is_valid():
        report_type = form.cleaned_data["report_type"]
        d1 = form.cleaned_data["date_from"]
        d2 = form.cleaned_data["date_to"]
        qs = ServiceRequest.objects.filter(created_at__date__gte=d1, created_at__date__lte=d2)
        if report_type == ReportFilterForm.REPORT_COUNTS:
            by_day = (
                qs.values("created_at__date")
                .annotate(c=Count("id"))
                .order_by("created_at__date")
            )
            for row in by_day:
                table_rows.append({"Дата": row["created_at__date"], "Заявок": row["c"]})
                chart_labels.append(str(row["created_at__date"]))
                chart_values.append(row["c"])
        elif report_type == ReportFilterForm.REPORT_LABOR:
            data = (
                RepairHistory.objects.filter(
                    created_at__date__gte=d1,
                    created_at__date__lte=d2,
                )
                .values("request__specialist__user__first_name", "request__specialist__user__last_name")
                .annotate(total_min=Sum("time_spent_minutes"))
            )
            for row in data:
                name = f"{row['request__specialist__user__first_name'] or ''} {row['request__specialist__user__last_name'] or ''}".strip()
                table_rows.append({"Специалист": name or "—", "Минут": row["total_min"] or 0})
        elif report_type == ReportFilterForm.REPORT_ISSUES:
            texts = list(qs.values_list("description", flat=True))
            tokens = []
            for t in texts:
                for w in (t or "").lower().replace(",", " ").split():
                    if len(w) > 4:
                        tokens.append(w)
            cnt = Counter(tokens).most_common(15)
            for w, c in cnt:
                table_rows.append({"Фрагмент описания": w, "Кол-во": c})
                chart_labels.append(w)
                chart_values.append(c)
    return render(
        request,
        "dispatch/reports.html",
        {
            "form": form,
            "table_rows": table_rows,
            "chart_labels": json.dumps(chart_labels),
            "chart_values": json.dumps(chart_values),
            "report_type": report_type,
            "querystring": request.GET.urlencode(),
        },
    )


@dispatcher_required
def reports_export_xlsx(request):
    form = ReportFilterForm(request.GET or None)
    if not form.is_valid():
        messages.error(request, "Укажите корректный период и тип отчёта для экспорта.")
        return redirect("dispatch:reports")
    report_type = form.cleaned_data["report_type"]
    d1 = form.cleaned_data["date_from"]
    d2 = form.cleaned_data["date_to"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Отчёт"
    if report_type == ReportFilterForm.REPORT_COUNTS:
        qs = ServiceRequest.objects.filter(created_at__date__gte=d1, created_at__date__lte=d2)
        ws.append(["Дата", "Количество заявок"])
        for row in (
            qs.values("created_at__date").annotate(c=Count("id")).order_by("created_at__date")
        ):
            ws.append([str(row["created_at__date"]), row["c"]])
    elif report_type == ReportFilterForm.REPORT_LABOR:
        ws.append(["Специалист", "Минут"])
        data = (
            RepairHistory.objects.filter(
                created_at__date__gte=d1,
                created_at__date__lte=d2,
            )
            .values("request__specialist__user__first_name", "request__specialist__user__last_name")
            .annotate(total_min=Sum("time_spent_minutes"))
        )
        for row in data:
            name = f"{row['request__specialist__user__first_name'] or ''} {row['request__specialist__user__last_name'] or ''}".strip()
            ws.append([name or "—", row["total_min"] or 0])
    else:
        ws.append(["Слово", "Количество"])
        qs = ServiceRequest.objects.filter(created_at__date__gte=d1, created_at__date__lte=d2)
        texts = list(qs.values_list("description", flat=True))
        tokens = []
        for t in texts:
            for w in (t or "").lower().replace(",", " ").split():
                if len(w) > 4:
                    tokens.append(w)
        for w, c in Counter(tokens).most_common(50):
            ws.append([w, c])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return FileResponse(
        buf,
        as_attachment=True,
        filename=f"report_{report_type}_{d1}_{d2}.xlsx",
    )


@dispatcher_required
def reports_export_csv(request):
    form = ReportFilterForm(request.GET or None)
    if not form.is_valid():
        messages.error(request, "Укажите корректный период и тип отчёта для экспорта.")
        return redirect("dispatch:reports")
    report_type = form.cleaned_data["report_type"]
    d1 = form.cleaned_data["date_from"]
    d2 = form.cleaned_data["date_to"]
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="report_{report_type}_{d1}_{d2}.csv"'
    writer = csv.writer(response)
    if report_type == ReportFilterForm.REPORT_COUNTS:
        writer.writerow(["Дата", "Количество"])
        qs = ServiceRequest.objects.filter(created_at__date__gte=d1, created_at__date__lte=d2)
        for row in (
            qs.values("created_at__date").annotate(c=Count("id")).order_by("created_at__date")
        ):
            writer.writerow([row["created_at__date"], row["c"]])
    elif report_type == ReportFilterForm.REPORT_LABOR:
        writer.writerow(["Специалист", "Минут"])
        data = (
            RepairHistory.objects.filter(
                created_at__date__gte=d1,
                created_at__date__lte=d2,
            )
            .values("request__specialist__user__first_name", "request__specialist__user__last_name")
            .annotate(total_min=Sum("time_spent_minutes"))
        )
        for row in data:
            name = f"{row['request__specialist__user__first_name'] or ''} {row['request__specialist__user__last_name'] or ''}".strip()
            writer.writerow([name or "—", row["total_min"] or 0])
    else:
        writer.writerow(["Слово", "Количество"])
        qs = ServiceRequest.objects.filter(created_at__date__gte=d1, created_at__date__lte=d2)
        texts = list(qs.values_list("description", flat=True))
        tokens = []
        for t in texts:
            for w in (t or "").lower().replace(",", " ").split():
                if len(w) > 4:
                    tokens.append(w)
        for w, c in Counter(tokens).most_common(50):
            writer.writerow([w, c])
    return response


# ——— Специалист ———


@specialist_required
def specialist_request_list(request):
    prof = request.user.specialist_profile
    qs = ServiceRequest.objects.filter(specialist=prof).select_related("client", "equipment").order_by(
        "-created_at"
    )
    return render(request, "dispatch/specialist_request_list.html", {"requests": qs})


@specialist_required
def dashboard_specialist(request):
    prof = request.user.specialist_profile
    mine = ServiceRequest.objects.filter(specialist=prof).order_by("-created_at")
    active = mine.filter(status__in=RequestStatus.active_statuses())
    done = mine.filter(status__in=[RequestStatus.COMPLETED, RequestStatus.CLOSED]).count()
    return render(
        request,
        "dispatch/specialist_dashboard.html",
        {"active": active, "total_assigned": mine.count(), "done": done},
    )


@specialist_required
def specialist_request_detail(request, pk):
    prof = request.user.specialist_profile
    obj = get_object_or_404(ServiceRequest, pk=pk, specialist=prof)
    repair_form = RepairCompleteForm()
    if request.method == "POST" and "comment" in request.POST:
        cf = RequestCommentForm(request.POST)
        if cf.is_valid():
            from .models import RequestComment

            RequestComment.objects.create(request=obj, author=request.user, text=cf.cleaned_data["text"])
            messages.success(request, "Комментарий добавлен.")
            return redirect("dispatch:specialist_request_detail", pk=pk)
    comment_form = RequestCommentForm()
    logs = obj.status_logs.select_related("changed_by").order_by("-changed_at")
    comments = obj.comments.select_related("author").order_by("created_at")
    return render(
        request,
        "dispatch/specialist_request_detail.html",
        {
            "object": obj,
            "repair_form": repair_form,
            "comment_form": comment_form,
            "logs": logs,
            "comments": comments,
        },
    )


@specialist_required
def equipment_history_specialist(request, pk):
    eq = get_object_or_404(Equipment, pk=pk)
    repairs = (
        ServiceRequest.objects.filter(equipment=eq)
        .select_related("specialist__user", "repair_report")
        .order_by("-created_at")
    )
    return render(
        request,
        "dispatch/equipment_history.html",
        {"equipment": eq, "repairs": repairs, "readonly": True},
    )


# ——— API (JSON + CSRF для POST) ———


@login_required
@require_POST
def api_change_status(request, pk):
    obj = get_object_or_404(ServiceRequest, pk=pk)
    if request.user.is_specialist_user():
        prof = getattr(request.user, "specialist_profile", None)
        if not prof or obj.specialist_id != prof.id:
            return JsonResponse({"ok": False, "error": "Нет доступа"}, status=403)
        force = False
    elif request.user.is_dispatcher():
        force = True
    else:
        return JsonResponse({"ok": False, "error": "Нет доступа"}, status=403)
    try:
        body = json.loads(request.body.decode() or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "Некорректный JSON"}, status=400)
    new_status = body.get("status")
    if new_status not in dict(RequestStatus.choices):
        return JsonResponse({"ok": False, "error": "Неизвестный статус"}, status=400)
    repair_data = {
        "repair_details": body.get("repair_details"),
        "materials_used": body.get("materials_used"),
        "time_spent_minutes": body.get("time_spent_minutes"),
    }
    ok, msg = set_request_status(
        obj,
        new_status,
        request.user,
        repair_data=repair_data if new_status == RequestStatus.COMPLETED else None,
        force=force,
    )
    if not ok:
        return JsonResponse({"ok": False, "error": msg}, status=400)
    obj.refresh_from_db()
    return JsonResponse(
        {
            "ok": True,
            "status": obj.status,
            "status_display": obj.get_status_display(),
            "updated_at": obj.updated_at.isoformat(),
        }
    )


@login_required
def api_equipment_by_client(request):
    cid = request.GET.get("client_id")
    if not cid:
        return JsonResponse({"equipment": []})
    items = Equipment.objects.filter(client_id=cid).values("id", "name", "serial_number")
    return JsonResponse({"equipment": list(items)})


@dispatcher_required
def api_poll_requests(request):
    """Снимок статусов для автообновления таблицы заявок у диспетчера."""
    qs = ServiceRequest.objects.all().values("id", "status", "updated_at")
    data = [
        {"id": r["id"], "status": r["status"], "updated_at": r["updated_at"].isoformat()} for r in qs
    ]
    return JsonResponse({"requests": data})


@dispatcher_required
def api_request_snapshot(request, pk):
    obj = get_object_or_404(ServiceRequest, pk=pk)
    last_log = obj.status_logs.order_by("-changed_at").first()
    return JsonResponse(
        {
            "id": obj.id,
            "status": obj.status,
            "status_display": obj.get_status_display(),
            "updated_at": obj.updated_at.isoformat(),
            "last_log": (
                {
                    "old": last_log.old_status,
                    "new": last_log.new_status,
                    "at": last_log.changed_at.isoformat(),
                    "by": last_log.changed_by.get_username() if last_log.changed_by else None,
                }
                if last_log
                else None
            ),
        }
    )
