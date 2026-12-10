from django.urls import path

from .views import AttachmentViewSet

attachment_list = AttachmentViewSet.as_view(
    {
        "get": "list",
        "post": "create",
    }
)
attachment_detail = AttachmentViewSet.as_view(
    {
        "delete": "destroy",
    }
)

urlpatterns = [
    path("", attachment_list, name="ticket-attachments"),
    path("<uuid:pk>/", attachment_detail, name="ticket-attachment-detail"),
]

