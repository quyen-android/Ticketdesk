import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tickets.models import Attachment, Ticket

from .factories import TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture(autouse=True)
def isolated_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def test_upload_list_and_delete_valid_attachment(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory(created_by=customer)
    api.force_authenticate(customer)

    sample_pdf = SimpleUploadedFile(
        "bao_cao.pdf",
        b"%PDF-1.4 sample content",
        content_type="application/pdf",
    )
    upload_resp = api.post(
        f"/api/v1/tickets/{ticket.pk}/attachments/",
        {"file": sample_pdf},
        format="multipart",
    )
    assert upload_resp.status_code == 201
    assert upload_resp.data["uploaded_by"] == customer.username
    assert upload_resp.data["file_size"] == len(b"%PDF-1.4 sample content")

    list_resp = api.get(f"/api/v1/tickets/{ticket.pk}/attachments/")
    assert list_resp.status_code == 200
    assert list_resp.data["count"] == 1

    attachment_id = upload_resp.data["id"]
    del_resp = api.delete(f"/api/v1/tickets/{ticket.pk}/attachments/{attachment_id}/")
    assert del_resp.status_code == 204
    assert Attachment.objects.filter(pk=attachment_id).count() == 0


def test_reject_invalid_extension_and_oversized_file(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory(created_by=customer)
    api.force_authenticate(customer)

    bad_ext = SimpleUploadedFile("virus.exe", b"MZ...", content_type="application/octet-stream")
    resp_ext = api.post(
        f"/api/v1/tickets/{ticket.pk}/attachments/",
        {"file": bad_ext},
        format="multipart",
    )
    assert resp_ext.status_code == 400

    oversized = SimpleUploadedFile(
        "huge.pdf",
        b"0" * (5 * 1024 * 1024 + 1),
        content_type="application/pdf",
    )
    resp_size = api.post(
        f"/api/v1/tickets/{ticket.pk}/attachments/",
        {"file": oversized},
        format="multipart",
    )
    assert resp_size.status_code == 400


def test_cannot_upload_attachment_on_closed_ticket(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory(created_by=customer, status=Ticket.Status.CLOSED)
    api.force_authenticate(customer)

    sample = SimpleUploadedFile("note.pdf", b"%PDF-1.4", content_type="application/pdf")
    resp = api.post(
        f"/api/v1/tickets/{ticket.pk}/attachments/",
        {"file": sample},
        format="multipart",
    )
    assert resp.status_code == 409
    assert resp.data["code"] == "ticket_closed"


def test_stranger_cannot_access_attachments_idor(api):
    stranger = UserFactory(role=User.Role.CUSTOMER)
    ticket = TicketFactory()
    api.force_authenticate(stranger)

    assert api.get(f"/api/v1/tickets/{ticket.pk}/attachments/").status_code == 404
    sample = SimpleUploadedFile("hack.pdf", b"%PDF-1.4", content_type="application/pdf")
    assert (
        api.post(
            f"/api/v1/tickets/{ticket.pk}/attachments/",
            {"file": sample},
            format="multipart",
        ).status_code
        == 404
    )

