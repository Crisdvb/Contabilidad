"""Configuración para desarrollo local."""

from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# Registro de consultas SQL en consola, útil al depurar. Se activa con SQL_LOG=True
# en el .env (apagado por defecto para no llenar la consola de ruido).
if env.bool("SQL_LOG", default=False):
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "handlers": {"console": {"class": "logging.StreamHandler"}},
        "loggers": {
            "django.db.backends": {"handlers": ["console"], "level": "DEBUG"},
        },
    }
