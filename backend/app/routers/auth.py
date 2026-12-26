
from typing import Literal, cast

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.entities import User
from app.utils.security import (
    create_access_token,
    hash_password,
    verify_password,
)


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1, max_length=100)
    budget: float = Field(default=500, gt=0)
    address: str | None = None
    latitude: float | None = None
    longitude: float | None = None


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(
    data: SignupRequest,
    db: Session = Depends(get_db),
):
    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists",
        )

    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        diet=data.diet,
        allergens=data.allergens,
        city=data.city,
        budget=data.budget,
        address=data.address,
        latitude=data.latitude,
        longitude=data.longitude,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create account",
        )

    return {
        "message": "Account created successfully",
        "user_id": user.id,
        "email": user.email,
    }


@router.post("/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(
        User.email == form_data.username
    ).first()

    if not verify_password(
        form_data.password,
        cast(str, getattr(user, "password_hash")),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {
        "access_token": create_access_token(cast(int, getattr(user, "id"))),
        "token_type": "bearer",
    }


@router.get("/profile")
def get_profile(
    current_user: User = Depends(get_current_user),
):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "city": current_user.city,
        "budget": float(str(current_user.budget)),
        "address": current_user.address,
        "latitude": current_user.latitude,
        "longitude": current_user.longitude,
    }


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=1, max_length=100)
    budget: float | None = Field(default=None, gt=0)
    address: str | None = None
    latitude: float | None = None
    longitude: float | None = None


@router.patch("/profile")
def update_profile(
    data: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(current_user, field, value)

    try:
        db.commit()
        db.refresh(current_user)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update profile",
        )

    return {
        "message": "Profile updated successfully",
        "updated_fields": list(updates.keys()),
    }


# Change email and password


class CredentialsUpdate(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_email: EmailStr | None = None
    new_password: str | None = Field(
        default=None,
        min_length=8,
        max_length=128,
    )


@router.patch("/credentials")
def update_credentials(
    data: CredentialsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not data.new_email and not data.new_password:
        raise HTTPException(
            status_code=400,
            detail="Provide a new email or password.",
        )

    if not verify_password(
        data.current_password,
        cast(str, current_user.password_hash),
    ):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect.",
        )

    if data.new_email:
        existing_user = db.query(User).filter(
            User.email == data.new_email,
            User.id != current_user.id,
        ).first()

        if existing_user:
            raise HTTPException(
                status_code=409,
                detail="This email is already registered.",
            )

        setattr(current_user, "email", str(data.new_email))

    if data.new_password:
        setattr(current_user, "password_hash", hash_password(data.new_password))

    try:
        db.commit()
        db.refresh(current_user)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update account credentials.",
        )

    return {
        "message": "Account credentials updated successfully.",
        "email": current_user.email,
    }
