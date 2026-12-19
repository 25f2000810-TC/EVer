from datetime import datetime, timezone


def rnd(value: float | None, digits: int = 2) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def pct(value: float | None) -> float | None:
    if value is None:
        return None
    return round(float(value) * 100.0, 2)


def dt(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def to_user(user) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "onboarding_completed": bool(user.onboarding_completed),
        "is_demo": bool(user.is_demo),
        "role": user.role,
    }


def to_profile(user, profile) -> dict:
    depot = None
    if profile is not None and profile.depot_lat is not None and profile.depot_lon is not None:
        depot = {
            "latitude": profile.depot_lat,
            "longitude": profile.depot_lon,
            "label": profile.depot_label,
        }
    return {
        "user_id": user.id,
        "organization_name": profile.organization_name if profile else None,
        "phone": profile.phone if profile else None,
        "city": profile.city if profile else None,
        "fleet_role": profile.fleet_role if profile else None,
        "depot": depot,
        "onboarding_completed": bool(user.onboarding_completed),
    }


def to_vehicle(v) -> dict:
    return {
        "id": v.id,
        "display_name": v.display_name,
        "registration_no": v.registration_no,
        "manufacturer": v.manufacturer,
        "model": v.model,
        "category": v.category,
        "subtype": v.subtype,
        "battery_capacity_kwh": v.battery_capacity_kwh,
        "current_soc_percent": pct(v.soc),
        "soh_percent": pct(v.soh),
        "range_km": v.range_km,
        "consumption_kwh_per_km": v.consumption_kwh_per_km,
        "payload_capacity_kg": v.payload_capacity_kg,
        "charging_method": v.charging_method,
        "connector_type": v.connector_type,
        "charging_power_kw": v.charging_power_kw,
        "swap_compatible": bool(v.swap_compatible),
        "swap_network": v.swap_network,
        "availability": v.availability,
        "data_quality": v.data_quality,
        "catalog_id": v.catalog_id,
        "source_url": v.source_url,
        "segment": getattr(v, "segment", None),
    }


def to_delivery(d) -> dict:
    return {
        "id": d.id,
        "destination": {
            "latitude": d.dest_lat,
            "longitude": d.dest_lon,
            "label": d.dest_label,
        },
        "payload_kg": d.payload_kg,
        "priority": d.priority,
        "deadline_at": dt(d.deadline_at),
        "service_minutes": d.service_minutes,
        "status": d.status,
    }


def to_station(s) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "latitude": s.latitude,
        "longitude": s.longitude,
        "type": s.type,
        "operator": s.operator,
        "connector_types": list(s.connector_types or []),
        "power_kw": s.power_kw,
        "tariff_inr_per_kwh": s.tariff_inr_per_kwh,
        "swap_price_inr_per_kwh": s.swap_price_inr_per_kwh,
        "swap_networks": list(s.swap_networks or []),
        "availability": s.availability,
        "availability_as_of": dt(s.availability_as_of),
        "source": s.source,
        "sources": list(s.sources or []),
        "data_confidence": s.data_confidence,
        "last_verified_at": dt(s.last_verified_at),
        "attribution": s.attribution,
        "city": s.city,
        "state": s.state,
        "address": getattr(s, "address", None),
        "charging_type": getattr(s, "charging_type", None),
        "connector_count": getattr(s, "connector_count", None),
        "operating_hours": getattr(s, "operating_hours", None),
        "access": getattr(s, "access", None),
        "source_url": getattr(s, "source_url", None),
        "connector_compatible": None,
        "verification_status": getattr(s, "verification_status", None),
        "source_name": getattr(s, "source_name", None),
        "licence": getattr(s, "licence", None),
        "retrieved_at": dt(getattr(s, "retrieved_at", None)),
    }


def to_catalog(c) -> dict:
    return {
        "id": c.id,
        "manufacturer": c.manufacturer,
        "model": c.model,
        "variant": c.variant,
        "category": c.category,
        "subtype": c.subtype,
        "battery_capacity_kwh": c.battery_capacity_kwh,
        "certified_range_km": c.certified_range_km,
        "consumption_kwh_per_km": c.consumption_kwh_per_km,
        "consumption_basis": c.consumption_basis,
        "charging_method": c.charging_method,
        "connector_type": c.connector_type,
        "charging_power_kw": c.charging_power_kw,
        "payload_capacity_kg": c.payload_capacity_kg,
        "verified": bool(c.verified),
        "source_url": c.source_url,
        "retrieved_at": dt(c.retrieved_at),
        "conflicts": list(c.conflicts or []),
        "segment": getattr(c, "segment", None),
        "state_available": getattr(c, "state_available", None) or [],
        "city_available": getattr(c, "city_available", None) or [],
        "source_name": getattr(c, "source_name", None),
        "verification_status": getattr(c, "verification_status", None),
        "attribution": getattr(c, "attribution", None),
    }
