from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import User


class TicketAccessPermission(BasePermission):
    """
    - Manager: toàn quyền.
    - Agent: đọc, cập nhật (PATCH), đánh dấu đã xử lý (resolve), đóng (close)
      ticket được gán cho mình.
    - Customer: tạo ticket (chỉ Customer), đọc, chỉnh sửa (PATCH) ticket của mình.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated or not request.user.is_active:
            return False

        user = request.user
        if view.action == "create" and user.role != User.Role.CUSTOMER:
            return False

        if user.role == User.Role.MANAGER:
            return True

        if view.action in ["assign", "destroy"]:
            return False

        if view.action in ["close", "resolve"] and user.role == User.Role.CUSTOMER:
            return False

        return True

    def has_object_permission(self, request, view, obj):
        user = request.user

        if user.role == User.Role.MANAGER:
            return True

        if user.role == User.Role.AGENT:
            if obj.assignee_id != user.id:
                return False
            return (
                request.method in SAFE_METHODS
                or request.method == "PATCH"
                or view.action in ["close", "resolve"]
            )

        if user.role == User.Role.CUSTOMER:
            if obj.created_by_id != user.id:
                return False
            return request.method in SAFE_METHODS or request.method == "PATCH"

        return False
