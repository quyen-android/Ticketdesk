import uuid

import django.db.models.deletion
from django.db import migrations, models


def copy_ticket_links(apps, schema_editor):
    """Chuyển quan hệ Attachment.ticket cũ sang bảng nối TicketAttachment."""
    Attachment = apps.get_model("tickets", "Attachment")
    TicketAttachment = apps.get_model("tickets", "TicketAttachment")
    TicketAttachment.objects.bulk_create(
        [
            TicketAttachment(ticket_id=att.ticket_id, attachment_id=att.pk)
            for att in Attachment.objects.all()
        ]
    )


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0002_remove_attachment_url_attachment_file_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="TicketAttachment",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "attachment",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ticket_link",
                        to="tickets.attachment",
                    ),
                ),
                (
                    "ticket",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="attachment_links",
                        to="tickets.ticket",
                    ),
                ),
            ],
            options={"db_table": "tickets_ticket_attachment_link"},
        ),
        migrations.CreateModel(
            name="CommentAttachment",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "attachment",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="comment_link",
                        to="tickets.attachment",
                    ),
                ),
                (
                    "comment",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="attachment_links",
                        to="tickets.comment",
                    ),
                ),
            ],
            options={"db_table": "tickets_comment_attachment_link"},
        ),
        migrations.RunPython(copy_ticket_links, migrations.RunPython.noop),
        migrations.RemoveField(model_name="attachment", name="ticket"),
    ]
