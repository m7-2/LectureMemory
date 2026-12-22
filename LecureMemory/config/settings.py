import os
import dj_database_url

from pathlib import Path
from dotenv import load_dotenv


# Base Directory

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# Railway Configuration

IS_RAILWAY = bool(os.getenv("RAILWAY_ENVIRONMENT_ID"))

DATA_DIR = Path("/data") if IS_RAILWAY else BASE_DIR


# Artificial Intelligence API Keys

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")


# Security Configuration

if IS_RAILWAY:
    SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
else:
    SECRET_KEY = os.getenv(
        "DJANGO_SECRET_KEY",
        "django-insecure-local-development-only"
    )

DEBUG = not IS_RAILWAY

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
]

CSRF_TRUSTED_ORIGINS = []

RAILWAY_DOMAIN = os.getenv("RAILWAY_PUBLIC_DOMAIN")

if RAILWAY_DOMAIN:
    ALLOWED_HOSTS.append(RAILWAY_DOMAIN)
    CSRF_TRUSTED_ORIGINS.append(
        f"https://{RAILWAY_DOMAIN}"
    )

if IS_RAILWAY:
    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https"
    )
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True


# Application Definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'accounts',
    'subjects',
    'lectures',
    'processing',
    'main',
    'quizzes',
    'term_match',
]


# Middleware

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


# URL Configuration

ROOT_URLCONF = 'config.urls'


# Templates

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.user_permissions',
                'main.context_processors.lecture_search_suggestions',
            ],
        },
    },
]


# WSGI Application

WSGI_APPLICATION = 'config.wsgi.application'


# Database Configuration

if IS_RAILWAY:

    DATABASES = {

        # Production PostgreSQL Database

        'default': dj_database_url.parse(
            os.environ["DATABASE_URL"],
            conn_max_age=60,
            conn_health_checks=True,
        ),

        # Original SQLite Database for Demo Data

        'demo_source': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        },

    }

else:

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# Password Validation

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# Static Files

STATIC_URL = '/static/'

STATIC_ROOT = BASE_DIR / 'staticfiles'


# Media Files

MEDIA_URL = '/media/'

MEDIA_ROOT = DATA_DIR / 'media'

# Cloud Storage Configuration

USE_S3_STORAGE = (
    IS_RAILWAY
    and os.getenv("USE_S3_STORAGE", "0") == "1"
)

S3_STORAGE_OPTIONS = {
    "bucket_name": os.getenv("S3_BUCKET_NAME"),
    "access_key": os.getenv("S3_ACCESS_KEY_ID"),
    "secret_key": os.getenv("S3_SECRET_ACCESS_KEY"),
    "endpoint_url": os.getenv("S3_ENDPOINT_URL"),
    "region_name": os.getenv("S3_REGION", "auto"),
    "addressing_style": "virtual",
    "signature_version": "s3v4",
    "default_acl": None,
    "file_overwrite": False,
    "querystring_auth": True,
    "max_memory_size": 8 * 1024 * 1024,
}


STORAGES = {

    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },

    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },

}


if USE_S3_STORAGE:

    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": S3_STORAGE_OPTIONS,
    }
# Email Configuration

SMTP_EMAIL = os.getenv("SMTP_EMAIL", "")

SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD", "")

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": "smtp.gmail.com",
            "port": 587,
            "use_tls": True,
            "username": SMTP_EMAIL,
            "password": SMTP_APP_PASSWORD,
            "timeout": 30,
        },
    },
}

DEFAULT_FROM_EMAIL = f"LectureMemory <{SMTP_EMAIL}>"


# Password Reset

PASSWORD_RESET_TIMEOUT = 1800


# Authentication Redirects

LOGIN_URL = 'accounts:login'

LOGIN_REDIRECT_URL = 'accounts:profile'

LOGOUT_REDIRECT_URL = 'accounts:login'