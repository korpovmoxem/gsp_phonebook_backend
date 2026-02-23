import asyncio
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse, parse_qs, urlencode


async def run_async(func, *args):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, func, *args)


def get_next_dat_expire_date_timedelta():
    #print('call get_next_dat_expire_date_timedelta')
    #return datetime.now() + timedelta(seconds=10)
    next_day = datetime.now() + timedelta(days=1)
    expire_date = datetime(next_day.year, next_day.month, next_day.day, hour=4)
    return expire_date - datetime.now()


def get_next_day_expire_date_unix() -> int:
    """
    Возвращает разницу в секундах между датой удаления и текущей датой
    """
    #print('call get_next_day_expire_date_unix')
    #return datetime.now() + timedelta(seconds=10)
    next_day = datetime.now() + timedelta(days=1)
    expire_date = datetime(next_day.year, next_day.month, next_day.day, hour=4)
    return int(expire_date.timestamp() - datetime.now().timestamp())


def get_verification_code_time_expire() -> int:
    """
    См. get_next_day_expire_date_unix()
    """
    expire_date = datetime.now() + timedelta(minutes=20)
    return int(expire_date.timestamp() - datetime.now().timestamp())


def normalize_cache_key(url: str) -> str:
    """
    Нормализует URL, сортируя параметры запроса по имени.
    Пример:
        "/employee/image?organizationId=456&id=123"
        → "/employee/image?id=123&organizationId=456"
    """
    parsed = urlparse(url)
    query_dict = parse_qs(parsed.query, keep_blank_values=True)
    sorted_query = urlencode(
        sorted((k, v) for k, vs in query_dict.items() for v in vs),
        doseq=True
    )
    normalized = parsed._replace(query=sorted_query).geturl()
    return normalized


def change_objects_order(objects: list, sorted_objects: list) -> list:
    """
    Меняет атрибут объектов Order в зависимости от индекса ID объекта в sorted_objects.
    Если в списке присутствует несколько одинаковых ID с разными Order,
    то объекту будет присвоен первый Order по индексу.
    TODO: райзить ошибку или это фича
    """
    for obj in objects:
        obj.Order = sorted_objects.index(obj.ID) + 1    # Чтоб 0 не было для красоты
    return objects


def replace_quotes(value: str):
    new_value = str()
    quotes = list()
    for symbol in value:
        if symbol == '"':
            if not quotes or quotes[-1] == '»':
                symbol = '«'
            else:
                symbol = '»'
            quotes.append(symbol)
        new_value += symbol
    return new_value


def str_value_to_int(value: str):
    if isinstance(value, int):
        value = str(value)
    return value


def empty_value_to_none(value: str | None):
    if not value and value is not None:
        return None
    return value
