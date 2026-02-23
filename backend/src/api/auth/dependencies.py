from fastapi import Request, Depends

from src.utils.exceptions import (
    AuthSessionIdMissing,
    AuthSessionRequiredRole,
)
from src.models.session import UserSession
from src.dependencies import get_user_session_service, UserSessionService


async def get_user_session_from_request(
        request: Request,
        user_session_service: UserSessionService = Depends(get_user_session_service),
) -> UserSession:
    session_id = request.cookies.get('session_id')
    if not session_id:
        raise AuthSessionIdMissing
    if 'X-Real-IP' in request.headers:
        ip_address = request.headers['X-Real-IP']
    else:
        ip_address = None
    return await user_session_service.get_session(session_id, ip_address)


def require_user_roles(allowed_roles: list[str]):
    def _role_checker(session: UserSession = Depends(get_user_session_from_request) ):
        if not set(allowed_roles) & set(session.access_info['realm_access']['roles']):
            raise AuthSessionRequiredRole
        return session
    return _role_checker