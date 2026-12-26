
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.entities import Restaurant, User


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"],
)


@router.get("/search")
def search_restaurants(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    selected_city = city or current_user.city

    query = db.query(Restaurant).filter(
        Restaurant.city.ilike(selected_city)
    )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    restaurants = query.order_by(
        Restaurant.rating.desc()
    ).all()

    return {
        "city": selected_city,
        "total": len(restaurants),
        "restaurants": [
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "description": restaurant.description,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
                "price_band": restaurant.price_band,
            }
            for restaurant in restaurants
        ],
    }
