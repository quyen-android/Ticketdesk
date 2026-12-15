from rest_framework import serializers

from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    ticket_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "ticket_id", "title", "message", "is_read", "created_at"]
        read_only_fields = fields
