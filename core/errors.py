"""
Иерархия ошибок платформы.
Все исключения наследуются от BotError для единообразного перехвата.
"""


class BotError(Exception):
    """Базовый класс. Все ошибки платформы наследуются от него."""


class ConfigError(BotError):
    """Неверный конфиг или .env."""


class DatabaseError(BotError):
    """Ошибка работы с БД."""


class WebhookError(BotError):
    """Не удалось отправить вебхук после всех ретраев."""


class ModuleError(BotError):
    """Ошибка инициализации модуля."""


class ValidationError(BotError):
    """Невалидный ввод пользователя."""
