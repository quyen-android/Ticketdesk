from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import User
from apps.tickets.models import Attachment, Ticket
from apps.tickets.selectors import get_ticket_attachments
from apps.tickets.services import add_ticket_attachment

from .serializers import AttachmentSerializer


class TicketClosedAttachmentConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = {
        "detail": "Ticket đã đóng, không thể thêm hoặc xóa tệp đính kèm.",
        "code": "ticket_closed",
    }
    default_code = "ticket_closed"


class AttachmentViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """API quản lý tệp đính kèm theo ticket (tối đa 5 MB, định dạng an toàn)."""

    serializer_class = AttachmentSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_ticket(self) -> Ticket:
        user = self.request.user
        qs = Ticket.objects.all()

        if user.role == User.Role.CUSTOMER:
            qs = qs.filter(created_by=user)
        elif user.role == User.Role.AGENT:
            qs = qs.filter(assignee=user)

        return get_object_or_404(qs, pk=self.kwargs["ticket_pk"])

    def get_queryset(self):
        ticket = self.get_ticket()
        return get_ticket_attachments(ticket)

    def perform_create(self, serializer):
        ticket = self.get_ticket()
        if ticket.status == Ticket.Status.CLOSED:
            raise TicketClosedAttachmentConflict()
        serializer.instance = add_ticket_attachment(
            ticket, self.request.user, serializer.validated_data["file"]
        )

    def perform_destroy(self, instance: Attachment):
        ticket = self.get_ticket()
        if ticket.status == Ticket.Status.CLOSED:
            raise TicketClosedAttachmentConflict()

        user = self.request.user
        if user.role != User.Role.MANAGER and instance.uploaded_by_id != user.id:
            raise PermissionDenied("Bạn không có quyền xóa tệp đính kèm này.")

        if instance.file:
            instance.file.delete(save=False)
        instance.delete()

