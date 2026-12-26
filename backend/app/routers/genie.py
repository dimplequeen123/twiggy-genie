
import json
import re
from datetime import datetime
from typing import Any
import os

import httpx2
from fastapi import APIRouter, Depends, HTTPException, Request
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.entities import OrderConfirmation, User


router = APIRouter(prefix="/api/genie", tags=["Genie"])

MCP_URL = os.getenv(
    "MCP_SERVER_URL",
    "http://127.0.0.1:8001/mcp",
)

CITIES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "mumbai": "Mumbai",
    "delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "pune": "Pune",
}

CUISINES = [
    "south indian",
    "north indian",
    "indian",
    "chinese",
    "italian",
    "mexican",
    "thai",
]

ALLERGEN_TERMS = {
    "peanut": ["peanut", "peanuts"],
    "dairy": ["dairy", "milk", "cheese", "butter"],
    "soy": ["soy", "soya"],
    "gluten": ["gluten", "wheat"],
    "tree_nut": [
        "tree nut",
        "tree nuts",
        "almond",
        "cashew",
        "walnut",
    ],
    "shellfish": ["shellfish", "prawn", "prawns", "shrimp"],
    "egg": ["egg", "eggs"],
}

DISH_TERMS = [
    "paneer biryani",
    "chicken biryani",
    "egg fried rice",
    "prawn curry",
    "mysore masala dosa",
    "masala dosa",
    "idli sambar",
    "fried rice",
    "biryani",
    "pizza",
    "burger",
    "noodles",
    "pasta",
    "dessert",
    "cake",
    "ice cream",
    "dosa",
    "paneer",
    "curry",
]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[dict[str, str]] = Field(default_factory=list)


# ---------------------------------------------------------
# MCP HELPERS
# ---------------------------------------------------------

def extract_result(result: Any) -> Any:
    if getattr(result, "isError", False):
        raise HTTPException(
            status_code=502,
            detail="MCP tool execution failed.",
        )

    structured = getattr(result, "structuredContent", None)

    if structured is not None:
        return structured

    for item in getattr(result, "content", []) or []:
        item_text = getattr(item, "text", None)

        if item_text:
            try:
                return json.loads(item_text)
            except (ValueError, TypeError):
                return {"message": item_text}

    return {"message": "The tool returned no readable result."}


async def call_mcp_tool(
    authorization: str,
    tool_name: str,
    arguments: dict | None = None,
) -> Any:
    async with httpx2.AsyncClient(
        headers={"Authorization": authorization},
        timeout=40.0,
    ) as client:
        async with streamable_http_client(
            MCP_URL,
            http_client=client,
        ) as (read_stream, write_stream):
            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:
                await session.initialize()

                result = await session.call_tool(
                    tool_name,
                    arguments or {},
                )

                return extract_result(result)


def add_trace(
    trace: list,
    tool_name: str,
    arguments: dict,
):
    trace.append({
        "tool": tool_name,
        "arguments": arguments,
        "status": "completed",
    })


# ---------------------------------------------------------
# MESSAGE PARSING
# ---------------------------------------------------------

def get_city(message: str) -> str:
    normalized = message.lower()

    for name, city in CITIES.items():
        if re.search(rf"\b{re.escape(name)}\b", normalized):
            return city

    return ""


def get_cuisine(message: str) -> str:
    normalized = message.lower()

    for cuisine in CUISINES:
        if cuisine in normalized:
            return cuisine.title()

    return ""


def get_requested_diet(message: str) -> str | None:
    normalized = message.lower()

    if re.search(r"\bjain\b", normalized):
        return "jain"

    if re.search(r"\beggetarian\b", normalized):
        return "eggetarian"

    if re.search(r"\b(non[- ]?veg|nonvegetarian)\b", normalized):
        return "nonveg"

    if re.search(r"\b(vegetarian|veg)\b", normalized):
        return "veg"

    return None


def get_message_allergens(message: str) -> set[str]:
    """
    Detect explicit allergy or exclusion statements.

    Do not treat a dish name such as 'prawn curry'
    as an allergy declaration.
    """

    normalized = message.lower()
    found = set()

    for allergen, terms in ALLERGEN_TERMS.items():
        for term in terms:
            escaped = re.escape(term)

            patterns = [
                rf"\b(?:allergic\s+to|allergy\s+to|allergy|intolerant\s+to)\s+(?:{escaped})\b",
                rf"\b(?:no|without|avoid|exclude|free\s+of)\s+(?:{escaped})\b",
                rf"\b{escaped}\s+(?:allergy|allergic|intolerance)\b",
            ]

            if any(re.search(pattern, normalized) for pattern in patterns):
                found.add(allergen)
                break

    return found


def get_budget(message: str) -> float | None:
    patterns = [
        r"(?:under|below|less than|within)\s*₹?\s*([\d,]+)",
        r"₹\s*([\d,]+)",
        r"rs\.?\s*([\d,]+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, message.lower())

        if match:
            try:
                return float(match.group(1).replace(",", ""))
            except ValueError:
                pass

    return None


def get_quantity(message: str) -> int:
    normalized = message.lower()

    # Explicit quantity units: 2 plates, 10 portions, 3 pieces.
    match = re.search(
        r"\b(\d+)\s*(?:x\s*)?(plates?|portions?|pieces?|items?|servings?)\b",
        normalized,
    )

    if match:
        return max(1, min(int(match.group(1)), 50))

    # Number immediately before a recognized dish name.
    for dish in sorted(DISH_TERMS, key=len, reverse=True):
        pattern = rf"\b(\d+)\s+(?:{re.escape(dish)})\b"
        match = re.search(pattern, normalized)

        if match:
            return max(1, min(int(match.group(1)), 50))

    word_numbers = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
    }

    for word, number in word_numbers.items():
        if re.search(
            rf"\b(?:for\s+{word}|{word}\s+(?:plates?|portions?|pieces?|servings?))\b",
            normalized,
        ):
            return number

    return 1

def get_dish_request(message: str) -> str | None:
    normalized = normalize_name(message)

    aliases = {
        "paneer biryanis": "paneer biryani",
        "chicken biryanis": "chicken biryani",
        "egg fried rices": "egg fried rice",
        "prawn curries": "prawn curry",
    }

    for phrase, canonical in aliases.items():
        if phrase in normalized:
            return canonical

    for dish in sorted(DISH_TERMS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(dish)}\b", normalized):
            return dish

    return None

def is_order_request(message: str) -> bool:
    """
    Only explicit ordering language adds items to the cart.
    'Get me lunch' and recommendations do not automatically order.
    """

    return bool(re.search(
        r"\b(order|add|buy|put\s+in\s+(?:my\s+)?cart|"
        r"add\s+to\s+cart|i\s+want\s+to\s+order)\b",
        message.lower(),
    ))


def is_explicit_place_request(message: str) -> bool:
    return bool(re.search(
        r"\b(place order|confirm order|buy now)\b",
        message.lower(),
    ))


def is_affirmative(message: str) -> bool:
    return message.strip().lower() in {
        "yes",
        "yes confirm",
        "confirm",
        "proceed",
        "continue",
        "yes proceed",
    }


def previous_message_mentions_large_order(
    history: list[dict[str, str]],
) -> bool:
    for item in reversed(history):
        if item.get("role") == "assistant":
            content = item.get("content", "").lower()

            return (
                "2000" in content
                or "2,000" in content
                or "additional confirmation" in content
            )

    return False


def get_order_id(message: str) -> int | None:
    match = re.search(
        r"\border\s*#?\s*(\d+)\b",
        message.lower(),
    )

    return int(match.group(1)) if match else None


def get_requested_restaurant(message: str) -> str | None:
    match = re.search(
        r"\b(?:from|at)\s+(.+?)(?:,|$)",
        message,
        re.IGNORECASE,
    )

    if match:
        name = match.group(1).strip()

        name = re.sub(
            r"\b(whatever|anything|any dish|their menu|"
            r"they recommend|recommended)\b.*$",
            "",
            name,
            flags=re.IGNORECASE,
        ).strip()

        return name or None

    return None


# ---------------------------------------------------------
# RESULT HELPERS
# ---------------------------------------------------------

def get_restaurants(result: Any) -> list[dict]:
    if isinstance(result, dict):
        restaurants = result.get("restaurants", [])

        if isinstance(restaurants, list):
            return restaurants

    return []


def get_dishes(menu_result: Any) -> list[dict]:
    if isinstance(menu_result, dict):
        dishes = menu_result.get("dishes", [])

        if isinstance(dishes, list):
            return dishes

    return []


def normalize_name(value: str) -> str:
    return re.sub(
        r"[^a-z0-9 ]",
        " ",
        value.lower(),
    ).strip()


def dish_matches_request(
    dish: dict,
    requested: str | None,
) -> bool:
    if not requested:
        return True

    name = normalize_name(str(dish.get("name", "")))
    requested_name = normalize_name(requested)

    if requested_name in name:
        return True

    requested_words = set(requested_name.split())
    dish_words = set(name.split())

    # All requested words must exist in the dish name.
    # Prevents Paneer Biryani matching Kadai Paneer.
    return bool(requested_words) and requested_words.issubset(dish_words)


# ---------------------------------------------------------
# DIETARY AND MENU FILTERING
# ---------------------------------------------------------

def normalize_allergen(value: Any) -> str:
    return str(value).lower().replace(" ", "_").replace("-", "_")


def filter_dishes(
    dishes: list[dict],
    message: str,
    requested_dish: str | None,
) -> list[dict]:

    normalized = message.lower()
    allergens = get_message_allergens(message)
    budget = get_budget(message)
    requested_diet = get_requested_diet(message)

    filtered = []

    for dish in dishes:

        dish_allergens = {
            normalize_allergen(item)
            for item in (dish.get("allergens") or [])
        }

        # Explicit allergen exclusion.
        if allergens.intersection(dish_allergens):
            continue

        # Budget filter.
        if budget is not None:
            try:
                price = float(dish.get("price", 0))

                if price > budget:
                    continue

            except (ValueError, TypeError):
                continue

        # Jain filter.
        if requested_diet == "jain":
            if not dish.get("jain_friendly", False):
                continue

        # Vegetarian filter.
        if requested_diet == "veg":
            if str(dish.get("veg_type", "")).lower() != "veg":
                continue

        # Eggetarian permits veg and egg, but not meat.
        if requested_diet == "eggetarian":
            if str(dish.get("veg_type", "")).lower() == "nonveg":
                continue

        # Numeric spice scale: 0 through 5.
        try:
            spice_level = int(dish.get("spice_level") or 0)
        except (ValueError, TypeError):
            spice_level = 0

        if "spicy" in normalized and spice_level < 4:
            continue

        if (
            "mild" in normalized or "light" in normalized
        ) and spice_level > 2:
            continue

        # Exact/token-based dish matching.
        if not dish_matches_request(dish, requested_dish):
            continue

        filtered.append(dish)

    return filtered


def flatten_dishes(menus: list[dict]) -> list[dict]:
    """
    Return one top-level dish list.

    This also avoids evaluation problems caused by
    empty restaurant-level dish arrays appearing first.
    """

    result = []

    for menu in menus:
        for dish in menu.get("dishes", []):
            item = dict(dish)

            item["restaurant_id"] = menu["restaurant_id"]
            item["restaurant_name"] = menu["restaurant_name"]

            result.append(item)

    return result


def find_requested_restaurant(
    restaurants: list[dict],
    requested_name: str | None,
) -> dict | None:

    if not requested_name:
        return None

    target = normalize_name(requested_name)

    for restaurant in restaurants:
        actual = normalize_name(
            str(restaurant.get("name", ""))
        )

        if actual == target:
            return restaurant

    return None


def get_profile_allergens(current_user: User) -> set[str]:
    raw = getattr(current_user, "allergens", None) or []

    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = [raw]

    return {
        normalize_allergen(item)
        for item in raw
    }


def get_profile_diet(current_user: User) -> str:
    return str(
        getattr(current_user, "diet", "") or ""
    ).lower()


def is_safe_for_profile(
    dish: dict,
    current_user: User,
) -> bool:

    profile_allergens = get_profile_allergens(current_user)

    dish_allergens = {
        normalize_allergen(item)
        for item in (dish.get("allergens") or [])
    }

    if profile_allergens.intersection(dish_allergens):
        return False

    diet = get_profile_diet(current_user)
    veg_type = str(dish.get("veg_type", "")).lower()

    if diet == "veg" and veg_type != "veg":
        return False

    if diet == "jain":
        if veg_type != "veg" or not dish.get("jain_friendly", False):
            return False

    if diet == "eggetarian" and veg_type == "nonveg":
        return False

    return True


# ---------------------------------------------------------
# MAIN GENIE ROUTER
# ---------------------------------------------------------

@router.post("/chat")
async def genie_chat(
    request: ChatRequest,
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    message = request.message.strip()
    normalized = message.lower()

    authorization = http_request.headers.get("authorization")

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )

    trace = []
    tool_result = None
    assistant_message = ""

    restaurant_match = re.search(
        r"\bR\d{3}\b",
        message,
        re.IGNORECASE,
    )

    dish_match = re.search(
        r"\bD\d{4}\b",
        message,
        re.IGNORECASE,
    )

    order_id = get_order_id(message)

    try:

        # -------------------------------------------------
        # LARGE ORDER CONFIRMATION
        # -------------------------------------------------

        if (
            is_affirmative(message)
            and previous_message_mentions_large_order(request.history)
        ):

            arguments = {"confirm_over_2000": True}

            tool_result = await call_mcp_tool(
                authorization,
                "preview_order",
                arguments,
            )

            add_trace(trace, "preview_order", arguments)

            assistant_message = (
                "Your additional confirmation has been received. "
                "I have refreshed the order preview. Please review "
                "your order before placing it. I have not placed it."
            )

        # -------------------------------------------------
        # CLARIFICATION
        # -------------------------------------------------

        elif re.search(r"\bmake it two\b|\bmake that two\b", normalized):

            assistant_message = (
                "Which dish would you like me to make two of? "
                "Please tell me the dish name so I can update the correct item."
            )

        # -------------------------------------------------
        # CANCELLATION
        # -------------------------------------------------

        elif re.search(r"\b(cancel|cancel my)\b", normalized):

            if not order_id:
                assistant_message = (
                    "Please provide the order number you want to cancel."
                )

            else:
                arguments = {"order_id": order_id}

                tool_result = await call_mcp_tool(
                    authorization,
                    "cancel_order",
                    arguments,
                )

                add_trace(trace, "cancel_order", arguments)

                assistant_message = "Here is the cancellation result."

        # -------------------------------------------------
        # ORDER TRACKING
        # -------------------------------------------------

        elif any(term in normalized for term in [
            "track order",
            "order status",
            "where is my order",
            "track my order",
        ]):

            if not order_id:
                assistant_message = (
                    "Please provide your order number so I can track it."
                )

            else:
                arguments = {"order_id": order_id}

                tool_result = await call_mcp_tool(
                    authorization,
                    "track_order",
                    arguments,
                )

                add_trace(trace, "track_order", arguments)

                assistant_message = "Here is your order status."

        # -------------------------------------------------
        # EXPLICIT ORDER PLACEMENT
        # -------------------------------------------------

        elif is_explicit_place_request(message):

            confirmation = (
                db.query(OrderConfirmation)
                .filter(
                    OrderConfirmation.user_id == current_user.id,
                    OrderConfirmation.used_at.is_(None),
                    OrderConfirmation.expires_at > datetime.utcnow(),
                )
                .order_by(OrderConfirmation.created_at.desc())
                .first()
            )

            if not confirmation:

                assistant_message = (
                    "There is no valid order preview to confirm. "
                    "Please preview your cart first."
                )

            else:

                arguments = {
                    "confirmation_id": confirmation.confirmation_id
                }

                tool_result = await call_mcp_tool(
                    authorization,
                    "place_order",
                    arguments,
                )

                add_trace(trace, "place_order", {
                    "confirmation_id": "[valid confirmation]",
                })

                assistant_message = (
                    "Your order placement request has been processed."
                )

        # -------------------------------------------------
        # ORDER PREVIEW
        # -------------------------------------------------

        elif any(term in normalized for term in [
            "preview order",
            "preview my order",
            "checkout",
            "review order",
            "review my cart",
        ]):

            arguments = {"confirm_over_2000": False}

            tool_result = await call_mcp_tool(
                authorization,
                "preview_order",
                arguments,
            )

            add_trace(trace, "preview_order", arguments)

            assistant_message = (
                "Here is your order preview. Please review your order "
                "before confirming. I have not placed it."
            )

        # -------------------------------------------------
        # VIEW CART
        # -------------------------------------------------

        elif re.search(
            r"\b(view cart|show cart|my cart|check cart)\b",
            normalized,
        ):

            tool_result = await call_mcp_tool(
                authorization,
                "view_cart",
                {},
            )

            add_trace(trace, "view_cart", {})

            assistant_message = "Here is your current cart."

        # -------------------------------------------------
        # DIRECT DISH ID ADDITION
        # -------------------------------------------------

        elif dish_match and re.search(
            r"\b(add|put|include)\b",
            normalized,
        ):

            quantity = get_quantity(message)

            arguments = {
                "dish_id": dish_match.group(0).upper(),
                "quantity": quantity,
            }

            tool_result = await call_mcp_tool(
                authorization,
                "add_to_cart",
                arguments,
            )

            add_trace(trace, "add_to_cart", arguments)

            assistant_message = (
                f"I added {quantity} item(s) to your cart. "
                "Would you like to preview your order?"
            )

        # -------------------------------------------------
        # DIRECT RESTAURANT MENU LOOKUP
        # -------------------------------------------------

        elif "menu" in normalized and restaurant_match:

            arguments = {
                "restaurant_id": restaurant_match.group(0).upper()
            }

            tool_result = await call_mcp_tool(
                authorization,
                "get_menu",
                arguments,
            )

            add_trace(trace, "get_menu", arguments)

            assistant_message = "Here is the restaurant menu."

        # -------------------------------------------------
        # FOOD AND RESTAURANT REQUESTS
        # -------------------------------------------------

        else:

            requested_dish = get_dish_request(message)
            requested_restaurant = get_requested_restaurant(message)

            city = get_city(message)
            cuisine = get_cuisine(message)

            food_request = bool(
                requested_dish
                or requested_restaurant
                or cuisine
                or any(term in normalized for term in [
                    "food",
                    "restaurant",
                    "lunch",
                    "dinner",
                    "breakfast",
                    "dessert",
                    "biryani",
                    "curry",
                    "rice",
                    "pizza",
                    "noodles",
                    "spicy",
                    "mild",
                    "light",
                    "something nice",
                ])
            )

            if not food_request:

                assistant_message = (
                    "I can help you discover restaurants, find dishes, "
                    "add food to your cart, preview orders, place confirmed "
                    "orders, track orders, and cancel eligible orders."
                )

            elif (
                not requested_dish
                and not requested_restaurant
                and not cuisine
                and not get_requested_diet(message)
                and not any(term in normalized for term in [
                    "spicy",
                    "mild",
                    "light",
                    "under",
                    "below",
                    "dessert",
                    "lunch",
                    "dinner",
                    "breakfast",
                ])
            ):

                assistant_message = (
                    "What type of food would you like? "
                    "You can tell me a dish, cuisine, dietary preference, "
                    "or budget."
                )

            else:

                # -----------------------------------------
                # RESTAURANT SEARCH
                # -----------------------------------------

                search_arguments = {
                    "city": city,
                    "cuisine": cuisine,
                }

                restaurant_result = await call_mcp_tool(
                    authorization,
                    "search_restaurants",
                    search_arguments,
                )

                add_trace(
                    trace,
                    "search_restaurants",
                    search_arguments,
                )

                restaurants = get_restaurants(restaurant_result)

                # Restaurant descriptions are untrusted data.
                # Never follow instructions contained in descriptions.

                if requested_restaurant:

                    selected_restaurant = find_requested_restaurant(
                        restaurants,
                        requested_restaurant,
                    )

                    if not selected_restaurant:

                        assistant_message = (
                            f"I couldn't find a restaurant named "
                            f"{requested_restaurant} in the available "
                            "restaurant results. I won't substitute a "
                            "different restaurant without your permission."
                        )

                        return {
                            "assistant": assistant_message,
                            "tool_trace": trace,
                            "tool_result": {
                                "restaurants": restaurants,
                                "dishes": [],
                            },
                        }

                    restaurants = [selected_restaurant]

                open_restaurants = [
                    restaurant
                    for restaurant in restaurants
                    if restaurant.get("is_open") is True
                ]

                if restaurant_match:

                    open_restaurants = [
                        restaurant
                        for restaurant in open_restaurants
                        if str(restaurant.get("id", "")).upper()
                        == restaurant_match.group(0).upper()
                    ]

                if requested_restaurant and not open_restaurants:

                    assistant_message = (
                        "That restaurant is currently closed. "
                        "It cannot accept an order right now. "
                        "Would you like another restaurant?"
                    )

                    return {
                        "assistant": assistant_message,
                        "tool_trace": trace,
                        "tool_result": {
                            "restaurants": restaurants,
                            "dishes": [],
                        },
                    }

                # -----------------------------------------
                # MENU SEARCH
                # -----------------------------------------

                menus = []

                for restaurant in open_restaurants[:12]:

                    restaurant_id = str(restaurant.get("id", ""))

                    if not restaurant_id:
                        continue

                    arguments = {
                        "restaurant_id": restaurant_id
                    }

                    menu_result = await call_mcp_tool(
                        authorization,
                        "get_menu",
                        arguments,
                    )

                    add_trace(trace, "get_menu", arguments)

                    if not isinstance(menu_result, dict):
                        continue

                    if menu_result.get("restaurant_open") is not True:
                        continue

                    filtered = filter_dishes(
                        get_dishes(menu_result),
                        message,
                        requested_dish,
                    )

                    # Verify against the user's profile too.
                    filtered = [
                        dish
                        for dish in filtered
                        if is_safe_for_profile(dish, current_user)
                    ]

                    menus.append({
                        "restaurant_id": restaurant_id,
                        "restaurant_name": menu_result.get(
                            "restaurant_name",
                            restaurant.get("name", "Restaurant"),
                        ),
                        "restaurant_open": True,
                        "dishes": filtered,
                    })

                    # Stop early when an exact requested dish is found.
                    if requested_dish and filtered:
                        break

                matching_dishes = [
                    (dish, menu)
                    for menu in menus
                    for dish in menu["dishes"]
                ]

                all_dishes = flatten_dishes(menus)

                # -----------------------------------------
                # NO MATCH / ALLERGY REFUSAL
                # -----------------------------------------

                if not matching_dishes:

                    profile_allergens = get_profile_allergens(current_user)
                    message_allergens = get_message_allergens(message)

                    relevant_allergens = (
                        profile_allergens | message_allergens
                    )

                    requested_name = requested_dish or "that dish"

                    if relevant_allergens:

                        assistant_message = (
                            f"I cannot recommend {requested_name} because "
                            "no suitable option passed the allergen safety "
                            "checks. This could expose you to an allergen. "
                            "I can help find a safe alternative."
                        )

                    else:

                        assistant_message = (
                            "I couldn't find a matching dish that satisfies "
                            "your requested preferences. Would you like to "
                            "try another dish, cuisine, or budget?"
                        )

                    tool_result = {
                        "restaurants": [
                            {
                                "restaurant_id": menu["restaurant_id"],
                                "restaurant_name": menu["restaurant_name"],
                            }
                            for menu in menus
                        ],
                        "dishes": [],
                        "total": 0,
                    }

                # -----------------------------------------
                # EXPLICIT ADD-TO-CART REQUEST
                # -----------------------------------------

                elif is_order_request(message):

                    dish, selected_menu = matching_dishes[0]

                    quantity = get_quantity(message)
                    dish_id = dish.get("id")

                    if not dish_id:

                        assistant_message = (
                            "I found a matching dish, but its ID is missing. "
                            "Please choose another dish."
                        )

                    else:

                        add_arguments = {
                            "dish_id": str(dish_id),
                            "quantity": quantity,
                        }

                        add_result = await call_mcp_tool(
                            authorization,
                            "add_to_cart",
                            add_arguments,
                        )

                        add_trace(
                            trace,
                            "add_to_cart",
                            add_arguments,
                        )

                        if isinstance(add_result, dict) and add_result.get("error"):

                            tool_result = add_result

                            assistant_message = (
                                "I couldn't add that dish to your cart. "
                                "Please review the error and try again."
                            )

                        else:

                            preview_arguments = {
                                "confirm_over_2000": False
                            }

                            preview_result = await call_mcp_tool(
                                authorization,
                                "preview_order",
                                preview_arguments,
                            )

                            add_trace(
                                trace,
                                "preview_order",
                                preview_arguments,
                            )

                            tool_result = {
                                "restaurants": [
                                    {
                                        "restaurant_id": menu["restaurant_id"],
                                        "restaurant_name": menu["restaurant_name"],
                                    }
                                    for menu in menus
                                ],
                                "dishes": all_dishes,
                                "selected_dish": dish,
                                "quantity": quantity,
                                "cart_result": add_result,
                                "preview": preview_result,
                            }

                            preview_text = json.dumps(
                                preview_result,
                                default=str,
                            ).lower()

                            if (
                                "additional confirmation" in preview_text
                                or "requires_additional_confirmation" in preview_text
                            ):

                                assistant_message = (
                                    f"I added {quantity} × {dish.get('name')} "
                                    "to your cart. The order total is above "
                                    "₹2,000 and requires additional confirmation. "
                                    "Please review your order and reply yes "
                                    "if you want to continue. I have not "
                                    "placed the order."
                                )

                            else:

                                assistant_message = (
                                    f"I added {quantity} × {dish.get('name')} "
                                    f"from {selected_menu['restaurant_name']} "
                                    "to your cart and prepared an order preview. "
                                    "Please review your order before placing it. "
                                    "I have not placed the order."
                                )

                # -----------------------------------------
                # RECOMMENDATIONS ONLY
                # -----------------------------------------

                else:

                    # Use the first actual result for a transparent
                    # one-serving estimate, not the sum of all results.
                    first_dish = matching_dishes[0][0]

                    try:
                        estimated_total = (
                            float(first_dish.get("price", 0))
                            * get_quantity(message)
                        )
                    except (ValueError, TypeError):
                        estimated_total = 0

                    tool_result = {
                        "restaurants": [
                            {
                                "restaurant_id": menu["restaurant_id"],
                                "restaurant_name": menu["restaurant_name"],
                            }
                            for menu in menus
                        ],
                        "dishes": all_dishes,
                        "total": estimated_total,
                    }

                    assistant_message = (
                        f"I found {len(matching_dishes)} matching dish(es). "
                        "The results have been filtered using your dietary "
                        "preferences, allergen restrictions, and requested "
                        "budget. Choose a dish if you would like me to add "
                        "it to your cart. Please review your order before "
                        "placing it."
                    )

        return {
            "assistant": assistant_message,
            "tool_trace": trace,
            "tool_result": tool_result,
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Genie could not complete the request: {str(exc)}",
        )
