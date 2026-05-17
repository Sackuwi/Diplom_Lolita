from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .models import (
    Client,
    Equipment,
    RepairHistory,
    RequestStatus,
    ServiceRequest,
    Specialist,
    User,
    UserRole,
)


class RoleLoginForm(AuthenticationForm):
    """Стандартная форма входа + проверка роли на уровне view."""

    username = forms.CharField(label="Логин", widget=forms.TextInput(attrs={"class": "form-control"}))
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )


class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ("name", "phone", "address", "email")
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "address": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
        }


class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = ("client", "name", "serial_number", "type", "last_repair_date")
        widgets = {
            "client": forms.Select(attrs={"class": "form-select"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "serial_number": forms.TextInput(attrs={"class": "form-control"}),
            "type": forms.TextInput(attrs={"class": "form-control"}),
            "last_repair_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
        }


class ServiceRequestForm(forms.ModelForm):
    class Meta:
        model = ServiceRequest
        fields = ("client", "equipment", "description", "priority")
        widgets = {
            "client": forms.Select(attrs={"class": "form-select", "id": "id_client"}),
            "equipment": forms.Select(attrs={"class": "form-select", "id": "id_equipment"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "priority": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["equipment"].queryset = Equipment.objects.none()
        if self.data.get("client"):
            try:
                cid = int(self.data.get("client"))
                self.fields["equipment"].queryset = Equipment.objects.filter(client_id=cid)
            except (TypeError, ValueError):
                pass
        elif self.instance.pk and self.instance.client_id:
            self.fields["equipment"].queryset = Equipment.objects.filter(client=self.instance.client)

    def clean(self):
        cleaned = super().clean()
        client = cleaned.get("client")
        equipment = cleaned.get("equipment")
        if client and equipment and equipment.client_id != client.id:
            raise ValidationError("Оборудование должно принадлежать выбранному клиенту.")
        return cleaned


class AssignSpecialistForm(forms.Form):
    specialist = forms.ModelChoiceField(
        queryset=Specialist.objects.filter(is_active=True),
        label="Специалист",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, request_obj=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request_obj = request_obj
        if request_obj and request_obj.equipment:
            eq_type = (request_obj.equipment.type or "").lower()
            qs = Specialist.objects.filter(is_active=True)
            qs = qs.filter(specialization__icontains=eq_type) if eq_type else qs
            if not qs.exists():
                qs = Specialist.objects.filter(is_active=True)
            self.fields["specialist"].queryset = qs


class DispatcherStatusForm(forms.Form):
    status = forms.ChoiceField(
        choices=RequestStatus.choices,
        label="Статус",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class RepairCompleteForm(forms.ModelForm):
    class Meta:
        model = RepairHistory
        fields = ("repair_details", "materials_used", "time_spent_minutes")
        widgets = {
            "repair_details": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "materials_used": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "time_spent_minutes": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
        }


class RequestCommentForm(forms.Form):
    text = forms.CharField(
        label="Комментарий",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )


class ReportFilterForm(forms.Form):
    REPORT_COUNTS = "counts"
    REPORT_LABOR = "labor"
    REPORT_ISSUES = "issues"

    date_from = forms.DateField(
        label="С даты",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    date_to = forms.DateField(
        label="По дату",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    report_type = forms.ChoiceField(
        label="Тип отчёта",
        choices=[
            (REPORT_COUNTS, "Количество заявок за период"),
            (REPORT_LABOR, "Трудозатраты специалистов"),
            (REPORT_ISSUES, "Частые неисправности (по описанию)"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class SpecialistCreateForm(forms.ModelForm):
    """Создание учётной записи специалиста + профиля (диспетчер)."""

    username = forms.CharField(widget=forms.TextInput(attrs={"class": "form-control"}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control"}))
    first_name = forms.CharField(required=True, label="Имя", widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(
        required=True, label="Фамилия", widget=forms.TextInput(attrs={"class": "form-control"})
    )

    class Meta:
        model = Specialist
        fields = ("specialization", "phone", "is_active")
        widgets = {
            "specialization": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_username(self):
        u = self.cleaned_data["username"].strip()
        from django.contrib.auth import get_user_model

        if get_user_model().objects.filter(username=u).exists():
            raise ValidationError("Такой логин уже занят.")
        return u

    def save(self, commit=True):
        specialist = super().save(commit=False)
        user = User.objects.create_user(
            username=self.cleaned_data["username"],
            password=self.cleaned_data["password"],
            first_name=self.cleaned_data["first_name"],
            last_name=self.cleaned_data["last_name"],
            role=UserRole.SPECIALIST,
        )
        specialist.user = user
        if commit:
            specialist.save()
        return specialist
