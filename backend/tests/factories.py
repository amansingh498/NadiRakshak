import uuid

import factory

from app.models.database import Agency, Incident, IncidentStatus, River, Station, User, UserRole
from app.services.auth import hash_password


class RiverFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = River
        sqlalchemy_session_persistence = "flush"

    name = factory.Sequence(lambda n: f"River-{n}-{uuid.uuid4().hex[:4]}")
    state = "Delhi"
    length_km = 42.0
    geometry_geojson = {"type": "LineString", "coordinates": [[77.22, 28.71], [77.31, 28.54]]}


class StationFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = Station
        sqlalchemy_session_persistence = "flush"

    river = factory.SubFactory(RiverFactory)
    name = factory.Sequence(lambda n: f"Ghat Station {n}")
    code = factory.Sequence(lambda n: f"ST-{n:03d}")
    latitude = 28.65
    longitude = 77.25
    district = "Central Delhi"


class AgencyFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = Agency
        sqlalchemy_session_persistence = "flush"

    name = factory.Sequence(lambda n: f"Agency {n}")
    code = factory.Sequence(lambda n: f"AG_{n}")
    agency_type = "SPCB"


class UserFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = User
        sqlalchemy_session_persistence = "flush"

    email = factory.Sequence(lambda n: f"user{n}@factory.local")
    full_name = factory.Sequence(lambda n: f"Factory User {n}")
    hashed_password = factory.LazyFunction(lambda: hash_password("FactoryPass123!"))
    role = UserRole.CITIZEN.value
    is_active = True
    is_approved = True


class IncidentFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = Incident
        sqlalchemy_session_persistence = "flush"

    tracking_number = factory.Sequence(lambda n: f"R-2026-F{n:04d}")
    river = factory.SubFactory(RiverFactory)
    latitude = 28.65
    longitude = 77.25
    location_name = "Factory Ghat"
    pollution_type = "industrial_outfall"
    severity = "CRITICAL"
    status = IncidentStatus.REPORTED.value
