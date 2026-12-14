from rest_framework import serializers

from apps.tickets.api.v1.attachments.serializers import AttachmentSerializer, UploadFileField
from apps.tickets.models import Comment


class CommentSerializer(serializers.ModelSerializer):
    author = serializers.StringRelatedField(read_only=True)
    author_role = serializers.CharField(source="author.get_role_display", read_only=True)
    content = serializers.CharField(required=False, allow_blank=True)
    files = serializers.ListField(
        child=UploadFileField(), write_only=True, required=False, allow_empty=True
    )
    attachments = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = ["id", "author", "author_role", "content", "files", "attachments", "created_at"]
        read_only_fields = ["created_at"]

    def get_attachments(self, obj: Comment) -> list[dict]:
        items = [link.attachment for link in obj.attachment_links.all()]
        return AttachmentSerializer(items, many=True, context=self.context).data

    def validate_content(self, value: str) -> str:
        return value.strip()

    def validate(self, attrs):
        if not attrs.get("content") and not attrs.get("files"):
            raise serializers.ValidationError(
                {"content": "Nội dung bình luận không được để trống."}
            )
        return attrs
