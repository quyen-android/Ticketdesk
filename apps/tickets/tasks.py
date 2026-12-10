import logging
from collections import defaultdict
from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from apps.accounts.models import User

from .models import Ticket

logger = logging.getLogger(__name__)


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=5)
def notify_status_changed(ticket_id: str) -> bool:
    """Gửi email thông báo cho người tạo khi trạng thái ticket thay đổi."""
    ticket = Ticket.objects.select_related("created_by", "assignee").filter(pk=ticket_id).first()
    if ticket is None:
        logger.warning("notify_status_changed skipped | ticket_id=%s reason=not_found", ticket_id)
        return False

    recipient = ticket.created_by.email
    if not recipient:
        logger.warning("notify_status_changed skipped | ticket_id=%s reason=no_email", ticket_id)
        return False

    short_id = str(ticket.pk)[:8]
    status_display = ticket.get_status_display()
    assignee_info = f" (Phụ trách: {ticket.assignee.username})" if ticket.assignee else ""

    send_mail(
        subject=f"[TicketDesk] #{short_id} chuyển sang {status_display}",
        message=(
            f'Ticket "{ticket.title}" vừa được cập nhật sang trạng thái "{status_display}"'
            f"{assignee_info}."
        ),
        from_email=None,
        recipient_list=[recipient],
    )
    logger.info(
        "notify_status_changed sent | ticket_id=%s status=%s recipient=%s",
        ticket.pk,
        ticket.status,
        recipient,
    )
    return True


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=3)
def remind_overdue_tickets(overdue_days: int = 3) -> int:
    """Task định kỳ (Celery Beat) nhắc các ticket mở quá hạn chưa xử lý xong."""
    cutoff = timezone.now() - timedelta(days=overdue_days)
    overdue_tickets = list(
        Ticket.objects.select_related("assignee", "created_by")
        .exclude(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED])
        .filter(created_at__lte=cutoff)
        .order_by("created_at")
    )

    if not overdue_tickets:
        logger.info("remind_overdue_tickets | count=0")
        return 0

    manager_emails = list(
        User.objects.filter(role=User.Role.MANAGER)
        .exclude(email="")
        .values_list("email", flat=True)
    )

    grouped: dict[str, list[Ticket]] = defaultdict(list)
    for ticket in overdue_tickets:
        if ticket.assignee and ticket.assignee.email:
            grouped[ticket.assignee.email].append(ticket)
        else:
            for email in manager_emails:
                grouped[email].append(ticket)

    for recipient, tickets in grouped.items():
        lines = [
            f"- #{str(t.pk)[:8]} | {t.title} ({t.get_status_display()})"
            for t in tickets
        ]
        send_mail(
            subject=f"[TicketDesk] Nhắc nhở {len(tickets)} ticket quá hạn (> {overdue_days} ngày)",
            message="Các ticket sau đang mở quá thời hạn xử lý:\n\n" + "\n".join(lines),
            from_email=None,
            recipient_list=[recipient],
        )

    logger.info(
        "remind_overdue_tickets sent | overdue_count=%s recipients=%s",
        len(overdue_tickets),
        len(grouped),
    )
    return len(overdue_tickets)
