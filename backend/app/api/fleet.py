from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Delivery, OptimizationRun, User, Vehicle
from ..schemas import (
    DeliveryCreate, DeliveryListOut, DeliveryOut, VehicleCreate, VehicleListOut,
    VehicleOut, VehiclePatch,
)
from ..security import ApiError, current_user
from ..serializers import to_delivery, to_vehicle

router = APIRouter()


def _own_vehicle(db: Session, user: User, vehicle_id: int) -> Vehicle:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise ApiError(404, "NOT_FOUND", "Vehicle not found.")
    if vehicle.user_id != user.id:
        raise ApiError(403, "FORBIDDEN", "This vehicle belongs to another user.")
    return vehicle


@router.get("/vehicles", response_model=VehicleListOut)
def list_vehicles(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Vehicle).filter(Vehicle.user_id == user.id).order_by(Vehicle.id).all()
    items = [to_vehicle(row) for row in rows]
    return {"items": items, "count": len(items)}


@router.post("/vehicles", status_code=201, response_model=VehicleOut)
def create_vehicle(payload: VehicleCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = payload.model_dump()
    data["soc"] = data.pop("current_soc_percent") / 100.0
    soh = data.pop("soh_percent")
    data["soh"] = None if soh is None else soh / 100.0
    vehicle = Vehicle(user_id=user.id, **data)
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return to_vehicle(vehicle)


@router.get("/vehicles/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(vehicle_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return to_vehicle(_own_vehicle(db, user, vehicle_id))


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleOut)
def patch_vehicle(vehicle_id: int, payload: VehiclePatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    vehicle = _own_vehicle(db, user, vehicle_id)
    data = payload.model_dump(exclude_unset=True)
    if "current_soc_percent" in data:
        vehicle.soc = data.pop("current_soc_percent") / 100.0
    if "soh_percent" in data:
        soh = data.pop("soh_percent")
        vehicle.soh = None if soh is None else soh / 100.0
    for field, value in data.items():
        if field not in ("id", "user_id"):
            setattr(vehicle, field, value)
    db.commit()
    db.refresh(vehicle)
    return to_vehicle(vehicle)


@router.delete("/vehicles/{vehicle_id}", status_code=204)
def delete_vehicle(vehicle_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    vehicle = _own_vehicle(db, user, vehicle_id)
    assigned = (
        db.query(Delivery)
        .filter(Delivery.user_id == user.id, Delivery.assigned_vehicle_id == vehicle.id, Delivery.status == "assigned")
        .first()
    )
    if assigned is not None:
        raise ApiError(409, "CONFLICT", "Vehicle is assigned to an active job.")
    db.delete(vehicle)
    db.commit()
    return Response(status_code=204)


def _own_delivery(db: Session, user: User, delivery_id: int) -> Delivery:
    delivery = db.get(Delivery, delivery_id)
    if delivery is None:
        raise ApiError(404, "NOT_FOUND", "Delivery not found.")
    if delivery.user_id != user.id:
        raise ApiError(403, "FORBIDDEN", "This delivery belongs to another user.")
    return delivery


@router.get("/deliveries", response_model=DeliveryListOut)
def list_deliveries(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Delivery).filter(Delivery.user_id == user.id).order_by(Delivery.id).all()
    items = [to_delivery(row) for row in rows]
    return {"items": items, "count": len(items)}


@router.post("/deliveries", status_code=201, response_model=DeliveryOut)
def create_delivery(payload: DeliveryCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    dest = payload.destination
    delivery = Delivery(
        user_id=user.id,
        dest_lat=dest.latitude,
        dest_lon=dest.longitude,
        dest_label=dest.label,
        payload_kg=payload.payload_kg,
        priority=payload.priority,
        deadline_at=payload.deadline_at,
        service_minutes=payload.service_minutes,
        status="pending",
    )
    db.add(delivery)
    db.commit()
    db.refresh(delivery)
    return to_delivery(delivery)


@router.delete("/deliveries/{delivery_id}", status_code=204)
def delete_delivery(delivery_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    delivery = _own_delivery(db, user, delivery_id)
    db.delete(delivery)
    db.commit()
    return Response(status_code=204)
