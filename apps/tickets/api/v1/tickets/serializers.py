from rest_framework import serializers

from apps.accounts.models import User
from apps.tickets.models import Ticket


class TicketSerializer(serializers.ModelSerializer):
    created_by = serializers.StringRelatedField(read_only=True)
    assignee_name = serializers.StringRelatedField(source="assignee", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    priority_display = serializers.CharField(source="get_priority_display", read_only=True)

    class Meta:
        model = Ticket
        fields = [
            "id",
            "title",
            "description",
            "status",
            "status_display",
            "priority",
            "priority_display",
            "category",
            "created_by",
            "assignee",
            "assignee_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["status", "assignee", "created_at", "updated_at"]

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise serializers.ValidationError("Tiêu đề tối thiểu 5 ký tự.")
        return cleaned


class AssignTicketSerializer(serializers.Serializer):
    agent_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.AGENT)
    )
