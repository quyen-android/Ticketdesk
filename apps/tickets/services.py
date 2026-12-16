from uuid import UUID

from django.db import transaction

from apps.accounts.models import User
from apps.notifications.services import (
    notify_comment_posted,
    notify_ticket_assigned,
    notify_ticket_status,
)

from .models import (
    Attachment,
    Comment,
    CommentAttachment,
    Ticket,
    TicketAttachment,
    TicketExport,
)
from .selectors import invalidate_ticket_statistics
from .tasks import export_tickets_excel, notify_status_changed


class TicketStateError(Exception):
    """Ngoại lệ khi thao tác xung đột với trạng thái hiện tại của ticket."""

    pass


def _notify_status_changed_on_commit(ticket_id: UUID) -> None:
    tid = str(ticket_id)
    transaction.on_commit(invalidate_ticket_statistics)
    transaction.on_commit(lambda: notify_status_changed.delay(tid))


@transaction.atomic
def assign_ticket(ticket_id: UUID, agent: User) -> Ticket:
    ticket = Ticket.objects.select_for_update().get(pk=ticket_id)
    if ticket.status == Ticket.Status.CLOSED:
        raise TicketStateError("Không thể gán người xử lý cho ticket đã đóng.")
    ticket.assignee = agent
    ticket.status = Ticket.Status.IN_PROGRESS
    ticket.save(update_fields=["assignee", "status", "updated_at"])
    notify_ticket_assigned(ticket)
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
    notify_ticket_status(ticket)
    _notify_status_changed_on_commit(ticket.pk)
    return ticket


@transaction.atomic
def close_ticket(ticket_id: UUID) -> Ticket:
    ticket = Ticket.objects.select_for_update().get(pk=ticket_id)
    if ticket.status == Ticket.Status.CLOSED:
        raise TicketStateError("Ticket này đã ở trạng thái đóng.")
    ticket.status = Ticket.Status.CLOSED
    ticket.save(update_fields=["status", "updated_at"])
    notify_ticket_status(ticket)
    _notify_status_changed_on_commit(ticket.pk)
    return ticket


@transaction.atomic
def add_ticket_attachment(ticket: Ticket, user: User, file) -> Attachment:
    """Lưu tệp vào bảng Attachment rồi nối với ticket qua bảng TicketAttachment."""
    attachment = Attachment.objects.create(file=file, uploaded_by=user)
    TicketAttachment.objects.create(ticket=ticket, attachment=attachment)
    return attachment


@transaction.atomic
def post_comment(ticket: Ticket, author: User, content: str, files=None) -> Comment:
    """
    Tạo bình luận (kèm tệp đính kèm nối qua CommentAttachment).

    Vòng lặp trạng thái: khách hàng trả lời khi ticket đang ở 'Đã xử lý'
    thì ticket quay lại 'Đang xử lý' để nhân viên tiếp tục xử lý.
    """
    locked = Ticket.objects.select_for_update().get(pk=ticket.pk)
    if locked.status == Ticket.Status.CLOSED:
        raise TicketStateError("Ticket đã đóng, không thể bình luận thêm.")

    comment = Comment.objects.create(ticket=locked, author=author, content=content)
    for file in files or []:
        attachment = Attachment.objects.create(file=file, uploaded_by=author)
        CommentAttachment.objects.create(comment=comment, attachment=attachment)

    reopened = False
    if locked.status == Ticket.Status.RESOLVED and author.role == User.Role.CUSTOMER:
        locked.status = Ticket.Status.IN_PROGRESS
        locked.save(update_fields=["status", "updated_at"])
        _notify_status_changed_on_commit(locked.pk)
        reopened = True

    notify_comment_posted(comment, reopened=reopened)
    return comment


@transaction.atomic
def request_tickets_export(user: User, filters: dict | None = None) -> TicketExport:
    """Tạo yêu cầu xuất Excel và đẩy task sang Celery sau khi commit DB."""
    export_job = TicketExport.objects.create(
        requested_by=user,
        filters=filters or {},
    )
    export_id = str(export_job.pk)
    transaction.on_commit(lambda: export_tickets_excel.delay(export_id))
    return export_job
