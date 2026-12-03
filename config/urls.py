# config/urls.py
from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter


router = DefaultRouter()
from apps.tickets.api.v1.categories.views import CategoryViewSet

v1_urlpatterns = [
    path("token/", include("apps.accounts.api.v1.token.urls")),
    path("users/", include("apps.accounts.api.v1.users.urls")),
    path("categories/", include("apps.tickets.api.v1.categories.urls")),
    path("tickets/", include("apps.tickets.api.v1.tickets.urls")),
    path("tickets/<uuid:ticket_pk>/comments/", include("apps.tickets.api.v1.comments.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(v1_urlpatterns)),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]

if settings.DEBUG:
    import debug_toolbar

    urlpatterns += [
        path("__debug__/", include(debug_toolbar.urls)),
    ]
    urlpatterns = [path("__debug__/", include(debug_toolbar.urls))] + urlpatterns
    
