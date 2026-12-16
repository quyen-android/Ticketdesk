from django.contrib.auth import update_session_auth_hash
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User

from .serializers import ChangePasswordSerializer, UserSerializer


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        # Chỉ Manager mới xem được toàn bộ danh sách user; các vai trò khác chỉ thấy chính mình
        if user.role == User.Role.MANAGER:
            return User.objects.all().order_by("id")
        return User.objects.filter(pk=user.pk).order_by("id")

    @action(detail=False, methods=["get", "patch"], url_path="me")
    def me(self, request):
        """Xem hoặc cập nhật thông tin cá nhân của user đang đăng nhập."""
        if request.method == "GET":
            return Response(self.get_serializer(request.user).data)

        serializer = self.get_serializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @action(detail=False, methods=["post"], url_path="me/change-password")
    def change_password(self, request):
        """Đổi mật khẩu cho user đang đăng nhập."""
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        return Response({"detail": "Đổi mật khẩu thành công."}, status=status.HTTP_200_OK)

    @action(detail=True, methods=["patch"], url_path="set-role")
    def set_role(self, request, pk=None):
        """Phân quyền vai trò và trạng thái hoạt động cho user (chỉ Manager)."""
        if request.user.role != User.Role.MANAGER:
            return Response(
                {"detail": "Chỉ Quản lý mới có quyền phân quyền người dùng."},
                status=status.HTTP_403_FORBIDDEN,
            )
        target_user = self.get_object()
        new_role = request.data.get("role")
        is_active = request.data.get("is_active")

        update_fields = []
        if new_role is not None:
            if new_role not in User.Role.values:
                return Response(
                    {"detail": "Vai trò không hợp lệ."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            target_user.role = new_role
            update_fields.append("role")

        if is_active is not None:
            target_user.is_active = bool(is_active)
            update_fields.append("is_active")

        if update_fields:
            target_user.save(update_fields=update_fields)

        return Response(
            {
                "id": str(target_user.id),
                "username": target_user.username,
                "role": target_user.role,
                "role_display": target_user.get_role_display(),
                "is_active": target_user.is_active,
            }
        )
