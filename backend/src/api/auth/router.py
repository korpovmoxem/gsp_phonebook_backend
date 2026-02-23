import base64

from fastapi import APIRouter, Request, Response
from fastapi.params import Depends
from fastapi.responses import RedirectResponse

from src.utils.decorators import (
    router_result_formatter
)
from config import settings
from src.models.session import UserSession
from src.dependencies import (
    get_user_session_service,
)

from . import dependencies, schemas
from src.dependencies import UserSessionService


router = APIRouter(
    prefix="/auth",
    tags=['auth'],
)


@router.get(
    "/login",
    summary="OpenID: Создать сессию пользователя",
    description=f"Выполняет редирект для авторизации через SSO, \n"
                f"выполняет редирект обратно по <code>redirect_url</code>, \n"
                f"создает сессию пользователя и устанавливает cookie с <code>session_id</code>\n\n"
                f"Параметры: \n\n"
                "<code>redirect_url</code> - URL в base64 для редиректа на ресурс запрашивающий авторизацию\n\n",
    status_code=307,
)
async def openid_login_route(
        request: Request,
        redirect_url: str,
        user_session_service: UserSessionService = Depends(get_user_session_service)
):
    url = await user_session_service.get_authorization_endpoint(redirect_url)
    return RedirectResponse(url)


# Для локального тестирования авторизации
'''
@router.post(
    "/login",
    summary="OpenID: Создать сессию пользователя",
    description=f"Выполняет авторизацию через логин/пароль, \n"
                f"создает сессию пользователя и устанавливает cookie с <code>session_id</code>\n\n"
                f"Параметры: \n\n"
                f"<code>login</code>: Логин пользователя\n"
                f"<code>password</code>: Пароль пользователя\n",
    status_code=307,
)
async def logopass_login_route(
        request: Request,
        login: str,
        password: str,
        user_session_service: UserSessionService = Depends(get_user_session_service)
):
    if 'X-Real-IP' in request.headers:
        ip_address = request.headers['X-Real-IP']
    else:
        ip_address = None
    session = await user_session_service.create_session_login(
        login=login,
        password=password,
        ip_address=ip_address,
    )
    response = Response()
    response.set_cookie(
        key='session_id',
        value=session.session_id,
        max_age=session.refresh_expires_in,
        secure=False,
        httponly=True,
    )
    return response
'''


@router.get(
    "/callback",
    summary="OpenID: Получить токен доступа",
    description="Получает токен авторизации, авторизуется под ним и устанавливает куки с session_id и httpOnly",
    response_description="Информация о пользователе",
    status_code=200,
    include_in_schema=False,
)
async def openid_callback_route(
        request: Request,
        from_url: str,
        user_session_service: UserSessionService = Depends(get_user_session_service)
):
    authorization_code = request.query_params['code']
    if 'X-Real-IP' in request.headers:
        ip_address = request.headers['X-Real-IP']
    else:
        ip_address = None
    session = await user_session_service.create_session_sso(
        authorization_code=authorization_code,
        redirect_uri=f'{settings.get_backend_url()}auth/callback?from_url={from_url}',
        ip_address=ip_address
    )
    response = RedirectResponse(base64.b64decode(from_url).decode('utf-8'))
    response.set_cookie(
        key='session_id',
        value=session.session_id,
        max_age=session.refresh_expires_in,
        secure=False,
        httponly=True,
    )
    return response


@router.get(
    "/permissions",
    summary="OpenID: Получить права пользователя",
    description="Получить права доступа текущего пользователя\n\n"
                "Требует cookie из <code>/login</code>",
    status_code=200,
)
@router_result_formatter
async def openid_get_user_route(
        request: Request,
        session: UserSession = Depends(dependencies.get_user_session_from_request)
):
    return schemas.GetAuthUserInfoResponse.model_validate(session.access_info, by_name=True)


@router.get(
    "/logout",
    summary="OpenID: Завершение сессии пользователя\n",
    description="Завершает текущую сессию пользователя\n\n"
                "Требует cookie из <code>/login</code>",
)
async def openid_logout_user_route(
        request: Request,
        response: Response,
        session: UserSession = Depends(dependencies.get_user_session_from_request),
        user_session_service: UserSessionService = Depends(get_user_session_service)
):
    await user_session_service.delete_session(session)
    response.delete_cookie(
        key='session_id',
        secure=False,
        httponly=True
    )
    response.status_code = 204
    return response


