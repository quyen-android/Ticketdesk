from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import APIException
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import User
from apps.tickets.models import Comment, Ticket
from apps.tickets.services import post_comment

from .serializers import CommentSerializer


class TicketClosedConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = {
        "detail": "Ticket đã đóng, không thể bình luận thêm.",
        "code": "ticket_closed",
    }
    default_code = "ticket_closed"


class CommentViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """API bình luận theo từng ticket: GET/POST /api/tickets/{ticket_pk}/comments/"""

    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_ticket(self) -> Ticket:
        user = self.request.user
        qs = Ticket.objects.all()

        # Bảo vệ IDOR: chỉ trả về ticket nếu user là Manager, chủ ticket, hoặc Agent được gán
        if user.role == User.Role.CUSTOMER:
            qs = qs.filter(created_by=user)
        elif user.role == User.Role.AGENT:
            qs = qs.filter(assignee=user)

        return get_object_or_404(qs, pk=self.kwargs["ticket_pk"])

    def get_queryset(self):
        ticket = self.get_ticket()
        return (
            Comment.objects.filter(ticket=ticket)
            .select_related("author")
            .prefetch_related("attachment_links__attachment__uploaded_by")
            .order_by("created_at")
        )

    def perform_create(self, serializer):
        ticket = self.get_ticket()
        if ticket.status == Ticket.Status.CLOSED:
            raise TicketClosedConflict()
        serializer.instance = post_comment(
            ticket=ticket,
            author=self.request.user,
            content=serializer.validated_data.get("content", ""),
            files=serializer.validated_data.get("files", []),
        )
