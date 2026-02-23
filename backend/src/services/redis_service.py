import logging
import sys
import json

import redis.asyncio as redis

from config import settings
from src.utils.funcs import (
    normalize_cache_key,
)


logger = logging.getLogger('redis')
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter(
    fmt="%(levelname)s %(asctime)s [%(name)s] - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
handler.setFormatter(formatter)
logger.addHandler(handler)


REDIS_CLIENT_SETTINGS = settings.get_redis_client_settings()
REDIS_TIMEOUT = settings.get_redis_timeout()


DEFAULT_REDIS_CLIENT_KWARGS = {
    **REDIS_CLIENT_SETTINGS,
    'socket_connect_timeout': REDIS_TIMEOUT,
    'socket_timeout': REDIS_TIMEOUT,
    'decode_responses': True,
}


DEFAULT_REDIS_URL_KWARGS = {
    'url': settings.get_redis_url(),
    'socket_connect_timeout': REDIS_TIMEOUT,
    'socket_timeout': REDIS_TIMEOUT,
    'decode_responses': True,
}


def create_cache_storage_client() -> redis.Redis:
    # БД кэширования запросов
    return redis.Redis(
    **DEFAULT_REDIS_CLIENT_KWARGS,
    db=0,
)


def create_broker_storage_client() -> redis.Redis:
    return redis.Redis(
        **REDIS_CLIENT_SETTINGS,
        db=1,
    )


def create_session_storage_client() -> redis.Redis:
    return redis.Redis(
    **DEFAULT_REDIS_CLIENT_KWARGS,
    db=2,
)


def create_verification_code_storage_client() -> redis.Redis:
    return redis.Redis(
    **DEFAULT_REDIS_CLIENT_KWARGS,
    db=6,
)


async def listen_broker_cache_channel(broker_client: redis, cache_client: redis):
    pubsub = broker_client.pubsub()
    await pubsub.subscribe('cache')
    async for event in pubsub.listen():

        match event['type']:
            case 'message':

                message = json.loads(event['data'])
                match message['url']:
                    case '/employee/image':

                        match message['action']:
                            case 'delete':
                                search_url_string = f"/employee/image?id={message['id']}&organizationId={message['organizationId']}"
                                async for key in cache_client.scan_iter(match=normalize_cache_key(search_url_string) + '*'):
                                    await cache_client.delete(key)
                                    logger.info(f"Удален кэш по ключу {key}")