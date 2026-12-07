"""OIDC JWT verification for an organization-managed identity provider."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from .config import settings


@dataclass(frozen=True, slots=True)
class Principal:
    subject: str
    email: str | None
    roles: frozenset[str]


@lru_cache(maxsize=1)
def _jwks_client():
    from jwt import PyJWKClient
    if not settings.oidc_jwks_url:
        raise RuntimeError("OIDC_JWKS_URL must be configured when AUTH_ENABLED=true")
    return PyJWKClient(settings.oidc_jwks_url, cache_keys=True, lifespan=300)


def _token_roles(claims: dict[str, Any]) -> frozenset[str]:
    roles: set[str] = set()
    realm = claims.get("realm_access", {})
    if isinstance(realm, dict):
        roles.update(item for item in realm.get("roles", []) if isinstance(item, str))
    resource = claims.get("resource_access", {})
    if isinstance(resource, dict):
        client = resource.get(settings.oidc_audience, {})
        if isinstance(client, dict):
            roles.update(item for item in client.get("roles", []) if isinstance(item, str))
    roles.update(item for item in claims.get("roles", []) if isinstance(item, str))
    return frozenset(roles)


def verify_access_token(token: str) -> Principal:
    import jwt

    key = _jwks_client().get_signing_key_from_jwt(token).key
    claims = jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        leeway=5,
    )
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise jwt.InvalidTokenError("Token subject is missing")
    email = claims.get("email")
    return Principal(subject, email if isinstance(email, str) else None, _token_roles(claims))


def permits(principal: Principal, required: str) -> bool:
    hierarchy = {"cnciq_viewer": 1, "cnciq_operator": 2, "cnciq_admin": 3}
    user_level = max((hierarchy.get(role, 0) for role in principal.roles), default=0)
    return user_level >= hierarchy.get(required, 99)
