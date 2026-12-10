from uuid import UUID

from django.db import transaction

from apps.accounts.models import User

from .models import Ticket
from .tasks import notify_status_changed


class TicketStateError(Exception):
    """Ngoại lệ khi thao tác xung đột với trạng thái hiện tại của ticket."""

    pass


def _notify_status_changed_on_commit(ticket_id: UUID) -> None:
    tid = str(ticket_id)
    transaction.on_commit(lambda: notify_status_changed.delay(tid))


@transaction.atomic
def assign_ticket(ticket_id: UUID, agent: User) -> Ticket:
    ticket = Ticket.objects.select_for_update().get(pk=ticket_id)
    if ticket.status == Ticket.Status.CLOSED:
        raise TicketStateError("Không thể gán người xử lý cho ticket đã đóng.")
    ticket.assignee = agent
    ticket.status = Ticket.Status.IN_PROGRESS
    ticket.save(update_fields=["assignee", "status", "updated_at"])
    _notify_status_changed_on_commit(ticket.pk)
    return ticket


@transaction.atomic
def resolve_ticket(ticket_id: UUID) -> Ticket:
    ticket = Ticket.objects.select_for_update().get(pk=ticket_id)
    if ticket.status == Ticket.Status.CLOSED:
        raise TicketStateError("Không thể đánh dấu đã xử lý cho ticket đã đóng.")
    if ticket.status == Ticket.Status.RESOLVED:
        raise TicketStateError("Ticket này đã ở trạng thái đã xử lý.")
    ticket.status = Ticket.Status.RESOLVED
    ticket.save(update_fields=["status", "updated_at"])
    _notify_status_changed_on_commit(ticket.pk)
    return ticket


@transaction.atomic
def close_ticket(ticket_id: UUID) -> Ticket:
    ticket = Ticket.objects.select_for_update().get(pk=ticket_id)
    if ticket.status == Ticket.Status.CLOSED:
        raise TicketStateError("Ticket này đã ở trạng thái đóng.")
    ticket.status = Ticket.Status.CLOSED
    ticket.save(update_fields=["status", "updated_at"])
    _notify_status_changed_on_commit(ticket.pk)
    return ticket
