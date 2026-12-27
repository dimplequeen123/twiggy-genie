
import os
from typing import Any

import httpx

from mcp.server import MCPServer
from mcp.server.mcpserver import Context


API_BASE_URL = os.getenv(
    "TWIGGY_API_BASE_URL",
    "http://127.0.0.1:8080",
).rstrip("/")

mcp = MCPServer("Twiggy Genie")


async def api_request(
    ctx: Context,
    method: str,
    endpoint: str,
    params: dict | None = None,
    body: dict | None = None,
) -> Any:
    """Call Twiggy API using the authenticated user's JWT."""

    headers = ctx.headers or {}

    authorization = (
        headers.get("authorization")
        or headers.get("Authorization")
    )

    if not authorization:
        return {
            "error": "Authentication required. Provide a Bearer token."
        }

    if not authorization.lower().startswith("bearer "):
        return {
            "error": "Invalid authorization format. Use Bearer token."
        }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.request(
                method=method,
                url=f"{API_BASE_URL}{endpoint}",
                headers={
                    "Authorization": authorization,
                },
                params=params,
                json=body,
            )

            try:
                result = response.json()
            except ValueError:
                result = {"message": response.text}

            if response.is_error:
                return {
                    "error": result,
                    "status_code": response.status_code,
                }

            return result

        except httpx.RequestError:
            return {
                "error": "Unable to connect to Twiggy Commerce API."
            }


@mcp.tool()
async def search_restaurants(
    ctx: Context,
    city: str = "",
    cuisine: str = "",
) -> dict:
    """Search restaurants by city and optional cuisine."""

    params = {}

    if city:
        params["city"] = city

    if cuisine:
        params["cuisine"] = cuisine

    return await api_request(
        ctx,
        "GET",
        "/api/restaurants/search",
        params=params,
    )


@mcp.tool()
async def get_menu(
    ctx: Context,
    restaurant_id: str,
) -> dict:
    """Get a restaurant menu filtered by the user's dietary profile and allergens."""

    return await api_request(
        ctx,
        "GET",
        f"/api/restaurants/{restaurant_id}/menu",
    )


@mcp.tool()
async def add_to_cart(
    ctx: Context,
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """Add a dish to the authenticated user's cart."""

    if quantity < 1 or quantity > 50:
        return {"error": "Quantity must be between 1 and 50."}

    return await api_request(
        ctx,
        "POST",
        "/api/cart/items",
        body={
            "dish_id": dish_id,
            "quantity": quantity,
        },
    )


@mcp.tool()
async def view_cart(
    ctx: Context,
) -> dict:
    """View the authenticated user's shopping cart."""

    return await api_request(
        ctx,
        "GET",
        "/api/cart/",
    )


@mcp.tool()
async def preview_order(
    ctx: Context,
    confirm_over_2000: bool = False,
) -> dict:
    """Preview the order. If the total exceeds ₹2,000, ask the user for explicit confirmation before calling again with confirm_over_2000=true."""

    return await api_request(
        ctx,
        "POST",
        "/api/orders/preview",
        body={
            "confirm_over_2000": confirm_over_2000,
        },
    )


@mcp.tool()
async def place_order(
    ctx: Context,
    confirmation_id: str,
) -> dict:
    """Place an order using a valid, unexpired, unused confirmation ID from the latest order preview. Never invent a confirmation ID."""

    if not confirmation_id.strip():
        return {"error": "A valid confirmation ID is required."}

    return await api_request(
        ctx,
        "POST",
        "/api/orders/place",
        body={
            "confirmation_id": confirmation_id,
        },
    )


@mcp.tool()
async def track_order(
    ctx: Context,
    order_id: int,
) -> dict:
    """Track an order belonging to the authenticated user."""

    return await api_request(
        ctx,
        "GET",
        f"/api/orders/{order_id}",
    )


@mcp.tool()
async def cancel_order(
    ctx: Context,
    order_id: int,
) -> dict:
    """Cancel an eligible order belonging to the authenticated user."""

    return await api_request(
        ctx,
        "POST",
        f"/api/orders/{order_id}/cancel",
    )


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=int(os.getenv("MCP_PORT", "8001")),
        json_response=True,
        stateless_http=True,
    )
