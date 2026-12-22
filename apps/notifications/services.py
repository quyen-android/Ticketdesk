from apps.accounts.models import User

from .models import Notification


def notify_users(recipients: list[User], title: str, message: str, ticket=None) -> None:
    """Tạo thông báo trong hệ thống cho danh sách người nhận (loại bỏ trùng lặp)."""
    unique_users = {u.pk: u for u in recipients if u is not None}.values()
    items = [
        Notification(recipient=u, ticket=ticket, title=title, message=message)
        for u in unique_users
    ]
    if items:
        Notification.objects.bulk_create(items)


def notify_ticket_created(ticket) -> None:
    """Thông báo cho tất cả Admin (Manager) khi có ticket mới."""
    managers = list(User.objects.filter(role=User.Role.MANAGER, is_active=True))
    short_id = str(ticket.pk)[:8]
    notify_users(
        managers,
        title=f"Ticket mới #{short_id}",
        message=f'{ticket.created_by.username} vừa tạo ticket "{ticket.title}".',
        ticket=ticket,
    )


def notify_ticket_assigned(ticket) -> None:
    """Thông báo cho Nhân viên được gán và Khách hàng tạo ticket."""
    short_id = str(ticket.pk)[:8]
    if ticket.assignee:
        notify_users(
            [ticket.assignee],
            title=f"Được gán ticket #{short_id}",
            message=f'Bạn vừa được gán xử lý ticket "{ticket.title}".',
            ticket=ticket,
        )
    notify_users(
        [ticket.created_by],
        title=f"Ticket #{short_id} đang xử lý",
        message=(
            f'Ticket "{ticket.title}" đã được gán cho '
            f'{ticket.assignee.username if ticket.assignee else "nhân viên"}.'
        ),
        ticket=ticket,
    )


def notify_ticket_status(ticket) -> None:
    """Thông báo cho Khách hàng khi trạng thái ticket thay đổi."""
    short_id = str(ticket.pk)[:8]
    notify_users(
        [ticket.created_by],
        title=f"Ticket #{short_id}: {ticket.get_status_display()}",
        message=(
            f'Ticket "{ticket.title}" đã chuyển sang trạng thái '
            f'"{ticket.get_status_display()}".'
        ),
        ticket=ticket,
    )


def notify_comment_posted(comment, reopened: bool = False) -> None:
    """Thông báo cho các bên liên quan khi có bình luận mới."""
    ticket = comment.ticket
    author = comment.author
    short_id = str(ticket.pk)[:8]

    if author.role == User.Role.CUSTOMER:
        recipients = [ticket.assignee] if ticket.assignee else list(
            User.objects.filter(role=User.Role.MANAGER, is_active=True)
        )
        prefix = "Mở lại & bình luận mới" if reopened else "Bình luận mới"
    else:
        recipients = [ticket.created_by]
        prefix = f"Phản hồi từ {author.username}"

    preview = (comment.content or "Đã gửi tệp đính kèm")[:120]
    notify_users(
        [r for r in recipients if r and r.pk != author.pk],
        title=f"{prefix} #{short_id}",
        message=f'{author.username}: "{preview}"',
        ticket=ticket,
    )
