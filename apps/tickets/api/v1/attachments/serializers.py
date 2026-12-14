from django.core.validators import FileExtensionValidator
from rest_framework import serializers

from apps.tickets.models import ALLOWED_ATTACHMENT_EXTENSIONS, Attachment

MAX_ATTACHMENT_SIZE = 5 * 1024 * 1024  # 5 MB


class UploadFileField(serializers.FileField):
    """FileField kiểm tra đuôi file hợp lệ và dung lượng tối đa 5 MB."""

    def __init__(self, **kwargs):
        kwargs.setdefault("validators", [FileExtensionValidator(ALLOWED_ATTACHMENT_EXTENSIONS)])
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        uploaded_file = super().to_internal_value(data)
        if uploaded_file.size > MAX_ATTACHMENT_SIZE:
            raise serializers.ValidationError("File tối đa 5 MB.")
        return uploaded_file


class AttachmentSerializer(serializers.ModelSerializer):
    file = UploadFileField(required=True)
    uploaded_by = serializers.StringRelatedField(read_only=True)
    file_size = serializers.SerializerMethodField()
    comment_id = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = ["id", "file", "file_size", "comment_id", "uploaded_by", "created_at"]
        read_only_fields = ["id", "comment_id", "uploaded_by", "created_at"]

    def get_file_size(self, obj: Attachment) -> int | None:
        if not obj.file:
            return None
        try:
            return obj.file.size
        except OSError:
            return None

    def get_comment_id(self, obj: Attachment) -> str | None:
        link = getattr(obj, "comment_link", None)
        return str(link.comment_id) if link else None
