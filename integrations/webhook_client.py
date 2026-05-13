"""
Универсальный HTTP sender с retry, exponential backoff и jitter.
"""

import os

import aiohttp
import asyncio

from core.logging_setup import get_logger

logger = get_logger(__name__)


class WebhookClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        max_retries: int = 3,
        base_backoff: float = 1.0,
    ):
        self.session = session
        self.max_retries = max_retries
        self.base_backoff = base_backoff

    async def post_with_retry(self, url: str, payload: dict) -> bool:
        """
        POST payload на url.
        При ошибке — exponential backoff с jitter.
        Возвращает True если успешно, False после всех ретраев.
        Не бросает исключений наружу.
        """
        if not url:
            return True  # Нет URL — считаем успехом (интеграция не настроена)

        last_exc = None
        for attempt in range(self.max_retries):
            try:
                async with self.session.post(
                    url,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.ok:
                        return True
                    logger.error(
                        f"Webhook {url} returned {resp.status}: {await resp.text()}"
                    )
                    # Rate limit — уважаем Retry-After
                    if resp.status == 429:
                        retry_after = resp.headers.get("Retry-After")
                        if retry_after and retry_after.isdigit():
                            delay = int(retry_after)
                        else:
                            delay = self._calc_backoff(attempt)
                        logger.info(f"Rate limited, sleeping {delay}s")
                        await asyncio.sleep(delay)
                        continue
                    # 4xx (кроме 429) — не повторяем
                    if 400 <= resp.status < 500:
                        return False
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                last_exc = e
                logger.error(f"Attempt {attempt + 1} failed for {url}: {e}")
            except Exception as e:
                logger.exception(f"Unexpected error on {url}")
                last_exc = e

            delay = self._calc_backoff(attempt)
            await asyncio.sleep(delay)

        if last_exc:
            logger.error(f"All retries exhausted for {url}: {last_exc}")
        return False

    def _calc_backoff(self, attempt: int) -> float:
        """Exponential backoff с jitter."""
        jitter = os.urandom(1)[0] / 256  # 0..1
        return self.base_backoff * (2 ** attempt) + jitter


async def send_webhook(
    session: aiohttp.ClientSession,
    url: str,
    payload: dict,
    retries: int = 3,
    backoff_base: float = 1.0,
) -> bool:
    """Функциональный интерфейс для одноразовых вызовов."""
    client = WebhookClient(session, max_retries=retries, base_backoff=backoff_base)
    return await client.post_with_retry(url, payload)
