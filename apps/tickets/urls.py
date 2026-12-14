from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "tickets"

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="tickets/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", views.TicketWorkbenchView.as_view(), name="workbench"),
    path("stats/", views.TicketStatsView.as_view(), name="stats"),
    path("tickets/partial/", views.ticket_list_partial, name="ticket_list_partial"),
    path("tickets/create/", views.ticket_create_htmx, name="ticket_create"),
    path("tickets/<uuid:pk>/assign/", views.ticket_assign_htmx, name="ticket_assign"),
    path("tickets/<uuid:pk>/resolve/", views.ticket_resolve_htmx, name="ticket_resolve"),
    path("tickets/<uuid:pk>/close/", views.ticket_close_htmx, name="ticket_close"),
    path(
        "tickets/<uuid:pk>/attachments/",
        views.ticket_attachments_partial,
        name="ticket_attachments",
    ),
    path(
        "tickets/<uuid:pk>/attachments/upload/",
        views.ticket_attachment_upload_htmx,
        name="ticket_attachment_upload",
    ),
    path(
        "tickets/<uuid:ticket_pk>/attachments/<uuid:pk>/delete/",
        views.ticket_attachment_delete_htmx,
        name="ticket_attachment_delete",
    ),
    path("exports/partial/", views.export_list_partial, name="export_list"),
    path("exports/create/", views.export_create_htmx, name="export_create"),
    path("exports/<uuid:pk>/download/", views.export_download_web, name="export_download"),
]
