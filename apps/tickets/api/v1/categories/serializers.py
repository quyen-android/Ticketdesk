from rest_framework import serializers

from apps.tickets.models import Category


class CategorySerializer(serializers.ModelSerializer):
    ticket_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ["id", "name", "ticket_count"]

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError("Tên danh mục tối thiểu 2 ký tự.")

        # Kiểm tra trùng tên (không phân biệt chữ hoa/thường), bỏ qua bản thân khi cập nhật
        qs = Category.objects.filter(name__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Tên danh mục này đã tồn tại.")

        return cleaned
