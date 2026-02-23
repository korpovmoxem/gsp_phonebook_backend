from fastapi import APIRouter, Request, Depends

import redis.asyncio as redis

from src.api.auth.dependencies import require_user_roles
from src.models.session import UserSession
from src.utils.localcache import local_cache
from src.dependencies import (
    get_redis_verification_codes_client,
    get_redis_session_client,
    get_redis_cache_client,
)


router = APIRouter(
    prefix="/cache",
    tags=['cache']
)


@router.get(
    "/auth",
    summary="Получить информацию о сессии",
    description=(
            "Отладочный метод: "
            "Получить запись о сессии пользователя по <code>session_id</code>\n\n"
            "Требует cookie из <code>/auth/login</code>"
    ),
    response_description="Информация о сессии",
    status_code=200,
)
async def get_user_session_route(
        request: Request,
        session_id: str,
        redis_session_client: redis.Redis = Depends(get_redis_session_client),
        user_session: UserSession = Depends(require_user_roles(['phonebook_admin']))
):
    return await redis_session_client.get(session_id)


@router.get(
    "/delete",
    summary="Очистить кэш",
    description=(
            "Отладочный метод: "
            "Удаляет кэш (локальный и redis) по ключу <code>key</code> или все записи в БД если ключ не указан\n\n"
            "Требует cookie из <code>/auth/login</code>"
    ),
    response_description="Данные кэша удалены",
    status_code=200
)
async def delete_cache(
        request: Request,
        key: str | None = None,
        redis_cache_client: redis.Redis = Depends(get_redis_cache_client),
        user_session: UserSession = Depends(require_user_roles(['phonebook_admin']))
):
    if key is None:
        local_cache.clear()
        await redis_cache_client.flushdb()
    else:
        local_cache.clear(key)
        await redis_cache_client.delete(key)
    return f'Данные кэша удалены {key}'


@router.get(
    '/code',
    summary="Получить код верификации",
    description=(
            "Отладочный метод: "
            "Получает код верификации, отправленный пользователю на почту\n\n"
            "Требует cookie из <code>/auth/login</code>"
    ),
    response_description="Код верификации",
    status_code=200,
)
async def get_code(
        request: Request,
        email: str,
        redis_verification_codes_client: redis.Redis = Depends(get_redis_verification_codes_client),
        user_session: UserSession = Depends(require_user_roles(['phonebook_admin']))
):
    return await redis_verification_codes_client.get(email)


@router.get(
    "/code/delete",
    summary="Удалить код верификации",
    description=(
            "Отладочный метод: "
            "Удаляет код верификации, отправленный пользователю на почту\n\n"
            "Требует cookie из <code>/auth/login</code>"
    ),
    response_description="Код верификации {email} удален",
    status_code=200,
)
async def delete_code(
        request: Request,
        email: str,
        redis_verification_codes: redis.Redis = Depends(get_redis_cache_client),
        user_session: UserSession = Depends(require_user_roles(['phonebook_admin']))
):
    await redis_verification_codes.delete(email)
    return f'Код верификации {email} удален'