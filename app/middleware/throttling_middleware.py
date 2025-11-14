from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message
from cachetools import TTLCache
from app.config import settings

user_cache = TTLCache(maxsize=10_000, ttl=60)

RATE_LIMIT = 30


class ThrottlingMiddleware(BaseMiddleware):

    async def __call__(
            self,
            handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
            event: Message,
            data: Dict[str, Any]
    ) -> Any:

        user_id = event.from_user.id

        if user_id in settings.admin_ids_set:
            return await handler(event, data)

        count = user_cache.get(user_id, 0)

        if count >= RATE_LIMIT:
            return

        user_cache[user_id] = count + 1

        return await handler(event, data)
