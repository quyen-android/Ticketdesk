from io import BytesIO

import pytest
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tickets.models import Ticket, TicketExport

from .factories import TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture(autouse=True)
def isolated_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def test_request_and_download_excel_export(api, django_capture_on_commit_callbacks):
    manager = UserFactory(role=User.Role.MANAGER)
    TicketFactory(
        title="Lỗi máy in tầng 2", status=Ticket.Status.NEW, priority=Ticket.Priority.HIGH
    )
    TicketFactory(
        title="Lỗi email công ty", status=Ticket.Status.CLOSED, priority=Ticket.Priority.LOW
    )

    api.force_authenticate(manager)
    with django_capture_on_commit_callbacks(execute=True):
        create_resp = api.post(
            "/api/v1/exports/",
            {"status": Ticket.Status.NEW},
        )

    assert create_resp.status_code == 202
    export_id = create_resp.data["id"]

    detail_resp = api.get(f"/api/v1/exports/{export_id}/")
    assert detail_resp.status_code == 200
    assert detail_resp.data["status"] == TicketExport.Status.COMPLETED
    assert detail_resp.data["row_count"] == 1
    assert detail_resp.data["download_url"] is not None

    dl_resp = api.get(f"/api/v1/exports/{export_id}/download/")
    assert dl_resp.status_code == 200
    assert (
        dl_resp["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    content = b"".join(dl_resp.streaming_content)
    wb = load_workbook(BytesIO(content))
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0][1] == "Tiêu đề"
    assert len(rows) == 2
    assert rows[1][1] == "Lỗi máy in tầng 2"


def test_export_respects_role_scoping_and_idor(api, django_capture_on_commit_callbacks):
    customer_a = UserFactory(role=User.Role.CUSTOMER)
    customer_b = UserFactory(role=User.Role.CUSTOMER)
    TicketFactory(created_by=customer_a, title="Ticket của A")
    TicketFactory(created_by=customer_b, title="Ticket của B")

    api.force_authenticate(customer_a)
    with django_capture_on_commit_callbacks(execute=True):
        resp = api.post("/api/v1/exports/", {})

    assert resp.status_code == 202
    export_id = resp.data["id"]

    detail_a = api.get(f"/api/v1/exports/{export_id}/")
    assert detail_a.data["row_count"] == 1

    api.force_authenticate(customer_b)
    assert api.get(f"/api/v1/exports/{export_id}/").status_code == 404
    assert api.get(f"/api/v1/exports/{export_id}/download/").status_code == 404


def test_download_pending_export_returns_409(api):
    manager = UserFactory(role=User.Role.MANAGER)
    pending_job = TicketExport.objects.create(
        requested_by=manager,
        status=TicketExport.Status.PENDING,
    )
    api.force_authenticate(manager)

    resp = api.get(f"/api/v1/exports/{pending_job.pk}/download/")
    assert resp.status_code == 409
    assert resp.data["code"] == "export_not_ready"
