from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User
from apps.notifications.services import notify_ticket_created
from apps.tickets.models import Ticket
from apps.tickets.services import TicketStateError, assign_ticket, close_ticket, resolve_ticket

from .permissions import TicketAccessPermission
from .serializers import AssignTicketSerializer, TicketSerializer


class TicketClosedConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = {
        "detail": "Ticket đã đóng, không thể chỉnh sửa.",
        "code": "ticket_closed",
    }
    default_code = "ticket_closed"


class TicketViewSet(viewsets.ModelViewSet):
    serializer_class = TicketSerializer
    permission_classes = [IsAuthenticated, TicketAccessPermission]
    filterset_fields = ["status", "priority", "category"]
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "priority"]

    def get_queryset(self):
        user = self.request.user
        qs = Ticket.objects.select_related("created_by", "assignee", "category")

        if user.role == User.Role.CUSTOMER:
            return qs.filter(created_by=user)
        if user.role == User.Role.AGENT:
            return qs.filter(assignee=user)
        return qs

    def perform_create(self, serializer):
        ticket = serializer.save(created_by=self.request.user)
        notify_ticket_created(ticket)

    def perform_update(self, serializer):
        if serializer.instance.status == Ticket.Status.CLOSED:
            raise TicketClosedConflict()
        serializer.save()

    @extend_schema(request=AssignTicketSerializer, responses={200: TicketSerializer})
    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """Gán ticket cho một nhân viên hỗ trợ (chỉ Manager)."""
        ticket = self.get_object()
        input_serializer = AssignTicketSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        agent = input_serializer.validated_data["agent_id"]
        try:
            ticket = assign_ticket(ticket.pk, agent)
        except TicketStateError as exc:
            return Response(
                {"detail": str(exc), "code": "ticket_closed"},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(self.get_serializer(ticket).data)

    @extend_schema(request=None, responses={200: TicketSerializer})
    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        """Đánh dấu ticket đã xử lý (Manager hoặc Agent đang phụ trách)."""
        ticket = self.get_object()
        try:
            ticket = resolve_ticket(ticket.pk)
        except TicketStateError as exc:
            return Response(
                {"detail": str(exc), "code": "ticket_state_conflict"},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(self.get_serializer(ticket).data)

    @extend_schema(request=None, responses={200: TicketSerializer})
    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        """Đóng ticket (Manager hoặc Agent đang phụ trách)."""
        ticket = self.get_object()
        try:
            ticket = close_ticket(ticket.pk)
        except TicketStateError as exc:
            return Response(
                {"detail": str(exc), "code": "ticket_closed"},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(self.get_serializer(ticket).data)
