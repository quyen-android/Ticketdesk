# TicketDesk — Hệ thống tiếp nhận & xử lý yêu cầu hỗ trợ nội bộ

**TicketDesk** là dự án capstone Full-stack Python/Django xây dựng hệ thống Helpdesk nội bộ cho 3 vai trò: **Khách hàng (`customer`)**, **Nhân viên hỗ trợ (`agent`)** và **Quản lý/Admin (`manager`)**.

---

## 1. Công nghệ sử dụng

- **Backend**: Python 3.12, Django 6.1, Django REST Framework, `drf-spectacular` (OpenAPI/Swagger), `django-filter`, `djangorestframework-simplejwt`
- **Database & Cache/Queue**: PostgreSQL, Redis, Celery & Celery Beat
- **Xử lý file & Export**: `openpyxl` (xuất báo cáo Excel `.xlsx`), Django File Storage (hỗ trợ local `media/` và S3-compatible qua `django-storages`)
- **Frontend**: Django Templates, HTMX 2.0, Bootstrap 5.3, Chart.js 4.4, CSS Design System (`static/css/ticketdesk.css`)
- **Kiểm thử & Chất lượng code**: `pytest`, `pytest-django`, `factory-boy`, `Faker`, `ruff`, `mypy`

---

## 2. Chức năng chính

### Phân quyền & Tài khoản (`apps/accounts`)
- **3 vai trò**: `Khách hàng`, `Nhân viên hỗ trợ`, `Quản lý (Admin)` (Custom `User` dùng UUID làm khóa chính).
- **Xác thực Web**:
  - Đăng nhập bằng **Username hoặc Email** kèm nút hiện/ẩn mật khẩu (`/desk/login/`).
  - Đăng ký tài khoản Khách hàng mới (`/desk/register/`).
  - **Đăng nhập bằng Google OAuth 2.0** (`/desk/auth/google/`).
  - **Quên mật khẩu qua Email SMTP** (`/desk/password-reset/` → bấm link trong email tới trang đặt mật khẩu mới `/desk/reset/<uidb64>/<token>/`).
- **Xác thực API**: JWT (`POST /api/v1/token/`, `POST /api/v1/token/refresh/`) và Session.
- **Quản lý cá nhân & Phân quyền**:
  - Xem/cập nhật thông tin cá nhân (`GET/PATCH /api/v1/users/me/`) và đổi mật khẩu (`POST /api/v1/users/me/change-password/`).
  - Quản lý phân quyền vai trò và khóa/mở khóa tài khoản (`PATCH /api/v1/users/{id}/set-role/`). Tài khoản bị tắt `is_active` bị chặn ngay lập tức ở cả Web và API bởi `ActiveUserRequiredMiddleware` & `IsActiveUser`.

### Quản lý Ticket, Trao đổi & File đính kèm (`apps/tickets`)
- **Vòng đời Ticket**:
  - Chỉ **Khách hàng** được tạo mới ticket (kèm đính kèm nhiều file).
  - **Quản lý (Admin)** gán ticket cho Nhân viên hoặc chính mình, lọc nhanh mục **Được gán cho tôi**, và quản lý danh mục ticket.
  - Cập nhật trạng thái an toàn với `@transaction.atomic` + `select_for_update()`: `Mới` → `Đang xử lý` → `Đã xử lý` → `Đã đóng`. Khi Khách hàng phản hồi trên ticket `Đã xử lý`, ticket tự động quay lại `Đang xử lý`.
  - Chặn chỉnh sửa, bình luận và upload file trên ticket đã đóng (`409 Conflict`).
- **Bình luận & Tệp đính kèm an toàn**:
  - Tổ chức tách biệt bảng `Attachment` với 2 bảng nối `TicketAttachment` (file gắn lúc tạo ticket) và `CommentAttachment` (file hiển thị trực tiếp bên dưới từng bình luận).
  - Kiểm tra định dạng cho phép (`png`, `jpg`, `jpeg`, `pdf`, `docx`) và dung lượng tối đa **5 MB**.
  - Chống IDOR ở cả API và Web theo đúng vai trò.
- **Tác vụ nền (Celery + Redis)**:
  - Gửi email thông báo tự động khi trạng thái ticket thay đổi qua `transaction.on_commit` (có retry backoff khi lỗi mạng).
  - Lịch định kỳ Celery Beat nhắc các ticket mở quá hạn lúc 08:00 mỗi ngày (`remind_overdue_tickets`).
  - Xuất báo cáo Excel `.xlsx` chạy nền (`POST /api/v1/exports/` → `202 Accepted`, tự động cập nhật trạng thái và tải về tại `/api/v1/exports/{id}/download/`).
- **Dashboard & Cache Thống kê**:
  - Giao diện HTMX tại `/desk/` với Sidebar dọc (Dark Theme cho Sidebar Admin, Light Theme cho Nhân viên & Khách hàng), responsive với Offcanvas trên mobile.
  - Khối **Tổng quan** (4 thẻ KPI) + mục **Thống kê chi tiết** (biểu đồ Chart.js & bảng ticket cần chú ý) cho cả 3 vai trò.
  - Dữ liệu thống kê toàn hệ thống được cache qua Redis (`dashboard:stats`, TTL 300s) và tự động xóa cache khi dữ liệu ticket thay đổi.

### Thông báo nội bộ (`apps/notifications`)
- Tự động tạo thông báo khi có ticket mới, khi được gán xử lý, khi đổi trạng thái, hoặc khi có bình luận mới.
- Hiển thị ngay trên biểu tượng chuông ở Sidebar kèm số lượng chưa đọc (`GET /api/v1/notifications/`, `POST /{id}/read/`, `POST /read-all/`).

---

## 3. Cấu trúc thư mục

```text
ticket/
├── apps/
│   ├── accounts/          # Custom User, Login/Register/Google OAuth, Reset password, API /users/, /token/
│   ├── notifications/     # Model Notification, services phát thông báo, API /notifications/
│   └── tickets/           # Ticket, Category, Comment, Attachment (link tables), TicketExport
│       ├── api/v1/        # REST API endpoints (tickets, categories, comments, attachments, exports)
│       ├── management/commands/
│       │   ├── seed_tickets.py
│       │   └── benchmark_stats_cache.py
│       ├── migrations/
│       ├── selectors.py   # Truy vấn thống kê, cache & attachment
│       ├── services.py    # Logic nghiệp vụ transaction.atomic + on_commit
│       ├── tasks.py       # Celery tasks: email, nhắc quá hạn, xuất Excel
│       ├── urls.py        # Web routes (/desk/...)
│       └── views.py       # Web views & HTMX partials
├── config/
│   ├── settings/          # base.py, dev.py, prod.py, test.py
│   ├── celery.py          # Khởi tạo Celery app
│   ├── exceptions.py      # Xử lý lỗi tập trung DRF
│   ├── middleware.py      # ActiveUserRequiredMiddleware & IsActiveUser
│   └── urls.py            # Root URLs
├── static/css/
│   └── ticketdesk.css     # CSS Design System (variables & theme)
├── templates/tickets/     # Giao diện Web HTMX, Auth, Stats & Partials
├── manage.py
└── pyproject.toml         # Cấu hình pytest, ruff, mypy
```

---

## 4. Hướng dẫn cài đặt & Chạy local

### Bước 1: Chuẩn bị môi trường
- Python 3.12, PostgreSQL (cổng `5432`) và Redis (cổng `6379`).
- Cấu hình file `.env` tại thư mục gốc `d:\ki9\ticket\.env`:

```env
SECRET_KEY=thay-bang-chuoi-bi-mat-toi-thieu-32-ky-tu
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

DB_NAME=ticketdesk
DB_USER=postgres
DB_PASSWORD=your_db_password
DB_HOST=localhost
DB_PORT=5432

REDIS_URL=redis://localhost:6379/0
REDIS_CACHE_URL=redis://localhost:6379/1

# Email SMTP (Gmail App Password nếu gửi mail thật; bỏ trống sẽ in ra console)
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your_email@gmail.com
EMAIL_HOST_PASSWORD=your_16_char_app_password
DEFAULT_FROM_EMAIL=your_email@gmail.com

# Google OAuth 2.0 (Redirect URI: http://127.0.0.1:8000/desk/auth/google/callback/)
GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-google-client-secret
```

### Bước 2: Khởi tạo database & dữ liệu mẫu
```powershell
python manage.py migrate
python manage.py createsuperuser
# (Tùy chọn) Seed dữ liệu mẫu 10.000 ticket để test hiệu năng & cache:
python manage.py seed_tickets --count 10000
```

### Bước 3: Chạy hệ thống
Mở các terminal riêng trong môi trường Python (`django_env`):

```powershell
# Terminal 1: Web server Django
python manage.py runserver

# Terminal 2: Celery Worker (trên Windows thêm -P solo)
celery -A config worker -l info -P solo

# Terminal 3: Celery Beat (lịch nhắc ticket quá hạn 08:00 mỗi ngày)
celery -A config beat -l info
```

### Chạy toàn bộ hệ thống bằng Docker Compose
```powershell
copy .env.example .env
docker compose up --build -d
docker compose exec web python manage.py createsuperuser
```

### Truy cập nhanh
- **Ứng dụng Web (HTMX Workbench)**: `http://127.0.0.1:8000/` (tự động chuyển sang `/desk/login/` hoặc `/desk/`)
- **Health Check**: `http://127.0.0.1:8000/healthz/`
- **Swagger UI (API Docs)**: `http://127.0.0.1:8000/api/v1/docs/`
- **OpenAPI Schema**: `http://127.0.0.1:8000/api/v1/schema/`
- **Django Admin**: `http://127.0.0.1:8000/admin/`

---

## 5. Triển khai Production (Render + Sentry) & Vận hành

- **Render Blueprint**: [render.yaml](render.yaml) (deploy tự động bằng Docker, kiểm tra sức khỏe tại `/healthz/`).
- **Production Settings + Sentry**: [config/settings/prod.py](config/settings/prod.py) (hỗ trợ `DATABASE_URL`, `RENDER_EXTERNAL_HOSTNAME`, `CSRF_TRUSTED_ORIGINS`, `SECURE_HSTS_SECONDS`, `SENTRY_DSN`).
- **CI/CD**: [.github/workflows/ci.yml](.github/workflows/ci.yml) tự động chạy `ruff`, `pytest`, đẩy image lên GHCR và trigger `RENDER_DEPLOY_HOOK_URL` khi push lên `main`/`master`.
- **Backup / Restore & Runbook**: xem chi tiết tại [docs/RUNBOOK.md](docs/RUNBOOK.md), [scripts/backup.sh](scripts/backup.sh), [scripts/restore.sh](scripts/restore.sh).

---

## 6. Kiểm thử & Chất lượng code

```powershell
# Kiểm tra cấu hình Django
python manage.py check

# Chạy toàn bộ bộ test tự động
pytest

# Đo thời gian phản hồi trang thống kê trước/sau cache
python manage.py benchmark_stats_cache

# Kiểm tra lint và kiểu dữ liệu
ruff check .
mypy apps config
```
