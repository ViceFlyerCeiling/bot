"""
Модуль уведомлений. Общие функции для отправки сообщений
админам и пользователям.
"""

from modules.notifications.service import notify_admin, notify_user

__all__ = ["notify_admin", "notify_user"]
