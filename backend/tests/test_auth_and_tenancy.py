from datetime import timedelta
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.permissions import permissions_for_role
from app.core.security import RequestContext, SupabaseJWTVerifier, get_jwt_verifier
from app.main import app
from tests.conftest import StaticJWKClient, mint_jwt


class FakeScalarResult:
    def __init__(self, items):
        self._items = items

    def all(self):
        return self._items


class FakeSession:
    """Lightweight in-memory session stub to test JWT -> membership -> RBAC resolution."""

    def __init__(self, profiles, memberships, organizations):
        self._profiles = profiles
        self._memberships = memberships
        self._organizations = organizations
        self.gucs = {}

    def execute(self, stmt, params=None):
        sql = str(stmt)
        if "set_config" in sql and params:
            if "org_id" in params:
                self.gucs["app.current_org_id"] = params["org_id"]
            if "user_id" in params:
                self.gucs["app.current_user_id"] = params["user_id"]
        return None

    def scalar(self, stmt):
        entity = stmt.column_descriptions[0]["entity"]
        params = stmt.compile().params
        if entity.__name__ == "Profile":
            uid = next(iter(params.values()))
            return next((p for p in self._profiles if p.id == uid and p.is_active), None)
        if entity.__name__ == "Organization":
            oid = next(iter(params.values()))
            return next((o for o in self._organizations if o.id == oid and o.is_active), None)
        return None

    def scalars(self, stmt):
        params = stmt.compile().params
        uid = next(iter(params.values()))
        matches = [m for m in self._memberships if m.user_id == uid and m.is_active]
        return FakeScalarResult(matches)


def test_jwt_verifier_rejects_invalid_tokens(verifier: SupabaseJWTVerifier, rsa_keys, test_settings: Settings):
    private_key, _ = rsa_keys
    uid = str(uuid4())

    # Valid RS256 token passes
    valid = mint_jwt(private_key, sub=uid)
    assert verifier.verify(valid)["sub"] == uid

    # Expired token fails with 401
    expired = mint_jwt(private_key, sub=uid, expires_delta=timedelta(minutes=-5))
    with pytest.raises(Exception) as exc_exp:
        verifier.verify(expired)
    assert getattr(exc_exp.value, "status_code", None) == 401

    # Wrong issuer fails with 401
    wrong_iss = mint_jwt(private_key, sub=uid, issuer="https://evil.example.com/auth/v1")
    with pytest.raises(Exception) as exc_iss:
        verifier.verify(wrong_iss)
    assert getattr(exc_iss.value, "status_code", None) == 401

    # Wrong audience fails with 401
    wrong_aud = mint_jwt(private_key, sub=uid, audience="anon")
    with pytest.raises(Exception) as exc_aud:
        verifier.verify(wrong_aud)
    assert getattr(exc_aud.value, "status_code", None) == 401

    # alg=none token fails with 401
    unsigned = jwt.encode(
        {"sub": uid, "iss": test_settings.supabase_issuer, "aud": "authenticated", "exp": 9999999999},
        key=None,
        algorithm="none",
    )
    with pytest.raises(Exception) as exc_none:
        verifier.verify(unsigned)
    assert getattr(exc_none.value, "status_code", None) == 401


def test_auth_me_enforces_org_membership_and_rbac(rsa_keys, verifier: SupabaseJWTVerifier):
    private_key, _ = rsa_keys
    org_a = UUID("11111111-1111-1111-1111-111111111111")
    org_b = UUID("99999999-9999-9999-9999-999999999999")
    user_id = UUID("22222222-2222-2222-2222-222222222201")

    profile = type("ProfileObj", (), {"id": user_id, "email": "c.lin@northstarmed.org", "full_name": "Claire Lin", "is_active": True})()
    membership = type("MemberObj", (), {"organization_id": org_a, "user_id": user_id, "role": "clinician_reviewer", "department": "Cardiology", "is_active": True})()
    organization = type("OrgObj", (), {"id": org_a, "name": "Northstar Medical Centre", "is_active": True})()

    fake_db = FakeSession([profile], [membership], [organization])

    @app.get("/api/v1/_test_approval_perm")
    def _protected_approval(ctx: RequestContext = Depends(require_permission("approvals:decide"))):
        return {"ok": True}

    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[get_jwt_verifier] = lambda: verifier

    try:
        client = TestClient(app)

        # Missing Bearer token -> 401
        assert client.get("/api/v1/auth/me").status_code == 401

        token = mint_jwt(private_key, sub=str(user_id))
        headers = {"Authorization": f"Bearer {token}"}

        # Authorized org A -> 200 and binds transaction-local GUCs
        resp = client.get("/api/v1/auth/me", headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["organization_id"] == str(org_a)
        assert body["role"] == "clinician_reviewer"
        assert fake_db.gucs["app.current_org_id"] == str(org_a)
        assert fake_db.gucs["app.current_user_id"] == str(user_id)

        # Cross-org access attempt via X-Organization-Id -> 403
        cross_resp = client.get(
            "/api/v1/auth/me",
            headers={**headers, "X-Organization-Id": str(org_b)},
        )
        assert cross_resp.status_code == 403

        # clinician_reviewer lacks approvals:decide -> 403
        rbac_resp = client.get("/api/v1/_test_approval_perm", headers=headers)
        assert rbac_resp.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_hs256_jwt_fallback_and_multi_org_header(test_settings: Settings):
    hs_verifier = SupabaseJWTVerifier(test_settings, jwk_client=StaticJWKClient(None))
    uid = UUID("22222222-2222-2222-2222-222222222202")
    org_a = UUID("11111111-1111-1111-1111-111111111111")
    org_b = UUID("88888888-8888-8888-8888-888888888888")

    hs_token = mint_jwt(
        test_settings.SUPABASE_JWT_SECRET,
        sub=str(uid),
        algorithm="HS256",
    )
    assert hs_verifier.verify(hs_token)["sub"] == str(uid)

    profile = type("ProfileObj", (), {"id": uid, "email": "d.okafor@northstarmed.org", "full_name": "David Okafor", "is_active": True})()
    memberships = [
        type("MemberObj", (), {"organization_id": org_a, "user_id": uid, "role": "reception_coordinator", "department": "Reception", "is_active": True})(),
        type("MemberObj", (), {"organization_id": org_b, "user_id": uid, "role": "admin", "department": "Admin", "is_active": True})(),
    ]
    orgs = [
        type("OrgObj", (), {"id": org_a, "name": "Org A", "is_active": True})(),
        type("OrgObj", (), {"id": org_b, "name": "Org B", "is_active": True})(),
    ]

    fake_db = FakeSession([profile], memberships, orgs)
    fake_db.scalar = lambda stmt: (
        profile
        if stmt.column_descriptions[0]["entity"].__name__ == "Profile"
        else next((o for o in orgs if o.id == next(iter(stmt.compile().params.values()))), None)
    )

    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[get_jwt_verifier] = lambda: hs_verifier
    try:
        client = TestClient(app)
        # Multi-org user without X-Organization-Id -> 400
        resp_missing_org = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {hs_token}"})
        assert resp_missing_org.status_code == 400

        # Selecting Org B -> 200 with admin role & Org B bound to RLS GUC
        resp_org_b = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {hs_token}", "X-Organization-Id": str(org_b)},
        )
        assert resp_org_b.status_code == 200
        assert resp_org_b.json()["role"] == "admin"
        assert fake_db.gucs["app.current_org_id"] == str(org_b)
    finally:
        app.dependency_overrides.clear()


def test_enquiry_creation_is_separate_from_read_permission():
    assert "enquiries:create" in permissions_for_role("admin")
    assert "enquiries:create" in permissions_for_role("reception_coordinator")
    assert "enquiries:create" in permissions_for_role("operations_manager")
    assert "enquiries:create" not in permissions_for_role("clinician_reviewer")
    assert "enquiries:create" not in permissions_for_role("billing_supervisor")


def test_new_supabase_key_format_and_jwks_url_mapping():
    from app.core.storage import _build_supabase_auth_headers

    cfg = Settings(
        _env_file=None,
        SUPABASE_URL="https://abc123.supabase.co",
        SUPABASE_JWKS_URL="https://abc123.supabase.co/auth/v1/.well-known/jwks.json",
        SUPABASE_SECRET_KEY="sb_secret_test_value",
    )
    assert cfg.supabase_jwks_url == "https://abc123.supabase.co/auth/v1/.well-known/jwks.json"
    assert cfg.effective_supabase_secret_key == "sb_secret_test_value"
    assert cfg.supabase_storage_configured is True
    assert _build_supabase_auth_headers(cfg.effective_supabase_secret_key) == {
        "apikey": "sb_secret_test_value"
    }

    # Explicit JWKS URL omitted -> derives from SUPABASE_URL; legacy service_role still works
    legacy_cfg = Settings(
        _env_file=None,
        SUPABASE_URL="https://abc123.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="eyJ.legacy.jwt",
    )
    assert legacy_cfg.supabase_jwks_url == "https://abc123.supabase.co/auth/v1/.well-known/jwks.json"
    assert _build_supabase_auth_headers(legacy_cfg.effective_supabase_secret_key) == {
        "Authorization": "Bearer eyJ.legacy.jwt",
        "apikey": "eyJ.legacy.jwt",
    }


