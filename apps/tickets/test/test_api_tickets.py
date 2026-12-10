import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tickets.models import Ticket

from .factories import CategoryFactory, TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


def test_unauthenticated_request_returns_401(api):
    resp = api.get("/api/v1/tickets/")
    assert resp.status_code == 401


def test_customer_only_sees_own_tickets_and_gets_404_on_idor(api):
    customer_a = UserFactory(role=User.Role.CUSTOMER)
    customer_b = UserFactory(role=User.Role.CUSTOMER)
    TicketFactory.create_batch(2, created_by=customer_a)
    ticket_b = TicketFactory(created_by=customer_b)

    api.force_authenticate(customer_a)

    list_resp = api.get("/api/v1/tickets/")
    detail_resp = api.get(f"/api/v1/tickets/{ticket_b.pk}/")

    assert list_resp.status_code == 200
    assert list_resp.data["count"] == 2
    assert detail_resp.status_code == 404  # Chặn IDOR trả về 404


def test_create_ticket_ignores_readonly_fields(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    agent = UserFactory(role=User.Role.AGENT)
    category = CategoryFactory()
    api.force_authenticate(customer)

    resp = api.post(
        "/api/v1/tickets/",
        {
            "title": "Lỗi không đăng nhập được ERP",
            "description": "Báo sai mật khẩu dù vừa đổi",
            "category": str(category.pk),
            "status": Ticket.Status.CLOSED,  # Cố tình gửi trường read-only
            "assignee": str(agent.pk),
        },
    )

    assert resp.status_code == 201
    assert resp.data["status"] == Ticket.Status.NEW
    assert resp.data["assignee"] is None


def test_only_manager_can_assign_ticket(api):
    ticket = TicketFactory()
    agent = UserFactory(role=User.Role.AGENT)
    manager = UserFactory(role=User.Role.MANAGER)

    # Agent không được tự gán
    api.force_authenticate(agent)
    forbidden_resp = api.post(f"/api/v1/tickets/{ticket.pk}/assign/", {"agent_id": str(agent.pk)})
    assert forbidden_resp.status_code == 403

    # Manager gán thành công
    api.force_authenticate(manager)
    ok_resp = api.post(f"/api/v1/tickets/{ticket.pk}/assign/", {"agent_id": str(agent.pk)})
    assert ok_resp.status_code == 200
    assert ok_resp.data["assignee"] == agent.pk
    assert ok_resp.data["status"] == Ticket.Status.IN_PROGRESS


def test_assigned_agent_can_close_ticket(api):
    agent = UserFactory(role=User.Role.AGENT)
    other_agent = UserFactory(role=User.Role.AGENT)
    ticket = TicketFactory(assignee=agent, status=Ticket.Status.IN_PROGRESS)

    # Agent khác không thấy ticket -> 404
    api.force_authenticate(other_agent)
    assert api.post(f"/api/v1/tickets/{ticket.pk}/close/").status_code == 404

    # Agent được gán đóng thành công -> 200
    api.force_authenticate(agent)
    resp = api.post(f"/api/v1/tickets/{ticket.pk}/close/")
    assert resp.status_code == 200
    assert resp.data["status"] == Ticket.Status.CLOSED


def test_assigned_agent_can_resolve_ticket_and_customer_cannot(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    agent = UserFactory(role=User.Role.AGENT)
    ticket = TicketFactory(created_by=customer, assignee=agent, status=Ticket.Status.IN_PROGRESS)

    api.force_authenticate(customer)
    assert api.post(f"/api/v1/tickets/{ticket.pk}/resolve/").status_code == 403

    api.force_authenticate(agent)
    resp = api.post(f"/api/v1/tickets/{ticket.pk}/resolve/")
    assert resp.status_code == 200
    assert resp.data["status"] == Ticket.Status.RESOLVED

    # Gọi resolve lần nữa trả về 409
    dup_resp = api.post(f"/api/v1/tickets/{ticket.pk}/resolve/")
    assert dup_resp.status_code == 409
    assert dup_resp.data["code"] == "ticket_state_conflict"


def test_cannot_patch_closed_ticket(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory(created_by=customer, status=Ticket.Status.CLOSED)
    api.force_authenticate(customer)

    resp = api.patch(f"/api/v1/tickets/{ticket.pk}/", {"title": "Tiêu đề mới sau khi đóng"})

    assert resp.status_code == 409
    assert resp.data["code"] == "ticket_closed"


def test_ticket_stats_dashboard_view(client):
    customer = UserFactory(role=User.Role.CUSTOMER)
    agent = UserFactory(role=User.Role.AGENT)
    TicketFactory(
        created_by=customer,
        assignee=agent,
        priority=Ticket.Priority.HIGH,
        category=None,
    )

    client.force_login(customer)
    assert client.get("/desk/stats/").status_code == 403

    client.force_login(agent)
    resp = client.get("/desk/stats/")
    assert resp.status_code == 200
    assert "Chưa phân loại" in resp.content.decode("utf-8")
