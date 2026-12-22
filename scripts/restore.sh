#!/usr/bin/env bash
# Khôi phục PostgreSQL từ file .dump (hoạt động với DATABASE_URL hoặc Docker Compose local)
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Cách dùng: $0 <duong-dan-file.dump>" >&2
  exit 1
fi

DUMP_FILE="$1"
if [ ! -f "$DUMP_FILE" ]; then
  echo "[restore] Không tìm thấy file: $DUMP_FILE" >&2
  exit 1
fi

if [ -n "${DATABASE_URL:-}" ]; then
  echo "[restore] Đang khôi phục ${DUMP_FILE} vào DATABASE_URL ..."
  pg_restore --clean --if-exists --no-owner --no-acl -d "$DATABASE_URL" "$DUMP_FILE"
else
  DB_USER="${DB_USER:-postgres}"
  DB_NAME="${DB_NAME:-ticketdesk}"
  echo "[restore] Đang khôi phục ${DUMP_FILE} vào container db (${DB_NAME}) ..."
  docker compose exec -T db pg_restore -U "$DB_USER" -d "$DB_NAME" --clean --if-exists --no-owner --no-acl < "$DUMP_FILE"
fi

echo "[restore] Khôi phục hoàn tất!"
