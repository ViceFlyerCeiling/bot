"""
Service locator — модули получают зависимости не импортом друг друга,
а через registry. Позволяет избежать циклических зависимостей.
"""

from typing import Any

from core.errors import ModuleError


class Registry:
    def __init__(self):
        self._services: dict[str, Any] = {}

    def register(self, name: str, service: Any) -> None:
        self._services[name] = service

    def get(self, name: str) -> Any:
        if name not in self._services:
            raise ModuleError(f"Service '{name}' not registered")
        return self._services[name]

    def has(self, name: str) -> bool:
        return name in self._services


# Глобальный экземпляр — импортируется везде
registry = Registry()
