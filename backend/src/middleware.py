from typing import Callable
import logging
import sys
import json
import os

from fastapi import Request

from src.services.opensearch_service import logs_queue, logs_queue_lock
from src.models.log import OpenSearchLog


IGNORE_REFRESH_SESSION_ENDPOINTS = [
    '/auth/logout'
]
IGNORE_LOGS_ENDPOINTS = [
    '/metrics',
]


logger = logging.getLogger('middleware')
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter(
    fmt="%(message)s",
)
handler.setFormatter(formatter)
logger.addHandler(handler)


async def session_middleware(
        request: Request,
        call_next: Callable,
):
    session_id = request.cookies.get('session_id')
    if session_id:
        if 'X-Real-IP' in request.headers:
            ip_address = request.headers['X-Real-IP']
        else:
            ip_address = None
        user_session_service = request.app.state.user_session_service
        session = await user_session_service.get_session(session_id, ip_address)
        session = await user_session_service.refresh_session(session)

    response = await call_next(request)
    if session_id and request.scope['path'] not in IGNORE_REFRESH_SESSION_ENDPOINTS:
        response.set_cookie(
            key='session_id',
            value=session.session_id,
            max_age=session.refresh_expires_in,
            secure=False,
            httponly=True,
        )
    return response


async def opensearch_logs_middleware(
        request: Request,
        call_next: Callable,
):
    # Пропуск логирования при тестах
    if os.getenv('TESTING', 'False') == 'True':
        return await call_next(request)

    method = request.method
    query_params = dict(request.query_params)
    endpoint = request.scope['path']
    base_url = str(request.base_url.hostname)

    try:
        if request.method != 'GET':
            body_params = await request.json()
        else:
            body_params = dict()
    except:
        body_params = dict()

    if 'X-Real-IP' in request.headers:
        ip_address = request.headers['X-Real-IP']
    else:
        ip_address = None

    session_id = request.cookies.get('session_id')
    if session_id:
        user_session_service = request.app.state.user_session_service
        session = await user_session_service.get_session(session_id, ip_address)
        session_user = session.access_info['email']
    else:
        session_user = None

    response = await call_next(request)

    response_code = response.status_code

    if request.scope['path'] not in IGNORE_LOGS_ENDPOINTS:
        log_object = OpenSearchLog(
            http_method=method,
            response_code=response_code,
            base_url=base_url,
            endpoint=endpoint,
            query_params=query_params,
            body_params=body_params,
            session_user=session_user,
            ip_address=ip_address,
        )

        # Не используется при нескольких workers
        # см. /services/opensearch_service/background_logs_sender
        #     /middleware/opensearch_logs_middleware
        '''
        async with logs_queue_lock:
            logs_queue.append(log_object)
        '''

        logger.info(json.dumps({'message': log_object.model_dump()}))

    return response
