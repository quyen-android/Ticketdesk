# Changelog

Tất cả thay đổi đáng chú ý của dự án **TicketDesk** được ghi nhận tại đây.

## [v1.0.0] - 2026-12-17

### Tính năng mới
- **Tài khoản & Phân quyền (`apps/accounts`)**: Custom `User` (UUID, 3 vai trò `customer`, `agent`, `manager`), đăng nhập bằng username/email, đăng ký, Google OAuth 2.0, quên mật khẩu qua email SMTP, đổi mật khẩu, phân quyền & khóa tài khoản (`ActiveUserRequiredMiddleware`).
- **Quản lý Ticket (`apps/tickets`)**: CRUD ticket, gán người xử lý (nhân viên & admin), vòng lặp trạng thái (`new` → `in_progress` → `resolved` ↔ `in_progress` → `closed`), bình luận 2 phía kèm tệp đính kèm (`TicketAttachment`, `CommentAttachment`, tối đa 5 MB).
- **Tác vụ nền & Cache (Celery + Redis)**: Gửi email khi đổi trạng thái qua `transaction.on_commit`, Celery Beat nhắc ticket quá hạn, xuất báo cáo Excel `.xlsx` chạy nền, Redis cache cho trang thống kê kèm auto-invalidation.
- **Thông báo nội bộ (`apps/notifications`)**: Thông báo theo sự kiện cho cả Admin, Nhân viên và Khách hàng.
- **Giao diện Web**: Django Templates + HTMX + Bootstrap 5 + Chart.js + CSS Design System (`static/css/ticketdesk.css`), Sidebar dọc responsive.
- **Docker & CI/CD**: `Dockerfile` multi-stage, `docker-compose.yml` (`web`, `worker`, `beat`, `db`, `redis`), `.env.example`, GitHub Actions CI (`ruff`, `pytest`, build & push GHCR).
