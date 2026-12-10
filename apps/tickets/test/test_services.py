import pytest

from apps.accounts.models import User
from apps.tickets.models import Ticket
from apps.tickets.services import TicketStateError, assign_ticket, close_ticket, resolve_ticket

from .factories import TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_assign_ticket_updates_assignee_and_status():
    # Arrange
    ticket = TicketFactory(status=Ticket.Status.NEW)
    agent = UserFactory(role=User.Role.AGENT)

    # Act
    updated = assign_ticket(ticket.pk, agent)

    # Assert
    assert updated.assignee == agent
    assert updated.status == Ticket.Status.IN_PROGRESS


def test_assign_closed_ticket_raises_error():
    # Arrange
    ticket = TicketFactory(status=Ticket.Status.CLOSED)
    agent = UserFactory(role=User.Role.AGENT)

    # Act & Assert
    with pytest.raises(TicketStateError):
        assign_ticket(ticket.pk, agent)


def test_close_ticket_sets_status_closed():
    # Arrange
    ticket = TicketFactory(status=Ticket.Status.IN_PROGRESS)

    # Act
    closed = close_ticket(ticket.pk)

    # Assert
    assert closed.status == Ticket.Status.CLOSED


def test_close_already_closed_ticket_raises_error():
    # Arrange
    ticket = TicketFactory(status=Ticket.Status.CLOSED)

    # Act & Assert
    with pytest.raises(TicketStateError):
        close_ticket(ticket.pk)


def test_resolve_ticket_sets_status_resolved():
    ticket = TicketFactory(status=Ticket.Status.IN_PROGRESS)

    resolved = resolve_ticket(ticket.pk)

    assert resolved.status == Ticket.Status.RESOLVED


def test_resolve_closed_or_resolved_ticket_raises_error():
    closed_ticket = TicketFactory(status=Ticket.Status.CLOSED)
    resolved_ticket = TicketFactory(status=Ticket.Status.RESOLVED)

    with pytest.raises(TicketStateError):
        resolve_ticket(closed_ticket.pk)

    with pytest.raises(TicketStateError):
        resolve_ticket(resolved_ticket.pk)
