from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from apps.accounts import forms as account_forms
from apps.accounts import views as account_views

from . import views

app_name = "tickets"

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="tickets/login.html",
            authentication_form=account_forms.CustomAuthenticationForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", account_views.RegisterView.as_view(), name="register"),
    path("auth/google/", account_views.GoogleLoginView.as_view(), name="google_login"),
    path(
        "auth/google/callback/",
        account_views.GoogleCallbackView.as_view(),
        name="google_callback",
    ),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            form_class=account_forms.CustomPasswordResetForm,
            template_name="tickets/password_reset_form.html",
            email_template_name="tickets/password_reset_email.txt",
            subject_template_name="tickets/password_reset_subject.txt",
            success_url=reverse_lazy("tickets:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="tickets/password_reset_done.html",
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="tickets/password_reset_confirm.html",
            success_url=reverse_lazy("tickets:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="tickets/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),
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
