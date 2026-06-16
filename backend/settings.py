from pathlib import Path
import os
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from datetime import timedelta
import dj_database_url
from dotenv import load_dotenv

# from rest_framework.permissions import (
#     IsAuthenticatedOrReadOnly,
#     AllowAny,
#     IsAdminUser,
#     DjangoModelPermissions,
#     DjangoModelPermissionsOrAnonReadOnly,
# )

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables
# Use explicit ENVIRONMENT variable to determine the environment
ENVIRONMENT = os.environ.get('ENVIRONMENT', 'development').lower()

if ENVIRONMENT == 'production':
    # Production environment - load .env file
    load_dotenv(os.path.join(BASE_DIR, '.env'))
elif ENVIRONMENT == 'development':
    # Development environment - load .env.local
    load_dotenv(os.path.join(BASE_DIR, '.env.local'))
else:
    # Default to development for safety
    ENVIRONMENT = 'development'
    load_dotenv(os.path.join(BASE_DIR, '.env.local'))

PRODUCTION_DB_ENV_VARS = ('DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_HOST', 'DB_PORT')


def require_env(name):
    value = os.environ.get(name)
    if not value:
        raise ImproperlyConfigured(
            f"{name} environment variable is required when ENVIRONMENT={ENVIRONMENT}"
        )
    return value


if ENVIRONMENT == 'production':
    has_database_url = bool(os.environ.get('DATABASE_URL'))
    has_db_parts = all(os.environ.get(name) for name in PRODUCTION_DB_ENV_VARS)
    if not has_database_url and not has_db_parts:
        raise ImproperlyConfigured(
            "Production requires DATABASE_URL or DB_NAME, DB_USER, DB_PASSWORD, "
            "DB_HOST, and DB_PORT."
        )


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.0/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    if ENVIRONMENT == 'production':
        raise ImproperlyConfigured("SECRET_KEY environment variable is required in production.")
    SECRET_KEY = 'django-insecure-local-development-only-change-me'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get('DEBUG', 'True').lower() == 'true'

# Base domain for tenant subdomains
BASE_DOMAIN = os.environ.get('BASE_DOMAIN', 'posback.shop')
CNAME_TARGET_HOST = os.environ.get('CNAME_TARGET_HOST', 'seahorse-app-jeclw.ondigitalocean.app')

# Frontend domain for creating tenant subdomains (Netlify frontend)
FRONTEND_DOMAIN = os.environ.get('FRONTEND_DOMAIN', 'almohasseb.com')
CNAME_TARGET_FRONTEND = os.environ.get('CNAME_TARGET_FRONTEND', 'dolphin-app-s2xzj.ondigitalocean.app')

# Update ALLOWED_HOSTS to include your domain
if ENVIRONMENT == 'production':
    ALLOWED_HOSTS = ['*'
        # 'detalls-sa.com',
        # '*.detalls-sa.com',  # Wildcard for subdomains
        # 'pos-backend-mujwh.ondigitalocean.app',  # Keep original for fallback
    ]
    ALLOWED_HOSTS.extend(os.environ.get('ALLOWED_HOSTS', '').split(',') if os.environ.get('ALLOWED_HOSTS') else [])
else:
    ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', '').split(',') if os.environ.get('ALLOWED_HOSTS') else []

# Application definition
TENANT_APPS =[
    'app',
    'sales',
    'kitchen',
    'tenantusers',
    'customer',
    'delivery',
    'manager',

]
SHARED_APPS = [
    'django_tenants',
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    'corsheaders',
    'rest_framework',
    "rest_framework_simplejwt",
    "tenants.apps.TenantsConfig", 
    "custom_auth"
]
INSTALLED_APPS = list(SHARED_APPS + TENANT_APPS) 

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    )
}


AUTHENTICATION_BACKENDS = [
    'tenantusers.authentication.TenantActiveBackend',  # our custom backend
    'django.contrib.auth.backends.ModelBackend',  # default fallback
]

MIDDLEWARE = [
    'tenants.middleware.DebugTenantMiddleware',  # Use debug middleware
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "backend.urls_ten"
PUBLIC_SCHEMA_URLCONF = "backend.urls"
SHOW_PUPLIC_IF_NO_TENANT_FOUND = True


# CORS configuration based on environment
if ENVIRONMENT == 'production':
    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Allow all origins for any frontend to use your app
    CORS_ALLOW_ALL_ORIGINS = True
    # CORS_ALLOWED_ORIGINS = []  # Not needed when ALLOW_ALL_ORIGINS is True
    # CSRF trusted origins for production
    CSRF_TRUSTED_ORIGINS = os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',') 
else:
    CORS_ALLOWED_ORIGINS = [
    'http://localhost:5173',
    'http://127.0.0.1:8000',
    'http://127.0.0.1:5173',
    'https://posback.shop',
    'https://*.posback.shop',
    'https://seahorse-app-jeclw.ondigitalocean.app',
    'https://*.seahorse-app-jeclw.ondigitalocean.app',
    'https://almohasseb.com',
    'https://*.almohasseb.com',
    'https://almohasseb.com',
]
    CORS_ALLOW_ALL_ORIGINS = True
    # CSRF trusted origins for development
    CSRF_TRUSTED_ORIGINS = [
    'http://localhost:5173',
    'http://127.0.0.1:8000',
    'http://127.0.0.1:5173',
    'https://posback.shop',
    'https://*.posback.shop',
    'https://seahorse-app-jeclw.ondigitalocean.app',
    'https://*.seahorse-app-jeclw.ondigitalocean.app',
    'https://almohasseb.com',
    'https://*.almohasseb.com',
    'https://almohasseb.com',
    ]

# Additional CORS settings to completely remove restrictions
CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
]

CORS_ALLOW_CREDENTIALS = True
CORS_PREFLIGHT_MAX_AGE = 86400  # 24 hours

# CORS_ORIGIN_WHITELIST = [
#     'http://localhost:5173',
#     'http://127.0.0.1:8000',
#     'http://127.0.0.1:5173',
   
# ]
CORS_ALLOW_METHODS = (
    "DELETE",
    "GET",
    "OPTIONS",
    "PATCH",
    "POST",
    "PUT",
)
CSRF_USE_SESSIONS = False

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(BASE_DIR, "templates")],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "backend.wsgi.application"


# Database
# https://docs.djangoproject.com/en/5.0/ref/settings/#databases
# Database configuration - prioritize DATABASE_URL if available (Heroku, etc.)
if os.environ.get('DATABASE_URL'):
    # Parse DATABASE_URL (Heroku, DigitalOcean, etc.)
    db_from_env = dj_database_url.config(
        default=os.environ.get('DATABASE_URL'),
        conn_max_age=0,
        conn_health_checks=True,
    )
    # Ensure we're using django_tenants backend
    db_from_env['ENGINE'] = 'django_tenants.postgresql_backend'
    DATABASES = {
        'default': db_from_env
    }
elif ENVIRONMENT == 'production':
    DATABASES = {
        'default': {
            'ENGINE': 'django_tenants.postgresql_backend',
            'NAME': require_env('DB_NAME'),
            'USER': require_env('DB_USER'),
            'PASSWORD': require_env('DB_PASSWORD'),
            'HOST': require_env('DB_HOST'),
            'PORT': require_env('DB_PORT'),
            'OPTIONS': {
                'sslmode': os.environ.get('DB_SSLMODE', 'require'),
            },
            'CONN_MAX_AGE': 0, 
        }
    }
else:
    # Development database configuration
    DATABASES = {
        'default': {
            'ENGINE': 'django_tenants.postgresql_backend',
            'NAME': os.environ.get('DB_NAME', 'pos'),
            'USER': os.environ.get('DB_USER', 'postgres'),
            'PASSWORD': os.environ.get('DB_PASSWORD', '123'),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }


AUTH_USER_MODEL = "custom_auth.SaasUser"

# Password validation
# https://docs.djangoproject.com/en/5.0/ref/settings/#auth-password-validators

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


# Internationalization
# https://docs.djangoproject.com/en/5.0/topics/i18n/

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_L10N = True
USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.0/howto/static-files/

STATIC_URL = os.environ.get('STATIC_URL', 'static/')
# STATIC_ROOT = os.path.join(BASE_DIR, "static")

# Directory where collected static files will be placed for deployment
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")

# WhiteNoise configuration for production
if ENVIRONMENT == 'production':
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'


# Default primary key field type
# https://docs.djangoproject.com/en/5.0/ref/settings/#default-auto-field

MEDIA_ROOT = os.path.join(BASE_DIR, "media")
MEDIA_URL = os.environ.get('MEDIA_URL', "/media/")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(seconds=1200),
    "REFRESH_TOKEN_LIFETIME": timedelta(days = 1 ),
    "ROTATE_REFRESH_TOKENS": False,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": settings.SECRET_KEY,
    "VERIFYING_KEY": "",
    "AUDIENCE": None,
    "ISSUER": None,
    "JSON_ENCODER": None,
    "JWK_URL": None,
    "LEEWAY": 0,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "AUTH_HEADER_NAME": "HTTP_AUTHORIZATION",
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "USER_AUTHENTICATION_RULE": "rest_framework_simplejwt.authentication.default_user_authentication_rule",
    "AUTH_TOKEN_CLASSES": ("rest_framework_simplejwt.tokens.AccessToken",),
    "TOKEN_TYPE_CLAIM": "token_type",
    "TOKEN_USER_CLASS": "rest_framework_simplejwt.models.TokenUser",
    "JTI_CLAIM": "jti",
    "SLIDING_TOKEN_REFRESH_EXP_CLAIM": "refresh_exp",
    "SLIDING_TOKEN_LIFETIME": timedelta(days=5),
    "SLIDING_TOKEN_REFRESH_LIFETIME": timedelta(days=15),
    "TOKEN_OBTAIN_SERIALIZER": "rest_framework_simplejwt.serializers.TokenObtainPairSerializer",
    "TOKEN_REFRESH_SERIALIZER": "rest_framework_simplejwt.serializers.TokenRefreshSerializer",
    "TOKEN_VERIFY_SERIALIZER": "rest_framework_simplejwt.serializers.TokenVerifySerializer",
    "TOKEN_BLACKLIST_SERIALIZER": "rest_framework_simplejwt.serializers.TokenBlacklistSerializer",
    "SLIDING_TOKEN_OBTAIN_SERIALIZER": "rest_framework_simplejwt.serializers.TokenObtainSlidingSerializer",
    "SLIDING_TOKEN_REFRESH_SERIALIZER": "rest_framework_simplejwt.serializers.TokenRefreshSlidingSerializer",
}
PASSWORD_RESET_TIMEOUT = 900  # 900 sec = 15 min

DATABASE_ROUTERS = (
    'django_tenants.routers.TenantSyncRouter',
)

TENANT_MODEL = 'tenants.Tenant'
TENANT_DOMAIN_MODEL = 'tenants.Domain'

DEFAULT_FILE_STORAGE = 'django.core.files.storage.FileSystemStorage'

# Database connection settings for django-tenants
DATABASE_CONNECTION_POOL_SIZE = 20
DATABASE_CONNECTION_MAX_AGE = 0
