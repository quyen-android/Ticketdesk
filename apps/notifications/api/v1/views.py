from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.notifications.models import Notification

from .serializers import NotificationSerializer


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """API thông báo cho Admin, Nhân viên và Khách hàng."""

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).order_by("-created_at")[:30]

    def list(self, request, *args, **kwargs):
        items = list(self.get_queryset())
        unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        serializer = self.get_serializer(items, many=True)
        return Response({"unread_count": unread_count, "results": serializer.data})

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        """Đánh dấu 1 thông báo đã đọc."""
        updated = Notification.objects.filter(pk=pk, recipient=request.user).update(is_read=True)
        if not updated:
            return Response(
                {"detail": "Không tìm thấy thông báo."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({"status": "ok"})

    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        """Đánh dấu tất cả thông báo của user hiện tại đã đọc."""
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return Response({"status": "ok"})
