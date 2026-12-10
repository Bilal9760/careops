import os
from collections.abc import Generator
from datetime import datetime, time, timedelta, timezone
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Unit and API tests must never call a developer's configured Gemini account. Keep
# the production .env available for local app runs, but make the test process use
# the explicit unconfigured sentinel before application modules are imported.
os.environ["GEMINI_API_KEY"] = "your-gemini-api-key"

from app.core.config import Settings
from app.core.database import Base, get_db
from app.core.permissions import permissions_for_role
from app.core.security import RequestContext, SupabaseJWTVerifier, get_jwt_verifier
from app.main import app
from app.models.identity import Organization, OrganizationMember, Profile
from app.models.operations import Clinician, ClinicianSchedule, Patient


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(_type, _compiler, **_kw):
    return "JSON"


def generate_rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


class StaticJWKClient:
    """Test double for PyJWKClient returning an in-memory RSA signing key."""

    def __init__(self, public_key: object) -> None:
        self._key = type("SigningKey", (), {"key": public_key})()

    def get_signing_key_from_jwt(self, token: str) -> object:
        return self._key


def mint_jwt(
    private_key: object,
    *,
    sub: str,
    issuer: str = "https://example.supabase.co/auth/v1",
    audience: str = "authenticated",
    algorithm: str = "RS256",
    expires_delta: timedelta = timedelta(minutes=15),
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "iss": issuer,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm=algorithm, headers={"kid": "test-kid"})


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_JWT_SECRET="test-hs256-secret-with-sufficient-32-byte-length",
        JWT_LEEWAY_SECONDS=0,
    )


@pytest.fixture(scope="session")
def pg_urls() -> tuple[str, str] | None:
    """Return (admin_url, app_url) when a PostgreSQL instance is configured for Phase 1 DB tests."""
    admin_url = os.environ.get("TEST_MIGRATION_DATABASE_URL", "").strip()
    app_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not admin_url:
        return None
    return admin_url, (app_url or admin_url)


@pytest.fixture()
def rsa_keys():
    return generate_rsa_keypair()


@pytest.fixture()
def verifier(test_settings: Settings, rsa_keys) -> SupabaseJWTVerifier:
    _, public_key = rsa_keys
    return SupabaseJWTVerifier(test_settings, jwk_client=StaticJWKClient(public_key))


class FakeStorageBackend:
    """In-memory test double for Supabase Storage."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def upload_immutable(self, *, path: str, content: bytes, content_type: str) -> str:
        if path in self.objects:
            raise RuntimeError("Immutable storage path already exists.")
        self.objects[path] = (content, content_type)
        return path

    def create_signed_download_url(self, *, path: str, expires_in_seconds: int = 300) -> str:
        return f"https://storage.test/signed/{path}?exp={expires_in_seconds}"


@pytest.fixture()
def phase2_db() -> Generator[dict[str, object], None, None]:
    """Isolated in-memory database fixture for deterministic Phase 2 service unit tests."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    db = TestSession()

    org_a_id = UUID("11111111-1111-1111-1111-111111111111")
    org_b_id = UUID("99999999-9999-9999-9999-999999999999")
    staff_a1_id = UUID("22222222-2222-2222-2222-222222222201")
    staff_a2_id = UUID("22222222-2222-2222-2222-222222222202")
    staff_b1_id = UUID("22222222-2222-2222-2222-222222222299")
    clinician_a_id = UUID("33333333-3333-3333-3333-333333333301")
    patient_a_id = UUID("44444444-4444-4444-4444-444444444401")
    patient_a2_id = UUID("44444444-4444-4444-4444-444444444402")

    db.add_all(
        [
            Organization(
                id=org_a_id,
                name="Northstar Medical Centre",
                campus_code="NMC-MAIN",
                is_active=True,
                settings={
                    "require_approval_bookings": True,
                    "require_approval_outbound_replies": True,
                },
            ),
            Organization(
                id=org_b_id,
                name="Harborview General",
                campus_code="HVG-WEST",
                is_active=True,
                settings={"require_approval_bookings": True},
            ),
            Profile(id=staff_a1_id, email="h.mercer@northstarmed.org", full_name="Dr. Hannah Mercer", initials="HM", is_active=True),
            Profile(id=staff_a2_id, email="d.okafor@northstarmed.org", full_name="David Okafor", initials="DO", is_active=True),
            Profile(id=staff_b1_id, email="b.admin@harborview.org", full_name="Bianca Lee", initials="BL", is_active=True),
            OrganizationMember(organization_id=org_a_id, user_id=staff_a1_id, role="admin", department="Executive Administration", is_active=True),
            OrganizationMember(organization_id=org_a_id, user_id=staff_a2_id, role="reception_coordinator", department="Reception", is_active=True),
            OrganizationMember(organization_id=org_b_id, user_id=staff_b1_id, role="admin", department="Executive Administration", is_active=True),
            Clinician(id=clinician_a_id, organization_id=org_a_id, full_name="Dr. Priya Nair", department="Cardiology", specialty="Cardiology", is_active=True),
            Patient(id=patient_a_id, organization_id=org_a_id, mrn="SYN-1001", full_name="Eleanor Vance", is_synthetic=True),
            Patient(id=patient_a2_id, organization_id=org_a_id, mrn="SYN-1002", full_name="Marcus Chen", is_synthetic=True),
        ]
    )
    db.flush()
    for dow in range(7):
        db.add(
            ClinicianSchedule(
                organization_id=org_a_id,
                clinician_id=clinician_a_id,
                day_of_week=dow,
                start_time=time(9, 0),
                end_time=time(17, 0),
                slot_minutes=30,
                is_active=True,
            )
        )
    db.commit()

    ctx_a1 = RequestContext(
        user_id=staff_a1_id,
        organization_id=org_a_id,
        organization_name="Northstar Medical Centre",
        role="admin",
        permissions=permissions_for_role("admin"),
        email="h.mercer@northstarmed.org",
        full_name="Dr. Hannah Mercer",
        department="Executive Administration",
    )
    ctx_a2 = RequestContext(
        user_id=staff_a2_id,
        organization_id=org_a_id,
        organization_name="Northstar Medical Centre",
        role="reception_coordinator",
        permissions=permissions_for_role("reception_coordinator"),
        email="d.okafor@northstarmed.org",
        full_name="David Okafor",
        department="Reception",
    )
    ctx_b1 = RequestContext(
        user_id=staff_b1_id,
        organization_id=org_b_id,
        organization_name="Harborview General",
        role="admin",
        permissions=permissions_for_role("admin"),
        email="b.admin@harborview.org",
        full_name="Bianca Lee",
        department="Executive Administration",
    )

    try:
        yield {
            "db": db,
            "ctx_a1": ctx_a1,
            "ctx_a2": ctx_a2,
            "ctx_b1": ctx_b1,
            "clinician_a_id": clinician_a_id,
            "patient_a_id": patient_a_id,
            "patient_a2_id": patient_a2_id,
        }
    finally:
        db.close()
        engine.dispose()
