#!/usr/bin/env bash
# Backup PostgreSQL (hoạt động với cả DATABASE_URL trên Render/Neon lẫn Docker Compose local)
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
TIMESTAMP="$(date +%F_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/ticketdesk_${TIMESTAMP}.dump"

mkdir -p "$BACKUP_DIR"

if [ -n "${DATABASE_URL:-}" ]; then
  echo "[backup] Đang sao lưu PostgreSQL từ DATABASE_URL -> ${OUT_FILE}"
  pg_dump "$DATABASE_URL" -Fc --no-owner --no-acl -f "$OUT_FILE"
else
  DB_USER="${DB_USER:-postgres}"
  DB_NAME="${DB_NAME:-ticketdesk}"
  echo "[backup] Đang sao lưu PostgreSQL từ container db (${DB_NAME}) -> ${OUT_FILE}"
  docker compose exec -T db pg_dump -U "$DB_USER" -Fc --no-owner --no-acl "$DB_NAME" > "$OUT_FILE"
fi

if [ ! -s "$OUT_FILE" ]; then
  echo "[backup] LỖI: File backup rỗng!" >&2
  rm -f "$OUT_FILE"
  exit 1
fi

find "$BACKUP_DIR" -name "ticketdesk_*.dump" -mtime "+${RETENTION_DAYS}" -delete
echo "[backup] Hoàn tất: ${OUT_FILE} ($(du -h "$OUT_FILE" | cut -f1))"
