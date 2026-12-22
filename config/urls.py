from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from config.views import healthz

v1_urlpatterns = [
    path("token/", include("apps.accounts.api.v1.token.urls")),
    path("users/", include("apps.accounts.api.v1.users.urls")),
    path("categories/", include("apps.tickets.api.v1.categories.urls")),
    path("tickets/", include("apps.tickets.api.v1.tickets.urls")),
    path("tickets/<uuid:ticket_pk>/comments/", include("apps.tickets.api.v1.comments.urls")),
    path("tickets/<uuid:ticket_pk>/attachments/", include("apps.tickets.api.v1.attachments.urls")),
    path("exports/", include("apps.tickets.api.v1.exports.urls")),
    path("notifications/", include("apps.notifications.api.v1.urls")),
]

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="tickets:workbench", permanent=False)),
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path("api/v1/", include(v1_urlpatterns)),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("desk/", include("apps.tickets.urls")),
]

if settings.DEBUG:
    if "debug_toolbar" in settings.INSTALLED_APPS:
        import debug_toolbar

        urlpatterns = [path("__debug__/", include(debug_toolbar.urls))] + urlpatterns

    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
