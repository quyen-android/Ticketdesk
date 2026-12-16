import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tickets.test.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


def test_token_obtain_and_refresh(api):
    user = UserFactory(username="tester_jwt", password="secretpassword123")

    token_resp = api.post(
        "/api/v1/token/",
        {"username": user.username, "password": "secretpassword123"},
    )
    assert token_resp.status_code == 200
    assert "access" in token_resp.data
    assert "refresh" in token_resp.data

    refresh_resp = api.post(
        "/api/v1/token/refresh/",
        {"refresh": token_resp.data["refresh"]},
    )
    assert refresh_resp.status_code == 200
    assert "access" in refresh_resp.data


def test_users_list_role_scoping(api):
    manager = UserFactory(role=User.Role.MANAGER)
    customer = UserFactory(role=User.Role.CUSTOMER)
    UserFactory(role=User.Role.AGENT)

    api.force_authenticate(customer)
    cust_resp = api.get("/api/v1/users/")
    assert cust_resp.status_code == 200
    assert cust_resp.data["count"] == 1

    api.force_authenticate(manager)
    mgr_resp = api.get("/api/v1/users/")
    assert mgr_resp.status_code == 200
    assert mgr_resp.data["count"] == 3


def test_users_me_get_and_patch_ignores_readonly_role(api):
    customer = UserFactory(role=User.Role.CUSTOMER, first_name="Cu")
    api.force_authenticate(customer)

    get_resp = api.get("/api/v1/users/me/")
    assert get_resp.status_code == 200
    assert get_resp.data["username"] == customer.username

    patch_resp = api.patch(
        "/api/v1/users/me/",
        {"first_name": "Moi", "role": User.Role.MANAGER},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.data["first_name"] == "Moi"
    assert patch_resp.data["role"] == User.Role.CUSTOMER


def test_inactive_user_cannot_access_api_or_web(api, client):
    user = UserFactory(role=User.Role.CUSTOMER, is_active=False)

    api.force_authenticate(user)
    api_resp = api.get("/api/v1/tickets/")
    assert api_resp.status_code == 403

    client.force_login(user)
    web_resp = client.get("/desk/")
    assert web_resp.status_code == 302
    assert "/desk/login/" in web_resp["Location"]
