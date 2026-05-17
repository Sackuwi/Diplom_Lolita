from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    Client,
    Equipment,
    RepairHistory,
    RequestComment,
    ServiceRequest,
    Specialist,
    StatusLog,
    User,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role", "is_staff", "is_active")
    list_filter = ("role", "is_staff", "is_active")
    fieldsets = BaseUserAdmin.fieldsets + (("Роль", {"fields": ("role",)}),)
    add_fieldsets = BaseUserAdmin.add_fieldsets + (("Роль", {"fields": ("role",)}),)


@admin.register(Specialist)
class SpecialistAdmin(admin.ModelAdmin):
    list_display = ("__str__", "specialization", "phone", "is_active")
    list_filter = ("is_active",)


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    search_fields = ("name", "phone", "email", "address")


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_filter = ("client",)
    search_fields = ("name", "serial_number", "type")


class StatusLogInline(admin.TabularInline):
    model = StatusLog
    extra = 0
    readonly_fields = ("old_status", "new_status", "changed_by", "changed_at")


class RepairHistoryInline(admin.StackedInline):
    model = RepairHistory
    extra = 0


class RequestCommentInline(admin.TabularInline):
    model = RequestComment
    extra = 0
    readonly_fields = ("author", "created_at")


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "client", "equipment", "status", "priority", "specialist", "created_at")
    list_filter = ("status", "priority", "created_at")
    search_fields = ("description", "client__name")
    inlines = [StatusLogInline, RequestCommentInline, RepairHistoryInline]


@admin.register(StatusLog)
class StatusLogAdmin(admin.ModelAdmin):
    list_display = ("request", "old_status", "new_status", "changed_by", "changed_at")
