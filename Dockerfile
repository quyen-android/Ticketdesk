# Stage 1: Builder - cài đặt dependencies vào virtualenv riêng
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Stage 2: Runtime - image gọn nhẹ, chạy bằng user thường (non-root)
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

RUN useradd --create-home --shell /bin/bash app

COPY --from=builder /opt/venv /opt/venv
COPY . .

RUN mkdir -p /app/media /app/staticfiles \
    && sed -i 's/\r$//' /app/scripts/*.sh \
    && chmod +x /app/scripts/*.sh \
    && SECRET_KEY=build-only-secret-key-at-least-32-chars \
       python manage.py collectstatic --noinput --settings=config.settings.base \
    && chown -R app:app /app

USER app

EXPOSE 8000

CMD ["/app/scripts/start.sh"]
