from rest_framework.routers import DefaultRouter

from .views import TicketExportViewSet

router = DefaultRouter()
router.register("", TicketExportViewSet, basename="ticket-export")

urlpatterns = router.urls

