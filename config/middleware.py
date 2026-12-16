from django.contrib.auth import logout
from django.http import JsonResponse
from django.shortcuts import redirect
from rest_framework.permissions import BasePermission


class IsActiveUser(BasePermission):
    """Chặn tài khoản đã bị tắt trạng thái hoạt động trên toàn bộ API DRF."""

    message = "Tài khoản của bạn đã bị vô hiệu hóa."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active)


class ActiveUserRequiredMiddleware:
    """Chặn ngay mọi request (Web & API) nếu tài khoản đã bị tắt trạng thái hoạt động."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and not user.is_active:
            if request.path.startswith("/api/"):
                return JsonResponse(
                    {
                        "detail": "Tài khoản của bạn đã bị vô hiệu hóa.",
                        "code": "user_inactive",
                    },
                    status=403,
                )
            logout(request)
            return redirect("tickets:login")

        return self.get_response(request)
