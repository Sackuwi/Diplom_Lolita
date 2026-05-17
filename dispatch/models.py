from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class UserRole(models.TextChoices):
    DISPATCHER = "dispatcher", "Диспетчер"
    SPECIALIST = "specialist", "Специалист"


class User(AbstractUser):
    """Расширенный пользователь: роль диспетчер / выездной специалист."""

    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.DISPATCHER,
        verbose_name="Роль",
    )

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def is_dispatcher(self) -> bool:
        return self.role == UserRole.DISPATCHER

    def is_specialist_user(self) -> bool:
        return self.role == UserRole.SPECIALIST


class Specialist(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="specialist_profile",
        verbose_name="Пользователь",
    )
    specialization = models.CharField(max_length=200, verbose_name="Специализация")
    phone = models.CharField(max_length=32, verbose_name="Телефон")
    is_active = models.BooleanField(default=True, verbose_name="Активен")

    class Meta:
        verbose_name = "Специалист"
        verbose_name_plural = "Специалисты"

    def __str__(self) -> str:
        return self.user.get_full_name() or self.user.username

    def active_requests_count(self) -> int:
        active = RequestStatus.active_statuses()
        return self.service_requests.filter(status__in=active).count()


class Client(models.Model):
    name = models.CharField(max_length=255, verbose_name="ФИО / Название")
    phone = models.CharField(max_length=32, verbose_name="Телефон")
    address = models.CharField(max_length=500, verbose_name="Адрес")
    email = models.EmailField(blank=True, verbose_name="Email")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Клиент"
        verbose_name_plural = "Клиенты"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Equipment(models.Model):
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="equipment_items",
        verbose_name="Клиент",
    )
    name = models.CharField(max_length=255, verbose_name="Название")
    serial_number = models.CharField(max_length=128, verbose_name="Серийный номер")
    type = models.CharField(max_length=128, verbose_name="Тип")
    last_repair_date = models.DateField(null=True, blank=True, verbose_name="Дата последнего ремонта")

    class Meta:
        verbose_name = "Оборудование"
        verbose_name_plural = "Оборудование"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.serial_number})"


class RequestPriority(models.TextChoices):
    LOW = "low", "Низкий"
    MEDIUM = "medium", "Средний"
    HIGH = "high", "Высокий"


class RequestStatus(models.TextChoices):
    NEW = "new", "Новая"
    ASSIGNED = "assigned", "Назначена"
    EN_ROUTE = "en_route", "Выехал"
    ON_SITE = "on_site", "На месте"
    WAITING_PARTS = "waiting_parts", "Ожидание запчастей"
    COMPLETED = "completed", "Выполнена"
    CLOSED = "closed", "Закрыта"

    @classmethod
    def active_statuses(cls):
        """Заявки в работе (для загрузки специалиста)."""
        return [
            cls.ASSIGNED,
            cls.EN_ROUTE,
            cls.ON_SITE,
            cls.WAITING_PARTS,
        ]


class ServiceRequest(models.Model):
    """
    Заявка на выезд / ремонт.
    Класс назван ServiceRequest, чтобы не конфликтовать с django.http.HttpRequest.
    В коде и ТЗ используйте понятие «заявка»; в БД таблица dispatch_servicerequest.
    """

    client = models.ForeignKey(
        Client,
        on_delete=models.PROTECT,
        related_name="service_requests",
        verbose_name="Клиент",
    )
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.PROTECT,
        related_name="service_requests",
        verbose_name="Оборудование",
    )
    specialist = models.ForeignKey(
        Specialist,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_requests",
        verbose_name="Специалист",
    )
    description = models.TextField(verbose_name="Описание проблемы")
    priority = models.CharField(
        max_length=20,
        choices=RequestPriority.choices,
        default=RequestPriority.MEDIUM,
        verbose_name="Приоритет",
    )
    status = models.CharField(
        max_length=32,
        choices=RequestStatus.choices,
        default=RequestStatus.NEW,
        verbose_name="Статус",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Заявка"
        verbose_name_plural = "Заявки"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Заявка #{self.pk} — {self.get_status_display()}"


# Удобный псевдоним для импортов вида from dispatch.models import Request
Request = ServiceRequest


class RepairHistory(models.Model):
    request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="repair_report",
        verbose_name="Заявка",
    )
    repair_details = models.TextField(verbose_name="Проделанная работа")
    materials_used = models.TextField(blank=True, verbose_name="Использованные материалы")
    time_spent_minutes = models.PositiveIntegerField(default=0, verbose_name="Время, мин")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "История ремонта (отчёт)"
        verbose_name_plural = "История ремонтов"


class StatusLog(models.Model):
    request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="status_logs",
        verbose_name="Заявка",
    )
    old_status = models.CharField(max_length=32, blank=True, verbose_name="Было")
    new_status = models.CharField(max_length=32, verbose_name="Стало")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="status_changes",
        verbose_name="Кто изменил",
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Запись смены статуса"
        verbose_name_plural = "История статусов"
        ordering = ["changed_at"]

    def old_status_display(self) -> str:
        if not self.old_status:
            return "—"
        return dict(RequestStatus.choices).get(self.old_status, self.old_status)

    def new_status_display(self) -> str:
        return dict(RequestStatus.choices).get(self.new_status, self.new_status)


class RequestComment(models.Model):
    request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="Заявка",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name="Автор",
    )
    text = models.TextField(verbose_name="Текст")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Комментарий"
        verbose_name_plural = "Комментарии"
        ordering = ["created_at"]
