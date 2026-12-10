from datetime import timedelta
from uuid import uuid4

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tickets.models import Ticket
from apps.tickets.services import TicketStateError, assign_ticket, close_ticket, resolve_ticket
from apps.tickets.tasks import notify_status_changed, remind_overdue_tickets

from .factories import TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


def test_status_change_services_send_email_via_on_commit(django_capture_on_commit_callbacks):
    customer = UserFactory(role=User.Role.CUSTOMER, email="khachhang@ticketdesk.local")
    agent = UserFactory(role=User.Role.AGENT, email="agent@ticketdesk.local")
    ticket = TicketFactory(created_by=customer, status=Ticket.Status.NEW)

    with django_capture_on_commit_callbacks(execute=True):
        assign_ticket(ticket.pk, agent)

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["khachhang@ticketdesk.local"]
    assert "Đang xử lý" in mail.outbox[0].subject
    assert agent.username in mail.outbox[0].body

    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        resolve_ticket(ticket.pk)

    assert len(mail.outbox) == 1
    assert "Đã xử lý" in mail.outbox[0].subject

    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        close_ticket(ticket.pk)

    assert len(mail.outbox) == 1
    assert "Đã đóng" in mail.outbox[0].subject


def test_api_assign_and_close_trigger_email_notification(api, django_capture_on_commit_callbacks):
    customer = UserFactory(role=User.Role.CUSTOMER, email="user_api@ticketdesk.local")
    agent = UserFactory(role=User.Role.AGENT)
    manager = UserFactory(role=User.Role.MANAGER)
    ticket = TicketFactory(created_by=customer, status=Ticket.Status.NEW)

    api.force_authenticate(manager)
    with django_capture_on_commit_callbacks(execute=True):
        assign_resp = api.post(f"/api/v1/tickets/{ticket.pk}/assign/", {"agent_id": str(agent.pk)})
    assert assign_resp.status_code == 200
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["user_api@ticketdesk.local"]

    mail.outbox.clear()
    api.force_authenticate(agent)
    with django_capture_on_commit_callbacks(execute=True):
        close_resp = api.post(f"/api/v1/tickets/{ticket.pk}/close/")
    assert close_resp.status_code == 200
    assert len(mail.outbox) == 1
    assert "Đã đóng" in mail.outbox[0].subject


def test_failed_transition_does_not_send_email(django_capture_on_commit_callbacks):
    ticket = TicketFactory(status=Ticket.Status.CLOSED)
    agent = UserFactory(role=User.Role.AGENT)

    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(TicketStateError):
            assign_ticket(ticket.pk, agent)

    assert len(mail.outbox) == 0


def test_notify_status_changed_skips_missing_ticket_or_empty_email():
    assert notify_status_changed(str(uuid4())) is False

    customer_no_email = UserFactory(role=User.Role.CUSTOMER, email="")
    ticket = TicketFactory(created_by=customer_no_email)
    assert notify_status_changed(str(ticket.pk)) is False
    assert len(mail.outbox) == 0


def test_remind_overdue_tickets_beat_task():
    agent = UserFactory(role=User.Role.AGENT, email="support@ticketdesk.local")
    manager = UserFactory(role=User.Role.MANAGER, email="manager@ticketdesk.local")

    overdue_assigned = TicketFactory(assignee=agent, status=Ticket.Status.IN_PROGRESS)
    overdue_unassigned = TicketFactory(assignee=None, status=Ticket.Status.NEW)
    recent_open = TicketFactory(assignee=agent, status=Ticket.Status.NEW)
    overdue_closed = TicketFactory(assignee=agent, status=Ticket.Status.CLOSED)

    five_days_ago = timezone.now() - timedelta(days=5)
    Ticket.objects.filter(
        pk__in=[overdue_assigned.pk, overdue_unassigned.pk, overdue_closed.pk]
    ).update(created_at=five_days_ago)

    count = remind_overdue_tickets(overdue_days=3)

    assert count == 2
    assert len(mail.outbox) == 2
    recipients = {msg.to[0] for msg in mail.outbox}
    assert recipients == {agent.email, manager.email}
    assert all(recent_open.title not in msg.body for msg in mail.outbox)
