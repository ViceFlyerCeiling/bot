"""
Настройка логирования: JSON/plain формат, ротация файлов,
маскирование чувствительных данных.
"""

import json
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from core.settings import BotSettings


def mask_phone(phone: str) -> str:
    """'+79991234567' → '+7999***4567' для логов."""
    if len(phone) > 6:
        return phone[:4] + "***" + phone[-4:]
    return "***"


def mask_sensitive(data: dict) -> dict:
    """Маскирует телефоны в словаре для безопасного логирования."""
    d = data.copy()
    for key in ("phone", "phone_clean", "phone_raw"):
        if key in d and isinstance(d[key], str):
            d[key] = mask_phone(d[key])
    return d


def setup_logging(settings: BotSettings) -> logging.Logger:
    """Создаёт и настраивает корневой логгер платформы."""
    logger = logging.getLogger("bot_platform")
    logger.setLevel(settings.log_level.upper())

    # Формат
    if settings.log_format == "json":
        formatter = logging.Formatter(
            json.dumps({
                "time": "%(asctime)s",
                "level": "%(levelname)s",
                "name": "%(name)s",
                "message": "%(message)s",
            }),
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    # Console
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    logger.addHandler(console)

    # File (создаём директорию если нет)
    log_dir = os.path.dirname(settings.log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    file_handler = RotatingFileHandler(
        settings.log_file,
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def get_logger(name: str = "bot_platform") -> logging.Logger:
    """Получить дочерний логгер."""
    return logging.getLogger(name)
