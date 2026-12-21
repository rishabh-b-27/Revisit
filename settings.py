import os, secrets, tempfile
from pathlib import Path
from cryptography.fernet import Fernet

BASE = Path(__file__).resolve().parent
DATA = Path(os.getenv("REVISIT_DATA", BASE.parent.parent / "work" / "private"))
os.umask(0o077)
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)


def key(name, create):
    file = DATA / name
    if not file.exists():
        if (DATA / "vault.sqlite3").exists():
            raise RuntimeError("Restore missing key before startup")
        with tempfile.NamedTemporaryFile(dir=DATA) as f:
            f.write(create())
            f.flush()
            try:
                os.link(f.name, file)
            except FileExistsError:
                pass
    return file.read_bytes()


SECRET_KEY = key("django.secret", lambda: secrets.token_urlsafe(64).encode()).decode()
CIPHER = Fernet(key("data.key", Fernet.generate_key))
ALLOWED_HOSTS = ["127.0.0.1"]
ROOT_URLCONF = "vault.views"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "vault",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA / "vault.sqlite3",
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 10},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
MIDDLEWARE = [
    "vault.views.boundary",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]
SESSION_COOKIE_NAME = "rv_session"
SESSION_COOKIE_AGE = 1800
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_NAME = "rv_csrf"
CSRF_COOKIE_HTTPONLY = True
SECURE_REFERRER_POLICY = "no-referrer"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 15},
    },
    *(
        {"NAME": "django.contrib.auth.password_validation." + x}
        for x in [
            "UserAttributeSimilarityValidator",
            "CommonPasswordValidator",
            "NumericPasswordValidator",
        ]
    ),
]
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"null": {"class": "logging.NullHandler"}},
    "loggers": {"django.server": {"handlers": ["null"], "propagate": False}},
}

# In hosted mode only a same-machine TLS reverse proxy may reach Waitress.
import re

HOST = os.getenv("REVISIT_HOST", "")
if HOST:
    if not re.fullmatch(r"[a-z0-9.-]+", HOST) or "." not in HOST:
        raise RuntimeError("Set a DNS hostname without scheme or port")
    ALLOWED_HOSTS = [HOST]
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_NAME = "__Host-rv_session"
    CSRF_COOKIE_NAME = "__Host-rv_csrf"
    SECURE_HSTS_SECONDS = 3600
    if len(os.getenv("REVISIT_INVITE", "")) < 32:
        raise RuntimeError(
            "Hosted signup requires an invitation secret of at least 32 characters"
        )
PUBLIC_HOST = HOST or "127.0.0.1:8731"
