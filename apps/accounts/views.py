import os
import secrets
from urllib.parse import urlencode

import requests
from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views import View

from apps.accounts.forms import RegisterForm
from apps.accounts.models import User


class RegisterView(View):
    """Đăng ký tài khoản Khách hàng mới và tự động đăng nhập."""

    template_name = "tickets/register.html"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("tickets:workbench")
        return render(request, self.template_name, {"form": RegisterForm()})

    def post(self, request):
        form = RegisterForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})

        user = User.objects.create_user(
            username=form.cleaned_data["username"],
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
            first_name=form.cleaned_data.get("first_name", ""),
            last_name=form.cleaned_data.get("last_name", ""),
            role=User.Role.CUSTOMER,
        )
        login(request, user)
        return redirect("tickets:workbench")


class GoogleLoginView(View):
    """Chuyển hướng người dùng sang trang xác thực OAuth2 của Google."""

    def get(self, request):
        client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        if not client_id:
            messages.error(
                request,
                "Chưa cấu hình GOOGLE_CLIENT_ID và GOOGLE_CLIENT_SECRET trong file .env.",
            )
            return redirect("tickets:login")

        state = secrets.token_urlsafe(24)
        request.session["google_oauth_state"] = state
        redirect_uri = request.build_absolute_uri(reverse("tickets:google_callback"))

        params = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "access_type": "online",
                "prompt": "select_account",
            }
        )
        return redirect(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")


class GoogleCallbackView(View):
    """Nhận callback từ Google, lấy email/profile và đăng nhập vào hệ thống."""

    def get(self, request):
        client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
        code = request.GET.get("code")
        state = request.GET.get("state")
        expected_state = request.session.pop("google_oauth_state", None)

        if not code or not state or state != expected_state:
            messages.error(request, "Xác thực Google không hợp lệ hoặc đã hết hạn.")
            return redirect("tickets:login")

        redirect_uri = request.build_absolute_uri(reverse("tickets:google_callback"))
        try:
            token_resp = requests.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
                timeout=10,
            )
            token_data = token_resp.json()
            access_token = token_data.get("access_token")
            if not token_resp.ok or not access_token:
                messages.error(request, "Không thể lấy token từ Google.")
                return redirect("tickets:login")

            profile_resp = requests.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10,
            )
            profile = profile_resp.json()
            email = (profile.get("email") or "").strip().lower()
            if not email:
                messages.error(request, "Tài khoản Google không cung cấp email.")
                return redirect("tickets:login")
        except requests.RequestException:
            messages.error(request, "Không thể kết nối tới Google. Vui lòng thử lại.")
            return redirect("tickets:login")

        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            base_username = email.split("@")[0][:120] or "google_user"
            username = base_username
            idx = 1
            while User.objects.filter(username=username).exists():
                username = f"{base_username}_{idx}"
                idx += 1

            user = User.objects.create_user(
                username=username,
                email=email,
                first_name=profile.get("given_name", ""),
                last_name=profile.get("family_name", ""),
                role=User.Role.CUSTOMER,
            )
            user.set_unusable_password()
            user.save(update_fields=["password"])
        elif not user.is_active:
            messages.error(request, "Tài khoản của bạn đã bị khóa. Vui lòng liên hệ Quản trị viên.")
            return redirect("tickets:login")

        login(request, user)
        return redirect("tickets:workbench")
