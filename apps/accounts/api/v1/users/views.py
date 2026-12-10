from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User

from .serializers import UserSerializer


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
