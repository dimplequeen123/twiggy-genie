
import math
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.entities import (
    Cart,
    CartItem,
    Dish,
    Restaurant,
    Order,
    OrderItem,
    OrderConfirmation,
    User,
)
from app.routers.cart import validate_dish_for_user


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"],
)


class PreviewOrderRequest(BaseModel):
    confirm_over_2000: bool = False


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


# --------------------------------------------------
# DISTANCE AND ETA CALCULATIONS
# --------------------------------------------------

def calculate_distance_km(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Calculate straight-line distance using the Haversine formula."""

    earth_radius_km = 6371

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)

    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad)
        * math.cos(lat2_rad)
        * math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return earth_radius_km * c


def calculate_eta(
    restaurant_latitude: float,
    restaurant_longitude: float,
    user_latitude: float,
    user_longitude: float,
    preparation_minutes: int,
) -> dict:
    """
    Calculate estimated delivery time.

    Uses:
    - Haversine straight-line geographic distance.
    - Assumed average travel speed of 25 km/h.
    - Maximum dish preparation time.
    - Additional 5-minute delivery buffer.
    """

    distance_km = calculate_distance_km(
        restaurant_latitude,
        restaurant_longitude,
        user_latitude,
        user_longitude,
    )

    travel_minutes = math.ceil((distance_km / 25) * 60)

    eta_minutes = preparation_minutes + travel_minutes + 5

    return {
        "distance_km": round(distance_km, 2),
        "preparation_minutes": preparation_minutes,
        "travel_minutes": travel_minutes,
        "eta_minutes": eta_minutes,
    }


# --------------------------------------------------
# PREVIEW ORDER
# --------------------------------------------------

@router.post("/preview")
def preview_order(
    data: PreviewOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    address = getattr(current_user, "address", None)
    user_latitude = getattr(current_user, "latitude", None)
    user_longitude = getattr(current_user, "longitude", None)

    if not address or user_latitude is None or user_longitude is None:
        raise HTTPException(
            status_code=400,
            detail="Please update your delivery address and location coordinates before ordering.",
        )

    cart = (
        db.query(Cart)
        .filter(Cart.user_id == user_id)
        .first()
    )

    if cart is None:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty.",
        )

    cart_id = int(getattr(cart, "id"))

    rows = (
        db.query(CartItem, Dish)
        .join(Dish, CartItem.dish_id == Dish.id)
        .filter(CartItem.cart_id == cart_id)
        .all()
    )

    if not rows:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty.",
        )

    items = []
    total_amount = 0.0
    preparation_times = []
    restaurant_ids = set()

    for cart_item, dish in rows:
        validate_dish_for_user(dish, current_user, db)

        restaurant_id = str(getattr(dish, "restaurant_id"))
        restaurant_ids.add(restaurant_id)

        quantity = int(getattr(cart_item, "quantity"))
        price = float(getattr(dish, "price"))
        item_total = round(price * quantity, 2)

        preparation_times.append(
            int(getattr(dish, "prep_minutes"))
        )

        items.append({
            "dish_id": getattr(dish, "id"),
            "dish_name": getattr(dish, "name"),
            "restaurant_id": restaurant_id,
            "quantity": quantity,
            "unit_price": round(price, 2),
            "item_total": item_total,
        })

        total_amount += item_total

    if len(restaurant_ids) != 1:
        raise HTTPException(
            status_code=400,
            detail="Please keep items from only one restaurant in your cart.",
        )

    restaurant_id = next(iter(restaurant_ids))

    restaurant = (
        db.query(Restaurant)
        .filter(Restaurant.id == restaurant_id)
        .first()
    )

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found.",
        )

    if getattr(restaurant, "is_open", False) is not True:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is currently closed.",
        )

    restaurant_latitude = getattr(restaurant, "latitude", None)
    restaurant_longitude = getattr(restaurant, "longitude", None)

    if restaurant_latitude is None or restaurant_longitude is None:
        raise HTTPException(
            status_code=400,
            detail="Restaurant location coordinates are unavailable.",
        )

    # Reusable ETA calculation
    preparation_minutes = max(preparation_times)

    eta = calculate_eta(
        float(restaurant_latitude),
        float(restaurant_longitude),
        float(user_latitude),
        float(user_longitude),
        preparation_minutes,
    )

    distance_km = eta["distance_km"]
    travel_minutes = eta["travel_minutes"]
    eta_minutes = eta["eta_minutes"]

    total_amount = round(total_amount, 2)

    requires_confirmation = total_amount > 2000

    if requires_confirmation and not data.confirm_over_2000:
        return {
            "message": "Your order exceeds ₹2,000. Please review the total and confirm before proceeding.",
            "restaurant": getattr(restaurant, "name"),
            "items": items,
            "total_amount": total_amount,
            "distance_km": distance_km,
            "preparation_minutes": preparation_minutes,
            "travel_minutes": travel_minutes,
            "eta_minutes": eta_minutes,
            "delivery_address": address,
            "requires_additional_confirmation": True,
            "confirmation_id": None,
        }

    confirmation_id = secrets.token_urlsafe(24)

    cart_snapshot = {
        "restaurant_id": restaurant_id,
        "items": items,
    }

    confirmation = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user_id,
        cart_snapshot=cart_snapshot,
        total_amount=total_amount,
        expires_at=(
            datetime.now(timezone.utc).replace(tzinfo=None)
            + timedelta(minutes=10)
        ),
    )

    try:
        db.add(confirmation)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create order confirmation.",
        )

    return {
        "message": "Order preview generated successfully.",
        "restaurant": getattr(restaurant, "name"),
        "items": items,
        "total_amount": total_amount,
        "distance_km": distance_km,
        "preparation_minutes": preparation_minutes,
        "travel_minutes": travel_minutes,
        "eta_minutes": eta_minutes,
        "delivery_address": address,
        "requires_additional_confirmation": False,
        "confirmation_id": confirmation_id,
        "confirmation_expires_in_minutes": 10,
    }


# --------------------------------------------------
# PLACE ORDER
# --------------------------------------------------

@router.post("/place")
def place_order(
    data: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    try:
        confirmation = (
            db.query(OrderConfirmation)
            .filter(
                OrderConfirmation.confirmation_id == data.confirmation_id,
                OrderConfirmation.user_id == user_id,
            )
            .with_for_update()
            .first()
        )

        if confirmation is None:
            raise HTTPException(
                status_code=404,
                detail="Invalid confirmation ID.",
            )

        if confirmation.used_at is not None:
            raise HTTPException(
                status_code=400,
                detail="This confirmation ID has already been used.",
            )

        expiry_value = getattr(confirmation, "expires_at", None)

        if not isinstance(expiry_value, datetime):
            raise HTTPException(
                status_code=400,
                detail="Invalid confirmation expiry.",
            )

        if expiry_value.tzinfo is not None:
            expiry = (
                expiry_value.astimezone(timezone.utc)
                .replace(tzinfo=None)
            )
        else:
            expiry = expiry_value

        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)

        if now_utc >= expiry:
            raise HTTPException(
                status_code=400,
                detail="Confirmation ID has expired. Please preview your order again.",
            )

        cart = (
            db.query(Cart)
            .filter(Cart.user_id == user_id)
            .first()
        )

        if cart is None:
            raise HTTPException(
                status_code=400,
                detail="Your cart is empty.",
            )

        cart_id = int(getattr(cart, "id"))

        rows = (
            db.query(CartItem, Dish)
            .join(Dish, CartItem.dish_id == Dish.id)
            .filter(CartItem.cart_id == cart_id)
            .all()
        )

        if not rows:
            raise HTTPException(
                status_code=400,
                detail="Your cart is empty.",
            )

        current_items = []
        total_amount = 0.0
        preparation_times = []
        restaurant_ids = set()

        for cart_item, dish in rows:
            validate_dish_for_user(dish, current_user, db)

            restaurant_id = str(getattr(dish, "restaurant_id"))
            restaurant_ids.add(restaurant_id)

            quantity = int(getattr(cart_item, "quantity"))
            price = float(getattr(dish, "price"))
            item_total = round(price * quantity, 2)

            preparation_times.append(
                int(getattr(dish, "prep_minutes"))
            )

            current_items.append({
                "dish_id": getattr(dish, "id"),
                "dish_name": getattr(dish, "name"),
                "restaurant_id": restaurant_id,
                "quantity": quantity,
                "unit_price": round(price, 2),
                "item_total": item_total,
            })

            total_amount += item_total

        if len(restaurant_ids) != 1:
            raise HTTPException(
                status_code=400,
                detail="Your cart must contain items from only one restaurant.",
            )

        restaurant_id = next(iter(restaurant_ids))

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == restaurant_id)
            .first()
        )

        restaurant_open = (
            getattr(restaurant, "is_open", False)
            if restaurant is not None
            else False
        )

        if restaurant is None or restaurant_open is not True:
            raise HTTPException(
                status_code=400,
                detail="The restaurant is currently closed.",
            )

        saved_snapshot = confirmation.cart_snapshot

        saved_items = sorted(
            saved_snapshot.get("items", []),
            key=lambda item: item["dish_id"],
        )

        current_items_sorted = sorted(
            current_items,
            key=lambda item: item["dish_id"],
        )

        if (
            saved_snapshot.get("restaurant_id") != restaurant_id
            or saved_items != current_items_sorted
            or round(float(getattr(confirmation, "total_amount")), 2)
            != round(total_amount, 2)
        ):
            raise HTTPException(
                status_code=400,
                detail="Your cart has changed since preview. Please preview your order again.",
            )

        address = getattr(current_user, "address", None)
        user_latitude = getattr(current_user, "latitude", None)
        user_longitude = getattr(current_user, "longitude", None)

        restaurant_latitude = getattr(restaurant, "latitude", None)
        restaurant_longitude = getattr(restaurant, "longitude", None)

        if (
            not address
            or user_latitude is None
            or user_longitude is None
            or restaurant_latitude is None
            or restaurant_longitude is None
        ):
            raise HTTPException(
                status_code=400,
                detail="Delivery address or location coordinates are missing.",
            )

        # Reusable ETA calculation
        preparation_minutes = max(preparation_times)

        eta = calculate_eta(
            float(restaurant_latitude),
            float(restaurant_longitude),
            float(user_latitude),
            float(user_longitude),
            preparation_minutes,
        )

        eta_minutes = eta["eta_minutes"]

        if (
            total_amount > 2000
            and round(float(getattr(confirmation, "total_amount")), 2) <= 2000
        ):
            raise HTTPException(
                status_code=400,
                detail="Additional confirmation is required for orders above ₹2,000.",
            )

        order = Order(
            user_id=user_id,
            status="PLACED",
            total_amount=round(total_amount, 2),
            delivery_address=address,
            eta_minutes=eta_minutes,
        )

        db.add(order)
        db.flush()

        for item in current_items:
            order_item = OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                dish_name=item["dish_name"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
            )

            db.add(order_item)

        setattr(confirmation, "used_at", datetime.utcnow())

        for cart_item, dish in rows:
            db.delete(cart_item)

        db.commit()
        db.refresh(order)

        return {
            "message": "Order placed successfully.",
            "order_id": order.id,
            "status": order.status,
            "restaurant": getattr(restaurant, "name"),
            "total_amount": round(total_amount, 2),
            "eta_minutes": eta_minutes,
            "delivery_address": address,
            "items": current_items,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not place the order. Please try again.",
        )


# --------------------------------------------------
# GET ALL ORDERS FOR CURRENT USER
# --------------------------------------------------

@router.get("/")
def get_my_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    orders = (
        db.query(Order)
        .filter(Order.user_id == user_id)
        .order_by(Order.created_at.desc())
        .all()
    )

    return {
        "total_orders": len(orders),
        "orders": [
            {
                "order_id": getattr(order, "id"),
                "status": getattr(order, "status"),
                "total_amount": float(getattr(order, "total_amount")),
                "delivery_address": getattr(order, "delivery_address"),
                "eta_minutes": getattr(order, "eta_minutes"),
                "created_at": getattr(order, "created_at"),
                "items": [
                    {
                        "dish_id": getattr(item, "dish_id"),
                        "dish_name": getattr(item, "dish_name"),
                        "quantity": getattr(item, "quantity"),
                        "unit_price": float(getattr(item, "unit_price")),
                    }
                    for item in getattr(order, "items")
                ],
            }
            for order in orders
        ],
    }


# --------------------------------------------------
# TRACK SINGLE ORDER
# --------------------------------------------------

@router.get("/{order_id}")
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == user_id,
        )
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found.",
        )

    return {
        "order_id": getattr(order, "id"),
        "status": getattr(order, "status"),
        "total_amount": float(getattr(order, "total_amount")),
        "delivery_address": getattr(order, "delivery_address"),
        "eta_minutes": getattr(order, "eta_minutes"),
        "created_at": getattr(order, "created_at"),
        "updated_at": getattr(order, "updated_at"),
        "items": [
            {
                "dish_id": getattr(item, "dish_id"),
                "dish_name": getattr(item, "dish_name"),
                "quantity": getattr(item, "quantity"),
                "unit_price": float(getattr(item, "unit_price")),
            }
            for item in getattr(order, "items")
        ],
    }


# --------------------------------------------------
# CANCEL ORDER
# --------------------------------------------------

@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    try:
        order = (
            db.query(Order)
            .filter(
                Order.id == order_id,
                Order.user_id == user_id,
            )
            .with_for_update()
            .first()
        )

        if order is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

        current_status = getattr(order, "status")

        if current_status not in ["PLACED", "ACCEPTED"]:
            raise HTTPException(
                status_code=400,
                detail=f"Order cannot be cancelled when its status is {current_status}.",
            )

        setattr(order, "status", "CANCELLED")
        setattr(order, "updated_at", datetime.utcnow())

        db.commit()
        db.refresh(order)

        return {
            "message": "Order cancelled successfully.",
            "order_id": getattr(order, "id"),
            "status": getattr(order, "status"),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not cancel the order. Please try again.",
        )


# --------------------------------------------------
# ORDER LIFECYCLE SIMULATOR
# --------------------------------------------------

@router.post("/{order_id}/advance-status")
def advance_order_status(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = int(getattr(current_user, "id"))

    try:
        order = (
            db.query(Order)
            .filter(
                Order.id == order_id,
                Order.user_id == user_id,
            )
            .with_for_update()
            .first()
        )

        if order is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

        current_status = getattr(order, "status")

        status_flow = {
            "PLACED": "ACCEPTED",
            "ACCEPTED": "PREPARING",
            "PREPARING": "OUT_FOR_DELIVERY",
            "OUT_FOR_DELIVERY": "DELIVERED",
        }

        if current_status not in status_flow:
            raise HTTPException(
                status_code=400,
                detail=f"Order cannot advance from status {current_status}.",
            )

        next_status = status_flow[current_status]

        setattr(order, "status", next_status)
        setattr(order, "updated_at", datetime.utcnow())

        db.commit()
        db.refresh(order)

        return {
            "message": "Order status updated successfully.",
            "order_id": getattr(order, "id"),
            "previous_status": current_status,
            "current_status": getattr(order, "status"),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update order status.",
        )
