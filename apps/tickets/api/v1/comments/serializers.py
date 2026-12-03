from rest_framework import serializers

from apps.tickets.models import Comment


class CommentSerializer(serializers.ModelSerializer):
    author = serializers.StringRelatedField(read_only=True)
    author_role = serializers.CharField(source="author.get_role_display", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "author", "author_role", "content", "created_at"]
        read_only_fields = ["created_at"]

    def validate_content(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Nội dung bình luận không được để trống.")
        return value.strip()
