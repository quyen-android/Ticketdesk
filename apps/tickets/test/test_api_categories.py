import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

from .factories import CategoryFactory, TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


def test_any_authenticated_user_can_list_categories(api):
    CategoryFactory.create_batch(3)
    customer = UserFactory(role=User.Role.CUSTOMER)
    api.force_authenticate(customer)

    resp = api.get("/api/v1/categories/")

    assert resp.status_code == 200
    assert len(resp.data) == 3


def test_customer_cannot_create_category(api):
    customer = UserFactory(role=User.Role.CUSTOMER)
    api.force_authenticate(customer)

    resp = api.post("/api/v1/categories/", {"name": "Mạng nội bộ"})

    assert resp.status_code == 403


def test_manager_can_create_and_prevent_duplicate_category(api):
    manager = UserFactory(role=User.Role.MANAGER)
    api.force_authenticate(manager)

    resp1 = api.post("/api/v1/categories/", {"name": "Phần cứng"})
    resp2 = api.post("/api/v1/categories/", {"name": "  phần cứng  "})

    assert resp1.status_code == 201
    assert resp2.status_code == 400


def test_cannot_delete_category_with_existing_tickets(api):
    manager = UserFactory(role=User.Role.MANAGER)
    category = CategoryFactory(name="Tài khoản")
    TicketFactory(category=category)
    api.force_authenticate(manager)

    resp = api.delete(f"/api/v1/categories/{category.pk}/")

    assert resp.status_code == 409
    assert resp.data["code"] == "category_in_use"
