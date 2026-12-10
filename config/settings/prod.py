import os

from .base import *  # noqa: F403

DEBUG = False

if not os.getenv("SECRET_KEY"):
    raise RuntimeError("Biến môi trường SECRET_KEY là bắt buộc trong môi trường production.")

STATIC_ROOT = BASE_DIR / "staticfiles"  # noqa: F405

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
