from django.urls import path

from . import views

app_name = "dispatch"

urlpatterns = [
    path("", views.root_redirect, name="root"),
    path("login/dispatcher/", views.login_dispatcher, name="login_dispatcher"),
    path("login/specialist/", views.login_specialist, name="login_specialist"),
    path("logout/", views.logout_view, name="logout"),
    # Диспетчер
    path("dispatcher/", views.dashboard_dispatcher, name="dashboard_dispatcher"),
    path("dispatcher/clients/", views.client_list, name="client_list"),
    path("dispatcher/clients/add/", views.client_edit, name="client_add"),
    path("dispatcher/clients/<int:pk>/edit/", views.client_edit, name="client_edit"),
    path("dispatcher/clients/<int:pk>/delete/", views.client_delete, name="client_delete"),
    path("dispatcher/equipment/", views.equipment_list, name="equipment_list"),
    path("dispatcher/equipment/add/", views.equipment_edit, name="equipment_add"),
    path("dispatcher/equipment/<int:pk>/edit/", views.equipment_edit, name="equipment_edit"),
    path("dispatcher/equipment/<int:pk>/delete/", views.equipment_delete, name="equipment_delete"),
    path("dispatcher/equipment/<int:pk>/history/", views.equipment_history, name="equipment_history"),
    path("dispatcher/specialists/", views.specialist_list, name="specialist_list"),
    path("dispatcher/specialists/add/", views.specialist_add, name="specialist_add"),
    path("dispatcher/requests/", views.request_list_dispatcher, name="request_list_dispatcher"),
    path("dispatcher/requests/add/", views.request_create, name="request_create"),
    path("dispatcher/requests/<int:pk>/", views.request_detail_dispatcher, name="request_detail_dispatcher"),
    path("dispatcher/requests/<int:pk>/edit/", views.request_edit, name="request_edit"),
    path("dispatcher/requests/<int:pk>/delete/", views.request_delete, name="request_delete"),
    path("dispatcher/reports/", views.reports, name="reports"),
    path("dispatcher/reports/export.xlsx", views.reports_export_xlsx, name="reports_export_xlsx"),
    path("dispatcher/reports/export.csv", views.reports_export_csv, name="reports_export_csv"),
    # Специалист
    path("specialist/", views.dashboard_specialist, name="dashboard_specialist"),
    path("specialist/requests/", views.specialist_request_list, name="specialist_request_list"),
    path("specialist/requests/<int:pk>/", views.specialist_request_detail, name="specialist_request_detail"),
    path(
        "specialist/equipment/<int:pk>/history/",
        views.equipment_history_specialist,
        name="equipment_history_specialist",
    ),
    # API
    path("api/change_status/<int:pk>/", views.api_change_status, name="api_change_status"),
    path("api/equipment_by_client/", views.api_equipment_by_client, name="api_equipment_by_client"),
    path("api/poll/requests/", views.api_poll_requests, name="api_poll_requests"),
    path("api/request_snapshot/<int:pk>/", views.api_request_snapshot, name="api_request_snapshot"),
]
