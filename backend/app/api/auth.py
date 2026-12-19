from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Profile, User
from ..schemas import (
    AuthMeResponse,
    AuthResponse,
    ErrorEnvelope,
    LoginRequest,
    ProfileOut,
    ProfileUpdate,
    RegisterRequest,
)
from ..security import (
    ApiError,
    check_login_rate_limit,
    clear_login_failures,
    create_token,
    current_user,
    hash_password,
    record_login_failure,
    verify_password,
)
from ..serializers import to_profile, to_user

router = APIRouter()


@router.post("/auth/register", status_code=201, response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.query(User).filter(User.email == email).first() is not None:
        raise ApiError(409, "CONFLICT", "Email is already registered.", {"email": "already registered"})
    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        is_demo=False,
        onboarding_completed=False,
        role="user",
    )
    db.add(user)
    db.flush()
    db.add(Profile(user_id=user.id))
    db.commit()
    db.refresh(user)
    return {"user": to_user(user), "access_token": create_token(user.id), "token_type": "bearer"}


@router.post(
    "/auth/login",
    response_model=AuthResponse,
    responses={401: {"model": ErrorEnvelope}, 429: {"model": ErrorEnvelope}},
)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower()
    client_host = request.client.host if request.client else "unknown"
    rate_key = f"{client_host}:{email}"
    check_login_rate_limit(rate_key)
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        record_login_failure(rate_key)
        raise ApiError(401, "UNAUTHENTICATED", "Invalid email or password.")
    clear_login_failures(rate_key)
    return {"user": to_user(user), "access_token": create_token(user.id), "token_type": "bearer"}


@router.get("/auth/me", response_model=AuthMeResponse)
def me(user: User = Depends(current_user)):
    return {"user": to_user(user)}


@router.post("/auth/logout", status_code=204)
def logout(user: User = Depends(current_user)):
    return Response(status_code=204)


@router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.get(Profile, user.id)
    if profile is None:
        profile = Profile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return to_profile(user, profile)


@router.put("/profile", response_model=ProfileOut)
def update_profile(payload: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.get(Profile, user.id)
    if profile is None:
        profile = Profile(user_id=user.id)
        db.add(profile)
        db.flush()
    data = payload.model_dump(exclude_unset=True)
    for field in ("organization_name", "phone", "city", "fleet_role"):
        if field in data:
            setattr(profile, field, data[field])
    if "depot" in data:
        depot = data["depot"]
        if depot is None:
            profile.depot_lat = None
            profile.depot_lon = None
            profile.depot_label = None
        else:
            profile.depot_lat = depot["latitude"]
            profile.depot_lon = depot["longitude"]
            profile.depot_label = depot.get("label")
    if "onboarding_completed" in data and data["onboarding_completed"] is not None:
        user.onboarding_completed = bool(data["onboarding_completed"])
    db.commit()
    db.refresh(profile)
    db.refresh(user)
    return to_profile(user, profile)
