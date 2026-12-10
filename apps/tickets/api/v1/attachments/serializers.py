from django.core.validators import FileExtensionValidator
from rest_framework import serializers

from apps.tickets.models import ALLOWED_ATTACHMENT_EXTENSIONS, Attachment

MAX_ATTACHMENT_SIZE = 5 * 1024 * 1024  # 5 MB


class AttachmentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(
        required=True,
        validators=[FileExtensionValidator(ALLOWED_ATTACHMENT_EXTENSIONS)],
    )
    uploaded_by = serializers.StringRelatedField(read_only=True)
    file_size = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = ["id", "file", "file_size", "uploaded_by", "created_at"]
        read_only_fields = ["id", "uploaded_by", "created_at"]

    def get_file_size(self, obj: Attachment) -> int | None:
        if not obj.file:
            return None
        try:
            return obj.file.size
        except OSError:
            return None

    def validate_file(self, uploaded_file):
        if uploaded_file.size > MAX_ATTACHMENT_SIZE:
            raise serializers.ValidationError("File tối đa 5 MB.")
        return uploaded_file
