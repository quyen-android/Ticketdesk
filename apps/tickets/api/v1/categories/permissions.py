from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import User


class CategoryAccessPermission(BasePermission):
    """
    - Tất cả người dùng đã đăng nhập: được xem danh sách và chi tiết (GET, HEAD, OPTIONS).
    - Chỉ Manager: được tạo (POST), cập nhật (PUT/PATCH), xóa (DELETE).
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.method in SAFE_METHODS:
            return True

        return request.user.role == User.Role.MANAGER
