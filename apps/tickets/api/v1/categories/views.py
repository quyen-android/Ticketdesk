from django.db.models import Count, ProtectedError
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.tickets.models import Category

from .permissions import CategoryAccessPermission
from .serializers import CategorySerializer


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated, CategoryAccessPermission]
    search_fields = ["name"]
    ordering_fields = ["name", "id"]
    pagination_class = None

    def get_queryset(self):
        return Category.objects.annotate(ticket_count=Count("tickets")).order_by("name")

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            self.perform_destroy(instance)
        except ProtectedError:
            return Response(
                {
                    "detail": "Không thể xóa danh mục đang có ticket sử dụng.",
                    "code": "category_in_use",
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
