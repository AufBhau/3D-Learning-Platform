"""
Django settings for learning_platform project.
"""

from pathlib import Path
import os
import sys

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path):
    """Load KEY=VALUE pairs from a .env file into os.environ (no overwrite)."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key or key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


def env(key, default=None):
    return os.environ.get(key, default)


def env_bool(key, default=False):
    value = os.environ.get(key)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


DEBUG = env_bool("DJANGO_DEBUG", False)

_secret = env("DJANGO_SECRET_KEY")
_running_tests = "test" in sys.argv
if _secret:
    SECRET_KEY = _secret
elif DEBUG or _running_tests:
    SECRET_KEY = "django-insecure-dev-only-change-me-before-deploy"
else:
    raise ImproperlyConfigured(
        "Set DJANGO_SECRET_KEY in the environment (or .env). "
        "An insecure fallback is only allowed when DJANGO_DEBUG=True."
    )

ALLOWED_HOSTS = [
    host.strip()
    for host in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in env("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "courses",
    "accounts.apps.AccountsConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "learning_platform.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.media",
                "accounts.context_processors.role_context",
            ],
        },
    },
]

WSGI_APPLICATION = "learning_platform.wsgi.application"

# No DATABASE_URL: local runserver and tests keep using SQLite.
# Docker Compose and AWS set DATABASE_URL, and that environment uses PostgreSQL.
_db_url = env("DATABASE_URL")
if _db_url:
    import dj_database_url

    DATABASES = {"default": dj_database_url.parse(_db_url, conn_max_age=600)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
_staticfiles_backend = (
    "django.contrib.staticfiles.storage.StaticFilesStorage"
    if DEBUG or _running_tests
    else "whitenoise.storage.CompressedStaticFilesStorage"
)
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": _staticfiles_backend,
    },
}
# Serve app static/ without collectstatic during local DEBUG / tests.
WHITENOISE_USE_FINDERS = DEBUG or _running_tests
WHITENOISE_AUTOREFRESH = DEBUG

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# Local disk media for demos / PythonAnywhere. Set False when using object storage.
SERVE_MEDIA = env_bool("DJANGO_SERVE_MEDIA", True)

# Login brute-force protection (cache-backed).
LOGIN_ATTEMPT_LIMIT = int(env("DJANGO_LOGIN_ATTEMPT_LIMIT", "5"))
LOGIN_ATTEMPT_WINDOW = int(env("DJANGO_LOGIN_ATTEMPT_WINDOW", "300"))
# Higher ceiling for all failures from one client IP (stops username spraying).
LOGIN_IP_ATTEMPT_LIMIT = int(env("DJANGO_LOGIN_IP_ATTEMPT_LIMIT", "20"))
# 0 = ignore X-Forwarded-For and use REMOTE_ADDR. Set to the number of reverse
# proxies you control (usually 1). Never trust the header without this.
TRUSTED_PROXY_COUNT = int(env("DJANGO_TRUSTED_PROXY_COUNT", "0"))

# Upload caps (request body + per-field checks in forms/serializers).
DATA_UPLOAD_MAX_MEMORY_SIZE = int(env("DJANGO_DATA_UPLOAD_MAX_MEMORY_SIZE", str(25 * 1024 * 1024)))
FILE_UPLOAD_MAX_MEMORY_SIZE = DATA_UPLOAD_MAX_MEMORY_SIZE
MAX_LESSON_MODEL_BYTES = int(env("DJANGO_MAX_LESSON_MODEL_BYTES", str(20 * 1024 * 1024)))
MAX_COURSE_THUMBNAIL_BYTES = int(
    env("DJANGO_MAX_COURSE_THUMBNAIL_BYTES", str(2 * 1024 * 1024))
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"
LOGIN_URL = "login"

_drf_renderers = [
    "rest_framework.renderers.JSONRenderer",
]
if DEBUG or _running_tests:
    _drf_renderers.append("rest_framework.renderers.BrowsableAPIRenderer")

_throttle_rates = {
    "anon": env("DJANGO_THROTTLE_ANON", "60/min"),
    "user": env("DJANGO_THROTTLE_USER", "120/min"),
}
if _running_tests:
    # Keep suite fast; dedicated tests override rates when checking 429s.
    _throttle_rates = {"anon": "10000/min", "user": "10000/min"}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_RENDERER_CLASSES": _drf_renderers,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": _throttle_rates,
}

# PythonAnywhere / reverse proxies terminate TLS and set this header.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

if not DEBUG and not _running_tests:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(env("DJANGO_SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool(
        "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", True
    )
    SECURE_HSTS_PRELOAD = env_bool("DJANGO_SECURE_HSTS_PRELOAD", True)
    SECURE_CONTENT_TYPE_NOSNIFF = True
