from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError, PyJWKClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db, set_rls_tenant_context, set_rls_user_context
from app.core.permissions import permissions_for_role
from app.models.identity import Organization, OrganizationMember, Profile

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class RequestContext:
    """Verified server-side identity and tenant context for a single HTTP request."""

    user_id: UUID
    organization_id: UUID
    organization_name: str
    role: str
    permissions: frozenset[str]
    email: str
    full_name: str
    department: str
    actor_type: str = "staff_member"


class SupabaseJWTVerifier:
    """Verifies Supabase Auth JWTs using JWKS (ES256/RS256) or optional HS256 secret."""

    def __init__(self, settings: Settings, jwk_client: PyJWKClient | None = None) -> None:
        self._settings = settings
        self._jwk_client = jwk_client or PyJWKClient(
            settings.supabase_jwks_url,
            cache_jwk_set=True,
            lifespan=settings.SUPABASE_JWKS_CACHE_TTL_SECONDS,
        )

    def verify(self, token: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
        except InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token header.",
            ) from exc

        alg = header.get("alg")
        if not alg or alg == "none":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unsupported token signing algorithm.",
            )

        decode_kwargs: dict[str, Any] = {
            "issuer": self._settings.supabase_issuer,
            "audience": "authenticated",
            "leeway": self._settings.JWT_LEEWAY_SECONDS,
            "options": {"require": ["exp", "iss", "aud", "sub"]},
        }

        try:
            if alg in ("ES256", "RS256"):
                signing_key = self._jwk_client.get_signing_key_from_jwt(token)
                claims = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=[alg],
                    **decode_kwargs,
                )
            elif alg == "HS256":
                secret = self._settings.SUPABASE_JWT_SECRET.strip()
                if not secret:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="HS256 verification is not configured on this server.",
                    )
                claims = jwt.decode(
                    token,
                    secret,
                    algorithms=["HS256"],
                    **decode_kwargs,
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Unsupported token signing algorithm.",
                )
        except HTTPException:
            raise
        except InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication token could not be verified or has expired.",
            ) from exc

        sub = claims.get("sub")
        try:
            UUID(str(sub))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token subject is not a valid user identifier.",
            ) from exc

        return claims


@lru_cache(maxsize=1)
def get_jwt_verifier() -> SupabaseJWTVerifier:
    return SupabaseJWTVerifier(get_settings())


def get_current_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    db: Session = Depends(get_db),
    verifier: SupabaseJWTVerifier = Depends(get_jwt_verifier),
) -> RequestContext:
    """Authenticate Bearer JWT, validate org membership, and bind RLS session state."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer authentication token.",
        )

    claims = verifier.verify(credentials.credentials)
    user_id = UUID(str(claims["sub"]))

    # Bind user ID locally first so RLS allows reading the caller's own profile & memberships.
    set_rls_user_context(db, user_id)

    profile = db.scalar(
        select(Profile).where(Profile.id == user_id, Profile.is_active.is_(True))
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User profile is not provisioned or is inactive.",
        )

    memberships = list(
        db.scalars(
            select(OrganizationMember).where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.is_active.is_(True),
            )
        ).all()
    )
    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User does not belong to any active hospital organization.",
        )

    selected_membership: OrganizationMember | None = None
    if x_organization_id:
        try:
            requested_org_id = UUID(x_organization_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-Organization-Id header.",
            ) from exc

        selected_membership = next(
            (m for m in memberships if m.organization_id == requested_org_id),
            None,
        )
        if selected_membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied for requested organization.",
            )
    elif len(memberships) == 1:
        selected_membership = memberships[0]
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Organization-Id header is required for multi-organization accounts.",
        )

    set_rls_tenant_context(db, selected_membership.organization_id, user_id)

    org = db.scalar(
        select(Organization).where(
            Organization.id == selected_membership.organization_id,
            Organization.is_active.is_(True),
        )
    )
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Target organization is inactive or unavailable.",
        )

    return RequestContext(
        user_id=user_id,
        organization_id=org.id,
        organization_name=org.name,
        role=selected_membership.role,
        permissions=permissions_for_role(selected_membership.role),
        email=profile.email,
        full_name=profile.full_name,
        department=selected_membership.department,
    )
