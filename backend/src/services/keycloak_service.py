from keycloak import KeycloakOpenID, KeycloakAdmin

from config import settings


def create_keycloak_openid_client():
    return KeycloakOpenID(
    **settings.get_keycloak_client_settings(),
    verify=False
)


def create_keycloak_admin_client():
    return KeycloakAdmin(
        **settings.get_keycloak_client_settings(),
    )
