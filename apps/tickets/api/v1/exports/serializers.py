from rest_framework import serializers

from apps.tickets.models import Ticket, TicketExport


class TicketExportCreateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Ticket.Status.choices, required=False)
    priority = serializers.ChoiceField(choices=Ticket.Priority.choices, required=False)
    category = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        cleaned = {}
        if "status" in attrs:
            cleaned["status"] = attrs["status"]
        if "priority" in attrs:
            cleaned["priority"] = attrs["priority"]
        if attrs.get("category") is not None:
            cleaned["category"] = str(attrs["category"])
        return cleaned


class TicketExportSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    requested_by = serializers.StringRelatedField(read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = TicketExport
        fields = [
            "id",
            "status",
            "status_display",
            "requested_by",
            "filters",
            "row_count",
            "download_url",
            "error_message",
            "created_at",
            "completed_at",
        ]
        read_only_fields = fields

    def get_download_url(self, obj: TicketExport) -> str | None:
        if obj.status != TicketExport.Status.COMPLETED or not obj.file:
            return None
        request = self.context.get("request")
        path = f"/api/v1/exports/{obj.pk}/download/"
        return request.build_absolute_uri(path) if request else path

