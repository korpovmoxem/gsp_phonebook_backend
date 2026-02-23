import json
from datetime import datetime, timezone
import asyncio
import base64
from urllib.parse import urlparse

from fastapi import Request
import redis.asyncio as redis
from keycloak import KeycloakOpenID
from keycloak import exceptions as keycloak_exceptions
from sqlalchemy.ext.asyncio import AsyncSession
from opensearchpy import AsyncOpenSearch

from src.database import async_session_maker
from config import settings
from src.models.session import UserSession
from src.utils import exceptions as app_exceptions


class UserSessionService:
    def __init__(
            self,
            keycloak_client: KeycloakOpenID,
            session_storage: redis.Redis,
    ):
        self._keycloak_client = keycloak_client
        self._session_storage = session_storage


    async def get_authorization_endpoint(self, from_url: str) -> str:
        decoded_from_url = base64.b64decode(from_url).decode('utf-8')
        host = urlparse(decoded_from_url)

        if host.hostname not in settings.get_allowed_redirect_hosts():
            raise app_exceptions.AuthNotAllowedRedirectHost

        keycloak_methods = await self._keycloak_client.a_well_known()
        return (
            f"{keycloak_methods['authorization_endpoint']}?"
            f"client_id={settings.get_keycloak_client_settings()['client_id']}&"
            f"redirect_uri={settings.get_backend_url()}auth/callback?from_url={from_url}&"
            f"response_type=code&"
            f"scope=openid"
        )


    async def create_session_sso(self, authorization_code: str, redirect_uri: str, ip_address: str) -> UserSession:
        try:
            token = await self._keycloak_client.a_token(
                grant_type='authorization_code',
                code=authorization_code,
                redirect_uri=redirect_uri,
            )
        except keycloak_exceptions.KeycloakAuthenticationError:
            raise app_exceptions.AuthSessionSSOError

        access_info = self._keycloak_client.decode_token(token['access_token'], validate=True)
        session = UserSession(
            access_info=access_info,
            refresh_token=token['refresh_token'],
            expires_in=token['expires_in'],
            refresh_expires_in=token['refresh_expires_in'],
            ip_address=ip_address,
        )
        await self._session_storage.set(
            session.session_id,
            json.dumps(session.model_dump()),
            ex=session.refresh_expires_in
        )
        return session


    async def create_session_login(self, login: str, password: str, ip_address: str) -> UserSession:
        try:
            token = await self._keycloak_client.a_token(login, password)
        except keycloak_exceptions.KeycloakAuthenticationError:
            raise app_exceptions.AuthSessionInvalidCredentials

        access_info = self._keycloak_client.decode_token(token['access_token'], validate=True)
        session = UserSession(
            access_info=access_info,
            refresh_token=token['refresh_token'],
            expires_in=token['expires_in'],
            refresh_expires_in=token['refresh_expires_in'],
            ip_address=ip_address,
        )
        await self._session_storage.set(
            session.session_id,
            json.dumps(session.model_dump()),
            ex=session.refresh_expires_in
        )
        return session


    async def refresh_session(self, session: UserSession) -> UserSession:
        if session.access_info['exp'] >= datetime.now(timezone.utc).timestamp():
            return session

        token = await self._keycloak_client.a_refresh_token(session.refresh_token)
        access_info = self._keycloak_client.decode_token(token['access_token'], validate=True)
        refreshed_session = UserSession(
            access_info=access_info,
            refresh_token=token['refresh_token'],
            expires_in=token['expires_in'],
            refresh_expires_in=token['refresh_expires_in'],
            session_id=session.session_id,
            ip_address=session.ip_address,
            created_at=session.created_at,
        )
        await self._session_storage.set(
            name=refreshed_session.session_id,
            value=json.dumps(refreshed_session.model_dump()),
            ex=session.refresh_expires_in
        )
        return refreshed_session


    async def get_session(self, session_id: str, ip_address: str) -> UserSession:
        cached_data = await self._session_storage.get(session_id)
        if not cached_data:
            raise app_exceptions.AuthSessionInvalid

        session = UserSession(**json.loads(cached_data))
        await UserSessionService.validate_session(session, ip_address)

        return session


    async def delete_session(self, session: UserSession):
        await asyncio.gather(
            self._keycloak_client.a_logout(session.refresh_token),
            self._session_storage.delete(session.session_id)
        )


    @staticmethod
    async def validate_session(session: UserSession, ip_address: str) -> bool:
        if session.ip_address != ip_address:
            raise app_exceptions.AuthSessionInvalidIpAddress
        return True


def get_redis_cache_client(request: Request) -> redis.Redis:
    return request.app.state.redis_cache_client


def get_redis_broker_client(request: Request) -> redis.Redis:
    return request.app.state.redis_broker_client


def get_redis_session_client(request: Request) -> redis.Redis:
    return request.app.state.redis_session_client


def get_redis_verification_codes_client(request: Request) -> redis.Redis:
    return request.app.state.redis_verification_codes_client


def get_user_session_service(request: Request) ->  UserSessionService:
    return request.app.state.user_session_service


def get_keycloak_openid_client(request: Request) -> KeycloakOpenID:
    return request.app.state.keycloak_openid_client


async def create_database_session() -> AsyncSession:
    async with async_session_maker() as session:
        yield session


def get_opensearch_client(request: Request) -> AsyncOpenSearch:
    return request.app.state.opensearch_client