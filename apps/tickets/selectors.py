import logging

from django.core.cache import cache
from django.db.models import Count, Q

from apps.accounts.models import User
from apps.tickets.models import Attachment, Ticket

logger = logging.getLogger(__name__)

STATS_CACHE_KEY = "dashboard:stats"
STATS_CACHE_TIMEOUT = 300


def get_ticket_attachments(ticket: Ticket):
    """Tất cả tệp của ticket: tệp gắn lúc tạo + tệp gắn trong các bình luận."""
    return (
        Attachment.objects.filter(
            Q(ticket_link__ticket=ticket) | Q(comment_link__comment__ticket=ticket)
        )
        .select_related("uploaded_by", "ticket_link", "comment_link")
        .order_by("-created_at")
    )


def get_ticket_statistics() -> dict:
    summary = Ticket.objects.aggregate(
        total=Count("id"),
        unassigned=Count("id", filter=Q(assignee__isnull=True)),
        high_priority=Count("id", filter=Q(priority=Ticket.Priority.HIGH)),
        resolved_or_closed=Count(
            "id",
            filter=Q(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED]),
        ),
    )

    raw_by_status = (
        Ticket.objects.values("status")
        .annotate(total=Count("id"))
        .order_by("status")
    )
    status_labels = dict(Ticket.Status.choices)
    by_status = [
        {
            "status": row["status"],
            "label": status_labels.get(row["status"], row["status"]),
            "total": row["total"],
        }
        for row in raw_by_status
    ]

    by_assignee_qs = (
        User.objects.filter(role__in=[User.Role.AGENT, User.Role.MANAGER])
        .annotate(
            total_assigned=Count("assigned_tickets"),
            open_count=Count(
                "assigned_tickets",
                filter=~Q(assigned_tickets__status=Ticket.Status.CLOSED),
            ),
            closed_count=Count(
                "assigned_tickets",
                filter=Q(assigned_tickets__status=Ticket.Status.CLOSED),
            ),
        )
        .order_by("-open_count", "username")
    )

    # Chart
    status_chart_data = {
        "labels": [item["label"] for item in by_status],
        "data": [item["total"] for item in by_status],
    }

    assignee_chart_data = {
        "labels": [u.username for u in by_assignee_qs],
        "open_data": [u.open_count for u in by_assignee_qs],
        "closed_data": [u.closed_count for u in by_assignee_qs],
    }

    urgent_tickets = (
        Ticket.objects.select_related("category", "created_by", "assignee")
        .filter(priority=Ticket.Priority.HIGH)
        .exclude(status=Ticket.Status.CLOSED)
        .order_by("-created_at")[:8]
    )

    return {
        "summary": summary,
        "by_status": by_status,
        "by_assignee": by_assignee_qs,
        "status_chart_data": status_chart_data,
        "assignee_chart_data": assignee_chart_data,
        "urgent_tickets": urgent_tickets,
    }


def get_ticket_statistics_with_meta(*, use_cache: bool = True) -> tuple[dict, bool]:
    """Trả về (dữ liệu thống kê, is_cache_hit)."""
    if use_cache:
        cached = cache.get(STATS_CACHE_KEY)
        if cached is not None:
            return cached, True

    data = get_ticket_statistics()
    if use_cache:
        cache.set(STATS_CACHE_KEY, data, timeout=STATS_CACHE_TIMEOUT)
    return data, False


def invalidate_ticket_statistics() -> None:
    cache.delete(STATS_CACHE_KEY)
    logger.debug("Invalidated cache key=%s", STATS_CACHE_KEY)


def get_personal_ticket_statistics(user: User) -> dict:
    """Thống kê chi tiết theo phạm vi ticket của Nhân viên hoặc Khách hàng."""
    qs = (
        Ticket.objects.filter(assignee=user)
        if user.role == User.Role.AGENT
        else Ticket.objects.filter(created_by=user)
    )
    summary = qs.aggregate(
        total=Count("id"),
        unassigned=Count("id", filter=Q(status=Ticket.Status.NEW)),
        high_priority=Count("id", filter=Q(priority=Ticket.Priority.HIGH)),
        resolved_or_closed=Count(
            "id",
            filter=Q(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED]),
        ),
    )

    status_labels = dict(Ticket.Status.choices)
    raw_by_status = qs.values("status").annotate(total=Count("id")).order_by("status")
    by_status = [
        {
            "status": r["status"],
            "label": status_labels.get(r["status"], r["status"]),
            "total": r["total"],
        }
        for r in raw_by_status
    ]

    priority_labels = dict(Ticket.Priority.choices)
    raw_by_priority = qs.values("priority").annotate(total=Count("id")).order_by("priority")
    by_priority = [
        {"label": priority_labels.get(r["priority"], str(r["priority"])), "total": r["total"]}
        for r in raw_by_priority
    ]

    urgent_tickets = (
        qs.select_related("category", "created_by", "assignee")
        .exclude(status=Ticket.Status.CLOSED)
        .order_by("-priority", "-created_at")[:8]
    )

    return {
        "summary": summary,
        "by_status": by_status,
        "by_assignee": [],
        "status_chart_data": {
            "labels": [item["label"] for item in by_status],
            "data": [item["total"] for item in by_status],
        },
        "priority_chart_data": {
            "labels": [item["label"] for item in by_priority],
            "data": [item["total"] for item in by_priority],
        },
        "urgent_tickets": urgent_tickets,
    }
