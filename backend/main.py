from contextlib import asynccontextmanager
import asyncio
from typing import Callable

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator.metrics import Info, default
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter
import uvicorn

from src.api.auth.router import router as auth_router
from src.api.organization.router import router as organization_router
from src.api.employee.router import router as employee_router
from src.api.external.router import router as external_router
from src.api.cache.router import router as cache_router
from src.api.holiday.router import router as holiday_router
from src.api.changelog.router import router as changelog_router
from src.api.file.router import router as file_router
from src.api.user.router import router as user_router
from src.utils.exceptions import AppCustomError
from src.utils.localdata import generate_local_data
from src.services import redis_service
from src.services import keycloak_service
from src.services import opensearch_service
from src.dependencies import UserSessionService
from src.middleware import session_middleware, opensearch_logs_middleware

from config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis_cache_client = redis_service.create_cache_storage_client()
    app.state.redis_broker_client = redis_service.create_broker_storage_client()
    app.state.redis_session_client = redis_service.create_session_storage_client()
    app.state.redis_verification_codes_client = redis_service.create_verification_code_storage_client()
    app.state.keycloak_openid_client = keycloak_service.create_keycloak_openid_client()
    app.state.opensearch_client = opensearch_service.create_opensearch_client()
    app.state.user_session_service = UserSessionService(
        app.state.keycloak_openid_client,
        app.state.redis_session_client,
    )

    if 'localhost' in settings.DB_HOST:
        await generate_local_data()

    # TODO: вынести в отдельное приложение для работы на одном worker
    redis_pubsub_task = asyncio.create_task(
        redis_service.listen_broker_cache_channel(
            redis_service.create_broker_storage_client(),
            redis_service.create_cache_storage_client(),
        )
    )

    # Не используется при нескольких workers
    # см. /services/opensearch_service/background_logs_sender
    #     /middleware/opensearch_logs_middleware
    '''
    asyncio.create_task(
        opensearch_service.background_logs_sender(
            app.state.opensearch_client,
        )
    )
    '''

    try:
        yield
    finally:
        await app.state.redis_cache_client.close()
        await app.state.redis_broker_client.close()
        await app.state.redis_session_client.close()
        await app.state.redis_verification_codes_client.close()
        await app.state.opensearch_client.close()
        redis_pubsub_task.cancel()


app = FastAPI(
    title = "Телефонный справочник ГСП",
    lifespan=lifespan,
    version="1.0.0"
)


app.include_router(auth_router)
app.include_router(user_router)
app.include_router(organization_router)
app.include_router(employee_router)
app.include_router(external_router)
app.include_router(cache_router)
app.include_router(holiday_router)
app.include_router(changelog_router)
app.include_router(file_router)


origins = [
    '*',
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)
app.middleware('http')(session_middleware)
app.middleware('http')(opensearch_logs_middleware)


@app.exception_handler(AppCustomError)
async def handle_app_error(request: Request, exc: AppCustomError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail or str(exc)},
        headers=exc.headers
    )


def http_request_ip_address_total() -> Callable[[Info], None]:
    METRIC = Counter(
        "http_request_ip_address_total",
        "Количество IP-адресов с которых были отправлены запросы",
        labelnames=("address",)
    )

    def instrumentation(info: Info) -> None:
        forwarded = info.request.headers.get("X-Forwarded-For")
        real_ip = info.request.headers.get("X-Real-IP")
        if forwarded:
            ip_address = forwarded.split(",")[0].strip()

        elif real_ip:
            ip_address = real_ip

        else:
            client_info = info.request.client
            ip_address = client_info.host

        METRIC.labels(address=ip_address).inc()

    return instrumentation


instrumentator = Instrumentator()
instrumentator.add(default())
instrumentator.add(http_request_ip_address_total())
instrumentator.instrument(app)
instrumentator.expose(app, include_in_schema=False)


if __name__ == '__main__':
    uvicorn.run(
        app,
        host='0.0.0.0',
        port=8001,
    )