import re
from unittest.mock import Mock, patch

import pytest
from django.core import mail

from apps.accounts.models import User
from apps.tickets.test.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_register_creates_customer_and_logs_in(client):
    resp = client.post(
        "/desk/register/",
        {
            "username": "khach_moi_1",
            "email": "khachmoi@ticketdesk.local",
            "first_name": "An",
            "last_name": "Nguyen",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 302
    assert resp["Location"] == "/desk/"

    user = User.objects.get(username="khach_moi_1")
    assert user.role == User.Role.CUSTOMER
    assert user.email == "khachmoi@ticketdesk.local"


def test_password_reset_email_link_opens_new_password_page(client):
    user = UserFactory(
        username="forgot_user",
        email="forgot@ticketdesk.local",
        password="OldPassword123!",
    )

    reset_resp = client.post("/desk/password-reset/", {"email": user.email})
    assert reset_resp.status_code == 302
    assert "/desk/password-reset/done/" in reset_resp["Location"]
    assert len(mail.outbox) == 1

    match = re.search(r"(/desk/reset/[^\s]+)", mail.outbox[0].body)
    assert match is not None
    reset_path = match.group(1)

    confirm_get = client.get(reset_path, follow=True)
    assert confirm_get.status_code == 200
    assert "Đặt mật khẩu mới" in confirm_get.content.decode("utf-8")

    # Django redirect tới /desk/reset/<uidb64>/set-password/ khi xác thực token
    confirm_url = confirm_get.request["PATH_INFO"]
    confirm_post = client.post(
        confirm_url,
        {"new_password1": "BrandNewPass456!", "new_password2": "BrandNewPass456!"},
    )
    assert confirm_post.status_code == 302
    assert "/desk/reset/done/" in confirm_post["Location"]

    user.refresh_from_db()
    assert user.check_password("BrandNewPass456!") is True


def test_google_oauth_callback_creates_and_logs_in_user(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-client-secret")

    session = client.session
    session["google_oauth_state"] = "valid-state"
    session.save()

    token_mock = Mock(ok=True)
    token_mock.json.return_value = {"access_token": "google-token"}
    profile_mock = Mock(ok=True)
    profile_mock.json.return_value = {
        "email": "googleuser@gmail.com",
        "given_name": "Binh",
        "family_name": "Tran",
    }

    with (
        patch("apps.accounts.views.requests.post", return_value=token_mock),
        patch("apps.accounts.views.requests.get", return_value=profile_mock),
    ):
        resp = client.get("/desk/auth/google/callback/?code=abc&state=valid-state")

    assert resp.status_code == 302
    assert resp["Location"] == "/desk/"
    user = User.objects.get(email="googleuser@gmail.com")
    assert user.role == User.Role.CUSTOMER


def test_root_redirects_to_login_when_unauthenticated_and_login_by_email(client):
    root_resp = client.get("/", follow=True)
    assert root_resp.request["PATH_INFO"] == "/desk/login/"

    user = UserFactory(
        username="email_login_user",
        email="loginbyemail@ticketdesk.local",
        password="StrongPassword123!",
    )
    login_resp = client.post(
        "/desk/login/",
        {"username": user.email, "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 302
    assert login_resp["Location"] == "/desk/"
