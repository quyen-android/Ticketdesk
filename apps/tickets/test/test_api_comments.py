import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tickets.models import Ticket

from .factories import CommentFactory, TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


def test_owner_and_assigned_agent_can_comment(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    agent = UserFactory(role=User.Role.AGENT)
    ticket = TicketFactory(created_by=customer, assignee=agent)

    api.force_authenticate(customer)
    res1 = api.post(f"/api/v1/tickets/{ticket.pk}/comments/", {"content": "Em cần hỗ trợ gấp"})
    assert res1.status_code == 201

    api.force_authenticate(agent)
    res2 = api.post(f"/api/v1/tickets/{ticket.pk}/comments/", {"content": "Anh đang kiểm tra nhé"})
    assert res2.status_code == 201

    list_res = api.get(f"/api/v1/tickets/{ticket.pk}/comments/")
    assert list_res.status_code == 200
    assert len(list_res.data["results"]) == 2


def test_cannot_comment_on_closed_ticket(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory(created_by=customer, status=Ticket.Status.CLOSED)
    api.force_authenticate(customer)

    resp = api.post(f"/api/v1/tickets/{ticket.pk}/comments/", {"content": "Gửi thêm thông tin"})

    assert resp.status_code == 409
    assert resp.data["code"] == "ticket_closed"


def test_stranger_cannot_read_or_post_comments_idor(api):
    stranger = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory()
    CommentFactory(ticket=ticket)
    api.force_authenticate(stranger)

    assert api.get(f"/api/v1/tickets/{ticket.pk}/comments/").status_code == 404
    assert (
        api.post(f"/api/v1/tickets/{ticket.pk}/comments/", {"content": "Hack"}).status_code == 404
    )


def test_comment_with_attachment_returns_files_under_comment(api, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    customer = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory(created_by=customer)
    api.force_authenticate(customer)

    sample = SimpleUploadedFile("anh_loi.png", b"png-bytes", content_type="image/png")
    post_resp = api.post(
        f"/api/v1/tickets/{ticket.pk}/comments/",
        {"content": "Gửi kèm ảnh lỗi", "files": [sample]},
        format="multipart",
    )
    assert post_resp.status_code == 201
    assert len(post_resp.data["attachments"]) == 1
    assert "anh_loi" in post_resp.data["attachments"][0]["file"]

    list_resp = api.get(f"/api/v1/tickets/{ticket.pk}/comments/")
    assert list_resp.status_code == 200
    assert len(list_resp.data["results"][0]["attachments"]) == 1
