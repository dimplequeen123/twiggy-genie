
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.entities import Restaurant, Dish, User


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Menus"],
)


@router.get("/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    restaurant = (
        db.query(Restaurant)
        .filter(Restaurant.id == restaurant_id)
        .first()
    )

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id == restaurant_id)
        .all()
    )

    # Read actual database values instead of using
    # SQLAlchemy class-level column expressions.
    diet = getattr(current_user, "diet", None)

    if diet is None:
        diet = ""

    diet = str(diet).lower()

    user_allergens = getattr(current_user, "allergens", None)

    if user_allergens is None:
        user_allergens = []

    user_allergens_set = {
        str(allergen).strip().lower()
        for allergen in user_allergens
    }

    filtered_dishes = []

    for dish in dishes:
        veg_type = getattr(dish, "veg_type", None)
        jain_friendly = getattr(dish, "jain_friendly", None)

        # Vegetarian filtering
        if diet == "veg":
            if veg_type != "veg":
                continue

        # Jain filtering
        elif diet == "jain":
            if veg_type != "veg":
                continue

            if jain_friendly is not True:
                continue

        # Eggetarian filtering
        elif diet == "eggetarian":
            if veg_type == "nonveg":
                continue

        # Non-vegetarian users can see all dish types.

        # Allergen filtering
        dish_allergens = getattr(dish, "allergens", None)

        if dish_allergens is None:
            dish_allergens = []

        dish_allergens_set = {
            str(allergen).strip().lower()
            for allergen in dish_allergens
        }

        if dish_allergens_set.intersection(user_allergens_set):
            continue

        price = getattr(dish, "price", None)

        if price is None:
            continue

        price_value = float(price)

        filtered_dishes.append({
            "id": getattr(dish, "id"),
            "name": getattr(dish, "name"),
            "veg_type": veg_type,
            "jain_friendly": jain_friendly,
            "spice_level": getattr(dish, "spice_level"),
            "allergens": dish_allergens,
            "price": price_value,
            "prep_minutes": getattr(dish, "prep_minutes"),
            "rating": getattr(dish, "rating"),
        })

    return {
        "restaurant_id": getattr(restaurant, "id"),
        "restaurant_name": getattr(restaurant, "name"),
        "restaurant_open": getattr(restaurant, "is_open"),
        "diet": diet,
        "excluded_allergens": user_allergens,
        "total": len(filtered_dishes),
        "dishes": filtered_dishes,
    }
