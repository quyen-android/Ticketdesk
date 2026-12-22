from pathlib import Path
from uuid import UUID

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.core.validators import FileExtensionValidator
from django.db.models import Count, Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import TemplateView

from apps.accounts.models import User
from apps.notifications.services import notify_ticket_created

from .api.v1.attachments.serializers import MAX_ATTACHMENT_SIZE
from .models import ALLOWED_ATTACHMENT_EXTENSIONS, Category, Ticket, TicketExport
from .selectors import (
    get_personal_ticket_statistics,
    get_ticket_attachments,
    get_ticket_statistics,
    get_ticket_statistics_with_meta,
)
from .services import (
    TicketStateError,
    add_ticket_attachment,
    assign_ticket,
    close_ticket,
    request_tickets_export,
    resolve_ticket,
)


def _scoped_tickets_qs(user: User):
    qs = (
        Ticket.objects.select_related("category", "created_by", "assignee")
        .annotate(
            attachment_count=Count("attachment_links__attachment_id", distinct=True)
            + Count("comments__attachment_links__attachment_id", distinct=True)
        )
        .order_by("-created_at")
    )
    if user.role == User.Role.CUSTOMER:
        return qs.filter(created_by=user)
    if user.role == User.Role.AGENT:
        return qs.filter(assignee=user)
    return qs


def _scoped_exports_qs(user: User):
    qs = TicketExport.objects.select_related("requested_by").order_by("-created_at")
    if user.role == User.Role.MANAGER:
        return qs
    return qs.filter(requested_by=user)


def _filter_tickets(request, qs):
    status_val = request.GET.get("status", "").strip()
    priority_val = request.GET.get("priority", "").strip()
    category_val = request.GET.get("category", "").strip()
    query = request.GET.get("q", "").strip()

    if status_val in Ticket.Status.values:
        qs = qs.filter(status=status_val)
    if priority_val.isdigit() and int(priority_val) in Ticket.Priority.values:
        qs = qs.filter(priority=int(priority_val))
    if category_val:
        qs = qs.filter(category_id=category_val)
    if query:
        qs = qs.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if request.GET.get("assigned_to_me") == "1":
        qs = qs.filter(assignee=request.user)
    return qs


def _ticket_context(user: User) -> dict:
    agents = (
        list(
            User.objects.filter(
                Q(role__in=[User.Role.AGENT, User.Role.MANAGER]) | Q(is_superuser=True)
            ).order_by("role", "username")
        )
        if user.role == User.Role.MANAGER
        else []
    )
    return {
        "agents": agents,
        "is_manager": user.role == User.Role.MANAGER,
        "is_customer": user.role == User.Role.CUSTOMER,
        "is_staff_role": user.role in (User.Role.AGENT, User.Role.MANAGER),
    }


def _export_list_context(user: User, notice: str = "", error: str = "") -> dict:
    exports = list(_scoped_exports_qs(user)[:10])
    has_active = any(
        e.status in (TicketExport.Status.PENDING, TicketExport.Status.PROCESSING) for e in exports
    )
    return {
        "exports": exports,
        "has_active": has_active,
        "notice": notice,
        "error": error,
    }


def _paginate_tickets(request, qs, per_page: int = 10):
    paginator = Paginator(qs, per_page)
    return paginator.get_page(request.GET.get("page"))


class TicketStatsView(LoginRequiredMixin, UserPassesTestMixin, TemplateView):
    template_name = "tickets/ticket_stats.html"

    def test_func(self):
        return self.request.user.role in [User.Role.AGENT, User.Role.MANAGER]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(get_ticket_statistics())
        return context


class TicketWorkbenchView(LoginRequiredMixin, TemplateView):
    """Giao diện HTMX để kiểm tra trực tiếp Ticket, Email Celery, Upload file và Xuất Excel."""

    template_name = "tickets/workbench.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        scoped_qs = _scoped_tickets_qs(user)
        page_obj = _paginate_tickets(self.request, scoped_qs)
        role_summary = scoped_qs.aggregate(
            total=Count("id"),
            new_or_unassigned=Count(
                "id",
                filter=Q(assignee__isnull=True)
                if user.role == User.Role.MANAGER
                else Q(status=Ticket.Status.NEW),
            ),
            in_progress=Count("id", filter=Q(status=Ticket.Status.IN_PROGRESS)),
            done=Count(
                "id",
                filter=Q(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED]),
            ),
        )
        context.update(_ticket_context(user))
        context.update(_export_list_context(user))
        context.update(
            {
                "page_obj": page_obj,
                "tickets": page_obj.object_list,
                "role_summary": role_summary,
                "categories": Category.objects.all().order_by("name"),
                "status_choices": Ticket.Status.choices,
                "priority_choices": Ticket.Priority.choices,
                "allowed_extensions": ", ".join(ALLOWED_ATTACHMENT_EXTENSIONS),
            }
        )
        if user.role == User.Role.MANAGER:
            stats_data, cache_hit = get_ticket_statistics_with_meta()
            context.update(
                {
                    "stats_data": stats_data,
                    "stats_cache_hit": cache_hit,
                    "all_users": User.objects.all().order_by("username"),
                    "role_choices": User.Role.choices,
                }
            )
        else:
            context["stats_data"] = get_personal_ticket_statistics(user)
        return context


@login_required
@require_GET
def ticket_list_partial(request):
    qs = _filter_tickets(request, _scoped_tickets_qs(request.user))
    page_obj = _paginate_tickets(request, qs)
    context = {
        "page_obj": page_obj,
        "tickets": page_obj.object_list,
        **_ticket_context(request.user),
    }
    return render(request, "tickets/partials/ticket_list.html", context)


@login_required
@require_POST
def ticket_create_htmx(request):
    if request.user.role != User.Role.CUSTOMER:
        raise PermissionDenied("Chỉ khách hàng mới được tạo ticket mới.")

    title = request.POST.get("title", "").strip()
    description = request.POST.get("description", "").strip()
    priority_raw = request.POST.get("priority", str(Ticket.Priority.MEDIUM))
    category_id = request.POST.get("category", "").strip()

    error = ""
    if len(title) < 5:
        error = "Tiêu đề tối thiểu 5 ký tự."
    elif not description:
        error = "Mô tả không được để trống."
    else:
        priority = (
            int(priority_raw)
            if priority_raw.isdigit() and int(priority_raw) in Ticket.Priority.values
            else Ticket.Priority.MEDIUM
        )
        category = Category.objects.filter(pk=category_id).first() if category_id else None
        ticket = Ticket.objects.create(
            title=title,
            description=description,
            priority=priority,
            category=category,
            created_by=request.user,
        )
        notify_ticket_created(ticket)

    page_obj = _paginate_tickets(request, _scoped_tickets_qs(request.user))
    context = {
        "page_obj": page_obj,
        "tickets": page_obj.object_list,
        "notice": "" if error else "Đã tạo ticket mới thành công.",
        "error": error,
        **_ticket_context(request.user),
    }
    return render(request, "tickets/partials/ticket_list.html", context)


def _render_ticket_card(request, ticket_id: UUID, notice: str = "", error: str = ""):
    ticket = get_object_or_404(_scoped_tickets_qs(request.user), pk=ticket_id)
    context = {
        "ticket": ticket,
        "notice": notice,
        "error": error,
        **_ticket_context(request.user),
    }
    return render(request, "tickets/partials/ticket_card.html", context)


@login_required
@require_POST
def ticket_assign_htmx(request, pk: UUID):
    if request.user.role != User.Role.MANAGER:
        raise PermissionDenied("Chỉ Manager mới có quyền gán người xử lý.")

    agent_id = request.POST.get("agent_id", "").strip()
    agent = (
        User.objects.filter(pk=agent_id)
        .filter(Q(role__in=[User.Role.AGENT, User.Role.MANAGER]) | Q(is_superuser=True))
        .first()
        if agent_id
        else None
    )
    if agent is None:
        return _render_ticket_card(request, pk, error="Vui lòng chọn nhân viên hỗ trợ hợp lệ.")

    try:
        assign_ticket(pk, agent)
    except TicketStateError as exc:
        return _render_ticket_card(request, pk, error=str(exc))

    return _render_ticket_card(
        request,
        pk,
        notice=f"Đã gán cho {agent.username} và đẩy task gửi email vào Celery.",
    )


@login_required
@require_POST
def ticket_resolve_htmx(request, pk: UUID):
    if request.user.role == User.Role.CUSTOMER:
        raise PermissionDenied("Khách hàng không thể đánh dấu đã xử lý.")

    ticket = get_object_or_404(_scoped_tickets_qs(request.user), pk=pk)
    try:
        resolve_ticket(ticket.pk)
    except TicketStateError as exc:
        return _render_ticket_card(request, pk, error=str(exc))

    return _render_ticket_card(
        request,
        pk,
        notice="Đã chuyển sang Đã xử lý và đẩy task gửi email vào Celery.",
    )


@login_required
@require_POST
def ticket_close_htmx(request, pk: UUID):
    if request.user.role == User.Role.CUSTOMER:
        raise PermissionDenied("Khách hàng không thể đóng ticket.")

    ticket = get_object_or_404(_scoped_tickets_qs(request.user), pk=pk)
    try:
        close_ticket(ticket.pk)
    except TicketStateError as exc:
        return _render_ticket_card(request, pk, error=str(exc))

    return _render_ticket_card(
        request,
        pk,
        notice="Đã đóng ticket và đẩy task gửi email vào Celery.",
    )


def _render_attachment_panel(request, ticket: Ticket, notice: str = "", error: str = ""):
    attachments = get_ticket_attachments(ticket)
    return render(
        request,
        "tickets/partials/attachment_panel.html",
        {
            "ticket": ticket,
            "attachments": attachments,
            "allowed_extensions": ", ".join(ALLOWED_ATTACHMENT_EXTENSIONS),
            "is_manager": request.user.role == User.Role.MANAGER,
            "notice": notice,
            "error": error,
        },
    )


@login_required
@require_GET
def ticket_attachments_partial(request, pk: UUID):
    ticket = get_object_or_404(_scoped_tickets_qs(request.user), pk=pk)
    return _render_attachment_panel(request, ticket)


@login_required
@require_POST
def ticket_attachment_upload_htmx(request, pk: UUID):
    ticket = get_object_or_404(_scoped_tickets_qs(request.user), pk=pk)
    if ticket.status == Ticket.Status.CLOSED:
        return _render_attachment_panel(
            request, ticket, error="Ticket đã đóng, không thể tải lên tệp đính kèm."
        )

    uploaded_file = request.FILES.get("file")
    if uploaded_file is None:
        return _render_attachment_panel(request, ticket, error="Vui lòng chọn một tệp để tải lên.")

    if uploaded_file.size > MAX_ATTACHMENT_SIZE:
        return _render_attachment_panel(request, ticket, error="File tối đa 5 MB.")

    validator = FileExtensionValidator(ALLOWED_ATTACHMENT_EXTENSIONS)
    try:
        validator(uploaded_file)
    except ValidationError:
        allowed = ", ".join(ALLOWED_ATTACHMENT_EXTENSIONS)
        return _render_attachment_panel(
            request,
            ticket,
            error=f"Định dạng file không hợp lệ. Chỉ cho phép: {allowed}.",
        )

    add_ticket_attachment(ticket, request.user, uploaded_file)
    return _render_attachment_panel(
        request, ticket, notice=f"Đã tải lên tệp {uploaded_file.name}."
    )


@login_required
@require_POST
def ticket_attachment_delete_htmx(request, ticket_pk: UUID, pk: UUID):
    ticket = get_object_or_404(_scoped_tickets_qs(request.user), pk=ticket_pk)
    if ticket.status == Ticket.Status.CLOSED:
        return _render_attachment_panel(
            request, ticket, error="Ticket đã đóng, không thể xóa tệp đính kèm."
        )

    attachment = get_object_or_404(get_ticket_attachments(ticket), pk=pk)
    if request.user.role != User.Role.MANAGER and attachment.uploaded_by_id != request.user.id:
        raise PermissionDenied("Bạn không có quyền xóa tệp đính kèm này.")

    if attachment.file:
        attachment.file.delete(save=False)
    attachment.delete()
    return _render_attachment_panel(request, ticket, notice="Đã xóa tệp đính kèm.")


@login_required
@require_GET
def export_list_partial(request):
    return render(request, "tickets/partials/export_list.html", _export_list_context(request.user))


@login_required
@require_POST
def export_create_htmx(request):
    filters = {}
    status_val = request.POST.get("status", "").strip()
    priority_val = request.POST.get("priority", "").strip()
    category_val = request.POST.get("category", "").strip()

    if status_val in Ticket.Status.values:
        filters["status"] = status_val
    if priority_val.isdigit() and int(priority_val) in Ticket.Priority.values:
        filters["priority"] = int(priority_val)
    if category_val:
        filters["category"] = category_val

    request_tickets_export(user=request.user, filters=filters)
    context = _export_list_context(
        request.user,
        notice="Đã tạo yêu cầu xuất Excel chạy nền. Trạng thái sẽ tự cập nhật.",
    )
    return render(request, "tickets/partials/export_list.html", context)


@login_required
@require_GET
def export_download_web(request, pk: UUID):
    export_job = get_object_or_404(_scoped_exports_qs(request.user), pk=pk)
    if export_job.status != TicketExport.Status.COMPLETED or not export_job.file:
        return HttpResponse("File báo cáo chưa sẵn sàng để tải xuống.", status=409)

    filename = Path(export_job.file.name).name
    return FileResponse(
        export_job.file.open("rb"),
        as_attachment=True,
        filename=filename,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
