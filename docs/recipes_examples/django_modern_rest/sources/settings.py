from dataclasses import asdict

from .config import AppConfig

config = AppConfig()

SECRET_KEY = config.secret_key.get_secret_value()
DEBUG = config.debug
SERVICE_NAME = config.service_name
ALLOWED_HOSTS = config.allowed_hosts
USE_TZ = config.use_tz

SESSION_COOKIE_SECURE = config.secure_cookies
CSRF_COOKIE_SECURE = config.secure_cookies

INSTALLED_APPS = ["django.contrib.contenttypes"]
DATABASES = {"default": config.database.options}
DMR_SETTINGS = asdict(config.dmr)
ROOT_URLCONF = "sources.urls"
