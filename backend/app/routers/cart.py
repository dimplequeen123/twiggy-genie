
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.entities import Cart, CartItem, Dish, Restaurant, User


router = APIRouter(
    prefix="/api/cart",
    tags=["Shopping Cart"],
)


class AddCartItem(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)


class UpdateCartItem(BaseModel):
    quantity: int = Field(ge=1, le=50)


def get_or_create_cart(db: Session, user_id: int):
    cart = db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()

    if cart is None:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


def validate_dish_for_user(
    dish: Dish,
    current_user: User,
    db: Session,
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == getattr(dish, "restaurant_id")
    ).first()

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    if getattr(restaurant, "is_open", False) is not True:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is currently closed",
        )

    diet = str(getattr(current_user, "diet", "")).lower()
    veg_type = getattr(dish, "veg_type", None)

    # Vegetarian validation
    if diet == "veg" and veg_type != "veg":
        raise HTTPException(
            status_code=400,
            detail="This dish is not suitable for a vegetarian diet",
        )

    # Jain validation
    if diet == "jain":
        if veg_type != "veg":
            raise HTTPException(
                status_code=400,
                detail="This dish is not suitable for a Jain diet",
            )

        if getattr(dish, "jain_friendly", None) is not True:
            raise HTTPException(
                status_code=400,
                detail="This dish is not Jain-friendly",
            )

    # Eggetarian validation
    if diet == "eggetarian" and veg_type == "nonveg":
        raise HTTPException(
            status_code=400,
            detail="Non-vegetarian dishes are not allowed for this diet",
        )

    # Allergen validation
    user_allergens = {
        str(item).strip().lower()
        for item in (getattr(current_user, "allergens", None) or [])
    }

    dish_allergens = {
        str(item).strip().lower()
        for item in (getattr(dish, "allergens", None) or [])
    }

    if user_allergens.intersection(dish_allergens):
        raise HTTPException(
            status_code=400,
            detail="This dish contains an allergen from your profile",
        )


@router.post("/items")
def add_to_cart(
    data: AddCartItem,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dish = db.query(Dish).filter(
        Dish.id == data.dish_id
    ).first()

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found",
        )

    validate_dish_for_user(dish, current_user, db)

    user_id = int(getattr(current_user, "id"))
    cart = get_or_create_cart(db, user_id)
    cart_id = int(getattr(cart, "id"))

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart_id,
        CartItem.dish_id == data.dish_id,
    ).first()

    if cart_item is None:
        cart_item = CartItem(
            cart_id=cart_id,
            dish_id=data.dish_id,
            quantity=data.quantity,
        )
        db.add(cart_item)
        new_quantity = data.quantity

    else:
        current_quantity = int(
            getattr(cart_item, "quantity")
        )

        new_quantity = current_quantity + data.quantity

        if new_quantity > 50:
            raise HTTPException(
                status_code=400,
                detail="Maximum quantity of 50 per dish exceeded",
            )

        setattr(cart_item, "quantity", new_quantity)

    db.commit()

    return {
        "message": "Item added to cart successfully",
        "dish_id": data.dish_id,
        "quantity": new_quantity,
    }


@router.get("/")
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    cart = db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()

    if cart is None:
        return {
            "items": [],
            "total_items": 0,
            "total_amount": 0,
        }

    cart_id = int(getattr(cart, "id"))

    rows = (
        db.query(CartItem, Dish)
        .join(Dish, CartItem.dish_id == Dish.id)
        .filter(CartItem.cart_id == cart_id)
        .all()
    )

    items = []
    total_amount = 0.0
    total_items = 0

    for cart_item, dish in rows:
        price_value = getattr(dish, "price", None)

        if price_value is None:
            continue

        price = float(price_value)
        quantity = int(getattr(cart_item, "quantity"))

        item_total = price * quantity

        items.append({
            "dish_id": getattr(dish, "id"),
            "dish_name": getattr(dish, "name"),
            "quantity": quantity,
            "unit_price": price,
            "item_total": round(item_total, 2),
        })

        total_amount += item_total
        total_items += quantity

    return {
        "items": items,
        "total_items": total_items,
        "total_amount": round(total_amount, 2),
    }


@router.patch("/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    data: UpdateCartItem,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    cart = db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()

    if cart is None:
        raise HTTPException(
            status_code=404,
            detail="Cart not found",
        )

    cart_id = int(getattr(cart, "id"))

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart_id,
        CartItem.dish_id == dish_id,
    ).first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found",
        )

    setattr(cart_item, "quantity", data.quantity)

    db.commit()

    return {
        "message": "Cart quantity updated successfully",
        "dish_id": dish_id,
        "quantity": data.quantity,
    }


@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    cart = db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()

    if cart is None:
        raise HTTPException(
            status_code=404,
            detail="Cart not found",
        )

    cart_id = int(getattr(cart, "id"))

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart_id,
        CartItem.dish_id == dish_id,
    ).first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found",
        )

    db.delete(cart_item)
    db.commit()

    return {
        "message": "Item removed from cart successfully",
        "dish_id": dish_id,
    }
