from functools import wraps
from typing import Callable
from time import perf_counter
import logging
import sys
import json
import base64
import asyncio

from fastapi import Request, HTTPException

from src.utils.localcache import (
    set_local_cache,
    get_local_cache,
)
from src.utils.funcs import (
    normalize_cache_key,
    get_next_day_expire_date_unix,
)
from src.dependencies import get_redis_cache_client


logger = logging.getLogger('routes')
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter(
    fmt="%(levelname)s %(asctime)s [%(name)s] - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
handler.setFormatter(formatter)
logger.addHandler(handler)



def router_result_formatter(func: Callable):
    """
    Декоратор для форматирования ответа роута в вид
    {result: <response-data>}
    """
    @wraps(func)
    async def wrapper(*args, **kwargs) -> dict:
        result = await func(*args, **kwargs)
        return {'result': result}
    return wrapper


# Словарь для хранения блокировок
cache_getter_locks = dict()

def router_result_caching(model):
    """
    Декоратор для получения кэшированного ответа роута и для его записи
    Прослойка между оригинальной функцией и декоратором router_result_formatter
    :param model: Pydantic модель ответа роута
    """
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(request: Request, *args, **kwargs):
            redis_cache_client = get_redis_cache_client(request)
            if request.method != "GET":
                raise HTTPException(
                    status_code=405,
                    detail="Метод не разрешён: кэширование доступно только для GET-запросов"
                )

            start_time = perf_counter()
            logger_text = str()

            # Хранение и запись кэша по ключу соответствующему url роута
            cache_key = request.url.path + '?' + str(request.query_params)
            cache_key = normalize_cache_key(cache_key)
            if cache_key not in cache_getter_locks:
                cache_getter_locks[cache_key] = asyncio.Event()
                cache_getter_locks[cache_key].set()

            # Ожидание на случай если происходит выгрузка данных в Redis
            await cache_getter_locks[cache_key].wait()

            try:
                result = await redis_cache_client.get(cache_key)
                logger_text = f"Взят из Redis: {cache_key}"
            except Exception as e:
                logger.error(f"Ошибка получения кэша из Redis: <{e}>")
                result = await get_local_cache(cache_key)
                if result:
                    logger_text = f"Взят из local_cache: {cache_key}"


            if result:
                # Форматирование результата к единому формату
                result = {'result': json.loads(result)}
                if isinstance(result, list):
                    result = [model.model_validate(item, by_name=True) for item in result]
                else:
                    result = model(**result)

            else:
                # Блокировка для предотвращения одновременной записи кэша
                cache_getter_locks[cache_key].clear()

                result = await func(request, *args, **kwargs)
                # Берем только данные без ключа 'result'
                result_data = result['result']
                if isinstance(result_data, str):
                    json_data = json.dumps(result_data)
                elif isinstance(result_data, list):
                    json_data = json.dumps([item.model_dump() for item in result_data])
                elif result_data is None or isinstance(result_data, str):
                    json_data = json.dumps(result_data)
                else:
                    json_data = json.dumps(result_data.model_dump())

                cache_tasks = await asyncio.gather(
                    redis_cache_client.set(
                        cache_key,
                        json_data,
                        ex=get_next_day_expire_date_unix(),
                    ),
                    set_local_cache(
                        cache_key,
                        json_data,
                        expire=get_next_day_expire_date_unix()
                    ),
                    return_exceptions=True,
                )

                for task in cache_tasks:
                    if isinstance(task, Exception):
                        print(task)

                if not list(filter(lambda task: isinstance(task, Exception), cache_tasks)):
                    logger_text = f"Кэш записан {cache_key}"

            # Разблокировка ожидания
            cache_getter_locks[cache_key].set()

            if logger_text:
                duration = perf_counter() - start_time
                logger.info(f"{logger_text} - {duration:.4f} сек.")
            return result

        return wrapper
    return decorator


def urllib3_http_response_to_base64(func):
    async def wrapper(*args, **kwargs):
        result = await func(*args, **kwargs)
        if 'read' in dir(result):
            result = base64.b64encode(result.read()).decode('utf-8')
        elif isinstance(result, dict):
            for key, value in result.items():
                if 'read' in dir(value):
                    result[key] = base64.b64encode(value.read()).decode('utf-8')
        return result
    return wrapper


def format_exceptions_to_none_result(func):
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            return None
    return wrapper
