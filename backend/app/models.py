from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer,
    JSON, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base

def now_utc(): return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    role: Mapped[str] = mapped_column(String(20), default="user", server_default="user")
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")

class Profile(Base):
    __tablename__ = "profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    organization_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    fleet_role: Mapped[str | None] = mapped_column(String(30), nullable=True)
    depot_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    depot_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    depot_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    user: Mapped[User] = relationship(back_populates="profile")

class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("user_id", "registration_no", name="uq_vehicles_user_registration"),
        CheckConstraint("battery_capacity_kwh > 0", name="ck_vehicles_battery_positive"),
        CheckConstraint("payload_capacity_kg > 0", name="ck_vehicles_payload_positive"),
        CheckConstraint("soc >= 0 AND soc <= 1", name="ck_vehicles_soc_range"),
        CheckConstraint("soh IS NULL OR (soh >= 0 AND soh <= 1)", name="ck_vehicles_soh_range"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    display_name: Mapped[str] = mapped_column(String(120))
    registration_no: Mapped[str | None] = mapped_column(String(50), nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    category: Mapped[str] = mapped_column(String(30))
    subtype: Mapped[str | None] = mapped_column(String(40), nullable=True)
    battery_capacity_kwh: Mapped[float] = mapped_column(Float)
    soc: Mapped[float] = mapped_column(Float)
    soh: Mapped[float | None] = mapped_column(Float, nullable=True)
    range_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    consumption_kwh_per_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    payload_capacity_kg: Mapped[float] = mapped_column(Float)
    charging_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    connector_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    charging_power_kw: Mapped[float | None] = mapped_column(Float, nullable=True)
    swap_compatible: Mapped[bool] = mapped_column(Boolean, default=False)
    swap_network: Mapped[str | None] = mapped_column(String(100), nullable=True)
    availability: Mapped[str] = mapped_column(String(30), default="available")
    data_quality: Mapped[str] = mapped_column(String(30), default="estimated")
    catalog_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    segment: Mapped[str | None] = mapped_column(String(30), nullable=True)

class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        CheckConstraint("payload_kg > 0", name="ck_deliveries_payload_positive"),
        CheckConstraint("service_minutes >= 0", name="ck_deliveries_service_nonnegative"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    dest_lat: Mapped[float] = mapped_column(Float)
    dest_lon: Mapped[float] = mapped_column(Float)
    dest_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    payload_kg: Mapped[float] = mapped_column(Float)
    priority: Mapped[str] = mapped_column(String(20))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    service_minutes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    assigned_vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True)

class Station(Base):
    __tablename__ = "stations"
    __table_args__ = (
        Index("ix_stations_state_city", "state", "city"),
        Index("ix_stations_operator", "operator"),
    )
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    type: Mapped[str] = mapped_column(String(20))
    operator: Mapped[str | None] = mapped_column(String(120), nullable=True)
    connector_types: Mapped[list] = mapped_column(JSON, default=list)
    power_kw: Mapped[float | None] = mapped_column(Float, nullable=True)
    tariff_inr_per_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    swap_price_inr_per_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    swap_networks: Mapped[list] = mapped_column(JSON, default=list)
    availability: Mapped[str] = mapped_column(String(20), default="unknown")
    availability_as_of: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    overridden: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(30), default="seed")
    sources: Mapped[list] = mapped_column(JSON, default=list)
    data_confidence: Mapped[str] = mapped_column(String(20), default="low")
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    charging_type: Mapped[str | None] = mapped_column(String(10), nullable=True)
    connector_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    operating_hours: Mapped[str | None] = mapped_column(Text, nullable=True)
    access: Mapped[str | None] = mapped_column(String(20), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    source_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    licence: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    trust_reports: Mapped[list["StationReport"]] = relationship(back_populates="station", cascade="all, delete-orphan")
    verifications: Mapped[list["StationVerification"]] = relationship(back_populates="station", cascade="all, delete-orphan")


class StationReport(Base):
    __tablename__ = "station_reports"
    __table_args__ = (Index("ix_station_reports_station_created", "station_id", "created_at"),
                      Index("ix_station_reports_reporter_created", "reporter_id", "created_at"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    station_id: Mapped[str] = mapped_column(ForeignKey("stations.id", ondelete="CASCADE"), index=True)
    reporter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    report_category: Mapped[str] = mapped_column(String(40))
    reported_status: Mapped[str] = mapped_column(String(40))
    connector_types: Mapped[list] = mapped_column(JSON, default=list)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    evidence_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    station: Mapped[Station] = relationship(back_populates="trust_reports")


class StationVerification(Base):
    __tablename__ = "station_verifications"
    __table_args__ = (Index("ix_station_verifications_station_verified", "station_id", "verified_at"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    station_id: Mapped[str] = mapped_column(ForeignKey("stations.id", ondelete="CASCADE"), index=True)
    verification_source: Mapped[str] = mapped_column(String(80))
    verification_result: Mapped[str] = mapped_column(String(40))
    confidence: Mapped[float] = mapped_column(Float)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    expiry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verifier_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    station: Mapped[Station] = relationship(back_populates="verifications")

class VehicleCatalog(Base):
    __tablename__ = "vehicle_catalog"
    __table_args__ = (
        Index("ix_vehicle_catalog_manufacturer_category", "manufacturer", "category"),
        Index("ix_vehicle_catalog_segment", "segment"),
        CheckConstraint("battery_capacity_kwh > 0", name="ck_catalog_battery_positive"),
    )
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    manufacturer: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(100))
    variant: Mapped[str | None] = mapped_column(String(100), nullable=True)
    category: Mapped[str] = mapped_column(String(30))
    subtype: Mapped[str | None] = mapped_column(String(40), nullable=True)
    battery_capacity_kwh: Mapped[float] = mapped_column(Float)
    certified_range_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    consumption_kwh_per_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    consumption_basis: Mapped[str | None] = mapped_column(String(40), nullable=True)
    charging_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    connector_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    charging_power_kw: Mapped[float | None] = mapped_column(Float, nullable=True)
    payload_capacity_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    source_url: Mapped[str] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    conflicts: Mapped[list] = mapped_column(JSON, default=list)
    segment: Mapped[str | None] = mapped_column(String(30), nullable=True)
    state_available: Mapped[list] = mapped_column(JSON, default=list)
    city_available: Mapped[list] = mapped_column(JSON, default=list)
    source_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)

class EvManufacturer(Base):
    __tablename__ = "ev_manufacturers"
    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    segments: Mapped[list] = mapped_column(JSON, default=list)
    website: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str] = mapped_column(Text)
    state_presence: Mapped[list] = mapped_column(JSON, default=list)
    source_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    last_updated: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class EvDealer(Base):
    __tablename__ = "ev_dealers"
    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    manufacturer: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str] = mapped_column(String(100), index=True)
    state: Mapped[str] = mapped_column(String(100), index=True)
    pin_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    website_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(20), default="both")
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified")
    source_url: Mapped[str] = mapped_column(Text)
    source_name: Mapped[str] = mapped_column(String(200))
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    licence: Mapped[str | None] = mapped_column(Text, nullable=True)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)

class EvGovernmentSource(Base):
    __tablename__ = "ev_government_sources"
    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    state: Mapped[str] = mapped_column(String(100), index=True)
    topic: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(300))
    publisher: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(Text)
    published_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    policy_status: Mapped[str] = mapped_column(String(60))
    summary_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    last_updated: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    licence: Mapped[str | None] = mapped_column(Text, nullable=True)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)

class GeocodeCache(Base):
    __tablename__ = "geocode_cache"
    query: Mapped[str] = mapped_column(String(300), primary_key=True)
    results: Mapped[list] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(30))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

class OptimizationRun(Base):
    __tablename__ = "optimization_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    request_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

class ChargingSchedule(Base):
    __tablename__ = "charging_schedules"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    input_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    __table_args__ = (Index("ix_ingestion_jobs_status_submitted", "status", "submitted_at"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    sources: Mapped[list] = mapped_column(JSON)
    region: Mapped[dict] = mapped_column(JSON)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    report: Mapped[dict | None] = mapped_column(JSON, nullable=True)
