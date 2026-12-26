
import hashlib
import secrets
from typing import Literal

from typing import Literal, cast

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import User
from app.utils.security import create_access_token


router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


class EvaluationProfile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1, max_length=100)
    budget: float = Field(default=500, gt=0)


@router.post("/token")
def create_evaluation_token(
    profile: EvaluationProfile,
    db: Session = Depends(get_db),
):
    # Generate a fresh, isolated evaluation user.
    unique_id = secrets.token_hex(12)
    email = f"eval_{unique_id}@twiggy.local"

    # This random credential is never exposed or used for login.
    random_credential = secrets.token_bytes(32)
    password_hash = hashlib.sha256(random_credential).hexdigest()

    user = User(
        name="Evaluation User",
        email=email,
        password_hash=password_hash,
        diet=profile.diet,
        allergens=profile.allergens,
        city=profile.city,
        budget=profile.budget,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

        token = create_access_token(cast(int, user.id))

        return {
            "token": token,
            "token_type": "bearer",
            "user_id": user.id,
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create evaluation user",
        )
