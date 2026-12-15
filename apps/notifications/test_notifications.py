import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.tickets.test.factories import TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


def test_notifications_flow_for_manager_agent_and_customer(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    agent = UserFactory(role=User.Role.AGENT)
    manager = UserFactory(role=User.Role.MANAGER)

    # 1. Khách hàng tạo ticket -> Admin (Manager) nhận thông báo
    api.force_authenticate(customer)
    create_resp = api.post(
        "/api/v1/tickets/",
        {"title": "Lỗi không in được hóa đơn", "description": "Máy in báo kẹt giấy"},
    )
    assert create_resp.status_code == 201
    ticket_id = create_resp.data["id"]

    api.force_authenticate(manager)
    mgr_notifs = api.get("/api/v1/notifications/").data
    assert mgr_notifs["unread_count"] == 1
    assert "Ticket mới" in mgr_notifs["results"][0]["title"]

    # 2. Admin gán ticket cho Nhân viên -> Nhân viên và Khách hàng đều nhận thông báo
    assign_resp = api.post(f"/api/v1/tickets/{ticket_id}/assign/", {"agent_id": str(agent.pk)})
    assert assign_resp.status_code == 200

    api.force_authenticate(agent)
    agent_notifs = api.get("/api/v1/notifications/").data
    assert agent_notifs["unread_count"] == 1
    assert "Được gán ticket" in agent_notifs["results"][0]["title"]

    api.force_authenticate(customer)
    cust_notifs = api.get("/api/v1/notifications/").data
    assert cust_notifs["unread_count"] == 1

    # 3. Nhân viên bình luận -> Khách hàng nhận thêm thông báo
    api.force_authenticate(agent)
    api.post(f"/api/v1/tickets/{ticket_id}/comments/", {"content": "Mình đang kiểm tra"})
    api.force_authenticate(customer)
    cust_notifs_2 = api.get("/api/v1/notifications/").data
    assert cust_notifs_2["unread_count"] == 2

    # 4. Đánh dấu đã đọc 1 thông báo & đọc tất cả
    first_id = cust_notifs_2["results"][0]["id"]
    assert api.post(f"/api/v1/notifications/{first_id}/read/").status_code == 200
    assert api.get("/api/v1/notifications/").data["unread_count"] == 1

    assert api.post("/api/v1/notifications/read-all/").status_code == 200
    assert api.get("/api/v1/notifications/").data["unread_count"] == 0


def test_cannot_mark_other_users_notification_read(api):
    user_a = UserFactory(role=User.Role.CUSTOMER)
    user_b = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory(created_by=user_a)
    notif = Notification.objects.create(
        recipient=user_a, ticket=ticket, title="Test", message="Nội dung"
    )

    api.force_authenticate(user_b)
    assert api.post(f"/api/v1/notifications/{notif.pk}/read/").status_code == 404
