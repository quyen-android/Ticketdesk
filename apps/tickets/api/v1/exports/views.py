from pathlib import Path

from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User
from apps.tickets.models import TicketExport
from apps.tickets.services import request_tickets_export

from .serializers import TicketExportCreateSerializer, TicketExportSerializer


class TicketExportViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """API xuất báo cáo Excel chạy nền và tải file khi hoàn thành."""

    serializer_class = TicketExportSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = TicketExport.objects.select_related("requested_by").order_by("-created_at")
        if user.role == User.Role.MANAGER:
            return qs
        return qs.filter(requested_by=user)

    @extend_schema(
        request=TicketExportCreateSerializer,
        responses={202: TicketExportSerializer},
    )
    def create(self, request, *args, **kwargs):
        """Khởi tạo tác vụ xuất Excel chạy nền (trả về 202 Accepted)."""
        input_serializer = TicketExportCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        export_job = request_tickets_export(
            user=request.user,
            filters=input_serializer.validated_data,
        )
        export_job.refresh_from_db()
        output = self.get_serializer(export_job).data
        return Response(output, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        """Tải về file Excel khi tác vụ xuất đã hoàn thành."""
        export_job = self.get_object()
        if export_job.status != TicketExport.Status.COMPLETED or not export_job.file:
            return Response(
                {
                    "detail": "File báo cáo chưa sẵn sàng để tải xuống.",
                    "code": "export_not_ready",
                },
                status=status.HTTP_409_CONFLICT,
            )

        filename = Path(export_job.file.name).name
        return FileResponse(
            export_job.file.open("rb"),
            as_attachment=True,
            filename=filename,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

