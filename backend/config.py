from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DB_USER: str
    DB_PASSWORD: str
    DB_HOST: str
    DB_PORT: int
    DB_NAME: str
    REDIS_HOST: str
    REDIS_PORT: str
    REDIS_TIMEOUT: int
    REDIS_PASSWORD: str
    REDIS_USER: str
    REDIS_USER_PASSWORD: str
    SMTP_SERVER: str
    SMTP_PORT: int
    SMTP_USER: str
    SMTP_DISPLAY_NAME: str
    SMTP_PASSWORD: str
    STORAGE_URL: str
    STORAGE_ACCESS_KEY: str
    STORAGE_SECRET_KEY: str
    BUCKET_CHANGELOG: str
    KEYCLOAK_SERVER_URL: str
    KEYCLOAK_CLIENT_ID: str
    KEYCLOAK_REALM_NAME: str
    KEYCLOAK_CLIENT_SECRET_KEY: str
    BACKEND_URL: str
    ALLOWED_REDIRECT_HOSTS: str
    OPENSEARCH_HOST: str
    OPENSEARCH_PORT: int
    OPENSEARCH_USER: str
    OPENSEARCH_PASSWORD: str
    OPENSEARCH_LOGS_INDEX: str
    OPENSEARCH_LOGS_SENDER_PERIOD: int

    model_config = SettingsConfigDict(
        env_file=Path(__file__).parent / ".env",
        env_file_encoding='utf-8',
        extra='ignore'
    )


    def get_async_db_url(self) -> str:
        if self.DB_HOST == 'localhost':
            return f'sqlite+aiosqlite:///./{self.DB_NAME}.db'
        return (f"mssql+aioodbc://{self.DB_USER}:{self.DB_PASSWORD}@"
                f"{self.DB_HOST}/{self.DB_NAME}?"
                f"driver=ODBC+Driver+17+for+SQL+Server")


    def get_redis_url(self) -> str:
        return f'redis://{self.REDIS_HOST}:{self.REDIS_PORT}'


    def get_redis_client_settings(self) -> dict:
        return {
            'host': self.REDIS_HOST,
            'port': self.REDIS_PORT,
            'password': self.REDIS_PASSWORD,
        }


    def get_redis_timeout(self) -> int:
        return self.REDIS_TIMEOUT


    def get_aiosmtp_settings(self) -> dict:
        return {
            'hostname': self.SMTP_SERVER,
            'port': self.SMTP_PORT,
            'username': self.SMTP_USER,
            'password': self.SMTP_PASSWORD,
        }


    def get_smtp_display_name(self) -> str:
        return self.SMTP_DISPLAY_NAME


    def get_object_storage_client_settings(self) -> dict:
        return {
            'endpoint': self.STORAGE_URL,
            'access_key': self.STORAGE_ACCESS_KEY,
            'secret_key': self.STORAGE_SECRET_KEY,
            'secure': False,
        }


    def get_changelog_bucket(self) -> str:
        return self.BUCKET_CHANGELOG


    def get_keycloak_client_settings(self) -> dict:
        return {
            'server_url': self.KEYCLOAK_SERVER_URL,
            'client_id': self.KEYCLOAK_CLIENT_ID,
            'realm_name': self.KEYCLOAK_REALM_NAME,
            'client_secret_key': self.KEYCLOAK_CLIENT_SECRET_KEY
        }


    def get_backend_url(self) -> str:
        return self.BACKEND_URL


    def get_allowed_redirect_hosts(self) -> set:
        return set(self.ALLOWED_REDIRECT_HOSTS.split(','))


    def get_opensearch_client_settings(self) -> dict:
        return {
            'http_auth': (self.OPENSEARCH_USER, self.OPENSEARCH_PASSWORD),
            'hosts': [{'host': self.OPENSEARCH_HOST, 'port': self.OPENSEARCH_PORT}]
        }


    def get_opensearch_logs_sender_settings(self) -> dict:
        return {
            'logs_index': self.OPENSEARCH_LOGS_INDEX,
            'logs_sender_period': self.OPENSEARCH_LOGS_SENDER_PERIOD,
        }


settings = Settings()