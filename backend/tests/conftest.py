import os

# Configure test environment before importing app modules
os.environ.setdefault("ENV", "test")
os.environ.setdefault("ALLOW_SQLITE", "true")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_nadirakshak.db")
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars-long")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("GOOGLE_CLIENT_ID", "")

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import SessionLocal, engine
from app.main import app
from app.models.database import Agency, Base, River, Station, User, UserRole
from app.services.auth import create_access_token, hash_password
from app.services.rate_limit import login_rate_limiter, public_rate_limiter, write_rate_limiter


@pytest.fixture(autouse=True)
def reset_db() -> Generator[None, None, None]:
    login_rate_limiter._state.clear()
    public_rate_limiter.reset_all()
    write_rate_limiter.reset_all()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def seed_base(db: Session) -> dict:
    river = River(
        name="Yamuna (Test)",
        state="Delhi",
        length_km=48.0,
        geometry_geojson={"type": "LineString", "coordinates": [[77.22, 28.71], [77.31, 28.54]]},
    )
    db.add(river)
    db.flush()

    station = Station(
        river_id=river.id,
        name="Wazirabad",
        code="YAM-TEST-01",
        latitude=28.71,
        longitude=77.22,
        district="North Delhi",
    )
    db.add(station)

    spcb = Agency(name="Delhi PCC", code="SPCB", agency_type="SPCB")
    ulb = Agency(name="MCD ULB", code="ULB", agency_type="ULB")
    db.add_all([spcb, ulb])
    db.flush()

    users = {
        "citizen": User(
            email="citizen@test.local",
            full_name="Citizen One",
            hashed_password=hash_password("TestPass123!"),
            role=UserRole.CITIZEN.value,
            is_active=True,
            is_approved=True,
        ),
        "citizen_other": User(
            email="citizen2@test.local",
            full_name="Citizen Two",
            hashed_password=hash_password("TestPass123!"),
            role=UserRole.CITIZEN.value,
            is_active=True,
            is_approved=True,
        ),
        "data_contributor": User(
            email="ngo@test.local",
            full_name="NGO Lab",
            hashed_password=hash_password("TestPass123!"),
            role=UserRole.DATA_CONTRIBUTOR.value,
            organization="Yamuna Watch NGO",
            is_active=True,
            is_approved=True,
        ),
        "data_contributor_pending": User(
            email="ngo_pending@test.local",
            full_name="Pending NGO",
            hashed_password=hash_password("TestPass123!"),
            role=UserRole.DATA_CONTRIBUTOR.value,
            organization="Pending Lab",
            is_active=True,
            is_approved=False,
        ),
        "officer_spcb": User(
            email="officer_spcb@test.local",
            full_name="SPCB Officer",
            hashed_password=hash_password("TestPass123!"),
            role=UserRole.OFFICER.value,
            agency_id=spcb.id,
            is_active=True,
            is_approved=True,
        ),
        "officer_ulb": User(
            email="officer_ulb@test.local",
            full_name="ULB Officer",
            hashed_password=hash_password("TestPass123!"),
            role=UserRole.OFFICER.value,
            agency_id=ulb.id,
            is_active=True,
            is_approved=True,
        ),
        "supervisor_spcb": User(
            email="supervisor_spcb@test.local",
            full_name="SPCB Supervisor",
            hashed_password=hash_password("TestPass123!"),
            role=UserRole.SUPERVISOR.value,
            agency_id=spcb.id,
            is_active=True,
            is_approved=True,
        ),
        "admin": User(
            email="admin@test.local",
            full_name="System Admin",
            hashed_password=hash_password("TestPass123!"),
            role=UserRole.ADMIN.value,
            is_active=True,
            is_approved=True,
        ),
    }
    db.add_all(users.values())
    db.commit()
    for u in users.values():
        db.refresh(u)

    return {"river": river, "station": station, "spcb": spcb, "ulb": ulb, "users": users}


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(user)
    return {"Authorization": f"Bearer {token}"}
