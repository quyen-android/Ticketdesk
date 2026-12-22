# TicketDesk — Runbook Vận hành Production (Render + Sentry)

Tài liệu vận hành cho hệ thống **TicketDesk** triển khai trên **Render** kết hợp giám sát lỗi **Sentry**, **Health Check (`/healthz/`)**, **UptimeRobot** và quy trình sao lưu/khôi phục PostgreSQL.

---

## 1. Thông tin hệ thống & Kiến trúc

| Thành phần | Công nghệ / Dịch vụ | Ghi chú |
| :--- | :--- | :--- |
| **Web Service** | Render (Docker — Gunicorn + WhiteNoise) | HTTPS tự động, chạy `scripts/start.sh` |
| **Database** | PostgreSQL 16 (Render PostgreSQL hoặc Neon) | Kết nối qua `DATABASE_URL` |
| **Giám sát lỗi** | Sentry (`sentry-sdk[django]`) | Nhận stacktrace & gửi cảnh báo email |
| **Health Check** | `GET /healthz/` | Kiểm tra `SELECT 1` PostgreSQL, trả `200`/`503` |
| **Uptime Monitor** | UptimeRobot / Better Stack | Ping `https://<domain>/healthz/` mỗi 5 phút |
| **CI/CD** | GitHub Actions ([ci.yml](../.github/workflows/ci.yml)) | Lint (`ruff`) → `pytest` → GHCR → Trigger Render |
| **Quản lý Secrets** | Render Environment Variables & GitHub Secrets | **Không bao giờ** commit secret vào Git |

### Danh sách biến môi trường Production (Render Dashboard → Environment)

| Biến | Bắt buộc | Ví dụ / Ghi chú |
| :--- | :---: | :--- |
| `DJANGO_SETTINGS_MODULE` | Có | `config.settings.prod` |
| `SECRET_KEY` | Có | Chuỗi ngẫu nhiên >= 50 ký tự (Render tự sinh qua `render.yaml`) |
| `DEBUG` | Có | `False` |
| `DATABASE_URL` | Có | `postgresql://user:pass@host:5432/dbname?sslmode=require` |
| `CELERY_TASK_ALWAYS_EAGER` | Có (Free) | `True` (chạy gửi mail/xuất Excel đồng bộ vì gói Free không có worker riêng) |
| `SENTRY_DSN` | Khuyên dùng | Lấy từ Sentry → Project Settings → Client Keys (DSN) |
| `SENTRY_ENVIRONMENT` | Tùy chọn | `production` |
| `ALLOWED_HOSTS` | Tùy chọn | Render tự cung cấp `RENDER_EXTERNAL_HOSTNAME`, chỉ cần điền thêm nếu gắn custom domain |
| `CSRF_TRUSTED_ORIGINS` | Tùy chọn | Tự thêm `https://<RENDER_EXTERNAL_HOSTNAME>`, điền thêm nếu có custom domain |
| `EMAIL_BACKEND`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Tùy chọn | Cấu hình Gmail App Password nếu gửi email thật |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Tùy chọn | Cập nhật Authorized Redirect URI sang `https://<domain>/desk/auth/google/callback/` |

### GitHub Repository Secrets (để CI tự động deploy lên Render)
- `RENDER_DEPLOY_HOOK_URL`: Lấy tại **Render Dashboard → Service → Settings → Deploy Hook**.
- `APP_HEALTHCHECK_URL`: `https://<ten-app>.onrender.com/healthz/`.

---

## 2. Quy trình Deploy & Rollback

### Deploy lần đầu lên Render
1. Tạo PostgreSQL miễn phí trên **Neon** (khuyên dùng vì không hết hạn sau 30 ngày) hoặc **Render PostgreSQL**, lấy chuỗi `DATABASE_URL`.
2. Trên **Render Dashboard → New → Blueprint** (hoặc **Web Service → Docker**), chọn repo GitHub chứa [render.yaml](../render.yaml).
3. Điền `DATABASE_URL` và `SENTRY_DSN` (từ [sentry.io](https://sentry.io)) trong mục **Environment**.
4. Bấm **Deploy**. Render build [Dockerfile](../Dockerfile), chạy `scripts/start.sh` (`migrate --noinput` + `gunicorn`), và kiểm tra `GET /healthz/`.
5. Tạo tài khoản Quản lý (Admin) đầu tiên:
   - Cách 1: Dùng Render Shell (nếu gói hỗ trợ) hoặc chạy từ máy local trỏ tạm `DATABASE_URL` vào DB production:
     ```powershell
     $env:DATABASE_URL="postgresql://..."
     $env:DJANGO_SETTINGS_MODULE="config.settings.base"
     python manage.py createsuperuser
     ```
   - Đảm bảo user quản lý có `role = "manager"`.

### Deploy tự động (CI/CD)
- Mỗi khi merge PR hoặc push vào `main` / `master`:
  1. Job `test` chạy `ruff check .`, `manage.py check`, `pytest --cov=apps`.
  2. Job `build-and-push` build image mới và đẩy lên `ghcr.io`.
  3. Job `deploy-render` gọi `RENDER_DEPLOY_HOOK_URL` rồi kiểm tra `APP_HEALTHCHECK_URL` (`/healthz/`).

### Rollback khi bản deploy mới bị lỗi
1. Mở **Render Dashboard → Service → Events / Deploys**.
2. Chọn bản deploy ổn định gần nhất trước đó → bấm **Rollback to this deploy** (hoặc **Redeploy** commit cũ).
3. Nếu bản lỗi đã chạy migration làm hỏng dữ liệu, thực hiện **khôi phục database** ở Mục 5 trước khi mở lại truy cập.
4. Xác nhận `curl -fsS https://<domain>/healthz/` trả về `{"status": "ok", "database": "ok"}`.

---

## 3. Giám sát & Đọc Log

### Kiểm tra Health Check
```bash
curl -fsS https://<ten-app>.onrender.com/healthz/
# Kết quả mong đợi (HTTP 200):
# {"status": "ok", "database": "ok"}
```

### Kết nối & Kiểm thử Sentry
1. Tạo tài khoản tại [sentry.io](https://sentry.io) → **Create Project → Django** → copy `DSN`.
2. Dán vào biến `SENTRY_DSN` trên Render và redeploy.
3. Vào **Sentry → Alerts → Create Alert** để bật gửi email khi có issue mới.
4. Kiểm thử nhanh (từ máy local trỏ `SENTRY_DSN` hoặc trong shell):
   ```bash
   python -c "import sentry_sdk, os; sentry_sdk.init(dsn=os.environ['SENTRY_DSN']); sentry_sdk.capture_message('Test Sentry alert from TicketDesk')"
   ```
   Xác nhận sự kiện xuất hiện trên Sentry Dashboard và email cảnh báo được gửi.

### Uptime Monitor (UptimeRobot)
- Tạo HTTP(s) Monitor tại [uptimerobot.com](https://uptimerobot.com):
  - URL: `https://<ten-app>.onrender.com/healthz/`
  - Interval: `5 minutes`
  - Alert Contact: Email quản trị
- Ngoài việc báo khi hệ thống sập, ping định kỳ 5 phút giúp hạn chế Render Free ngủ đông.

### Đọc Log
- **Trên Render**: Vào **Service → Logs** (lọc theo mức `ERROR`, `WARNING`, hoặc tìm theo request path).
- **Khi chạy Docker Compose local**:
  ```bash
  docker compose logs -f --tail=100 web worker beat
  ```

---

## 4. Sự cố thường gặp & Cách xử lý

| Sự cố | Dấu hiệu | Cách xử lý |
| :--- | :--- | :--- |
| **Web chậm lần đầu mở (~30–50s)** | Render Free tự sleep sau 15 phút không có request | Bật UptimeRobot ping `/healthz/` mỗi 5 phút |
| **`/healthz/` trả về `503`** | `{"status": "error", "database": "unavailable"}` | Kiểm tra `DATABASE_URL`, trạng thái DB trên Neon/Render, và mục Logs |
| **`CSRF verification failed (403)`** | Không đăng nhập hoặc submit form được trên HTTPS | Kiểm tra `CSRF_TRUSTED_ORIGINS` (phải có `https://...`) và `RENDER_EXTERNAL_HOSTNAME` |
| **Migration lỗi lúc khởi động** | Deploy fail ngay ở bước `python manage.py migrate` | Xem log chi tiết lỗi migration, rollback deploy trước đó, sửa migration và test lại trên local trước khi push |
| **File đính kèm biến mất sau redeploy** | Ổ đĩa Render Free là ephemeral (tạm thời) | Cấu hình Object Storage (Cloudflare R2 / S3 / Supabase Storage) với `USE_S3=True` |
| **Lỗi tăng đột biến trên Sentry** | Email cảnh báo từ Sentry | Mở stacktrace trên Sentry để xác định file/dòng gây lỗi; nếu ảnh hưởng nghiêm trọng thì Rollback ngay trên Render |

---

## 5. Quy trình Backup & Diễn tập Khôi phục (Backup → Xóa → Khôi phục)

> **Nguyên tắc**: Backup chưa từng khôi phục thử thì coi như chưa có backup. Lưu file `.dump` ở ít nhất 1 nơi ngoài server (máy cá nhân / Google Drive / S3).

### Cách chạy Backup & Restore bằng Docker (không cần cài PostgreSQL client trên Windows)
Thay `<DATABASE_URL>` bằng chuỗi External Database URL từ Neon/Render:

```powershell
# 1. Tạo thư mục backups tại thư mục gốc project
mkdir backups -Force

# 2. Backup database production ra file .dump
docker run --rm -v "${PWD}\backups:/backups" postgres:16-alpine `
  pg_dump "<DATABASE_URL>" -Fc --no-owner --no-acl -f /backups/ticketdesk_drill.dump

# Kiểm tra file backup đã có dung lượng > 0
dir backups\ticketdesk_drill.dump
```

*(Hoặc trên Linux/macOS/Git Bash có sẵn `pg_dump`, chạy trực tiếp: `DATABASE_URL="..." ./scripts/backup.sh` và `DATABASE_URL="..." ./scripts/restore.sh backups/ticketdesk_YYYY-MM-DD_HHMMSS.dump`.)*

### Kịch bản diễn tập bắt buộc (Thứ 6)
1. **Tạo dữ liệu đánh dấu**: Đăng nhập web production, tạo 1 ticket mới với tiêu đề `"[DRILL] Test Backup Restore"`.
2. **Chạy Backup**: Chạy lệnh `pg_dump` ở trên tạo `backups/ticketdesk_drill.dump`, xác nhận dung lượng > 0.
3. **Mô phỏng sự cố (Xóa dữ liệu)**: Xóa ticket đánh dấu (hoặc xóa sạch dữ liệu bảng `tickets_ticket` trên bản DB diễn tập) và xác nhận trên web ticket đã biến mất.
4. **Chạy Khôi phục (`pg_restore`)**:
   ```powershell
   docker run --rm -v "${PWD}\backups:/backups" postgres:16-alpine `
     pg_restore --clean --if-exists --no-owner --no-acl -d "<DATABASE_URL>" /backups/ticketdesk_drill.dump
   ```
5. **Xác minh sau khôi phục**:
   - Gọi `GET /healthz/` trả về `200 OK`.
   - Mở trang `/desk/` xác nhận ticket `"[DRILL] Test Backup Restore"` và toàn bộ dữ liệu đã quay trở lại đầy đủ.

### Nhật ký diễn tập Backup / Restore

| Ngày diễn tập | Người thực hiện | Môi trường DB | File backup | Thời gian khôi phục | Kết quả |
| :--- | :--- | :--- | :--- | :--- | :--- |
| *YYYY-MM-DD* | *Tên của bạn* | Render / Neon PostgreSQL | `ticketdesk_drill.dump` | *VD: 45 giây* | *Pass / Ghi chú* |
