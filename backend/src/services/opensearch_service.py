import asyncio
from collections import deque
import logging
import sys

from opensearchpy import AsyncOpenSearch
from opensearchpy.helpers import async_bulk

from config import settings


logger = logging.getLogger('opensearch')
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter(
    fmt="%(levelname)s %(asctime)s [%(name)s] - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
handler.setFormatter(formatter)
logger.addHandler(handler)

LOGS_INDEX = settings.get_opensearch_logs_sender_settings()['logs_index']
LOGS_SENDER_PERIOD = settings.get_opensearch_logs_sender_settings()['logs_sender_period']

logs_queue = deque()
logs_queue_lock = asyncio.Lock()


def create_opensearch_client() -> AsyncOpenSearch:
    client = AsyncOpenSearch(
        **settings.get_opensearch_client_settings(),
        http_compress = True,
        use_ssl = True,
        verify_certs = False,
        ssl_assert_hostname = False,
        ssl_show_warn = False,
)
    return client


async def delete_logs():
    client = create_opensearch_client()
    await client.delete_by_query(
        index=LOGS_INDEX,
        body={
            "query": {
                "match_all": {}
            }
        }
    )
    await client.close()


async def background_logs_sender(opensearch_client: AsyncOpenSearch):
    while True:
        await asyncio.sleep(LOGS_SENDER_PERIOD)

        async with logs_queue_lock:
            logs_to_send = list(logs_queue)
            logs_queue.clear()

        if logs_to_send:
            bulk_actions = [
                {
                    '_index': LOGS_INDEX,
                    '_source': log.model_dump(),
                } for log in logs_to_send
            ]
            success_count, errors = await async_bulk(opensearch_client, bulk_actions)
            logger.info(f"Записано: {success_count}; Ошибки: {errors}")


if __name__ == '__main__':
    asyncio.run(delete_logs())