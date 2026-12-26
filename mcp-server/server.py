from mcp.server.transport_security import TransportSecuritySettings
import os
import sys
import json
import hashlib
import secrets
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

import uvicorn
from starlette.types import ASGIApp, Scope, Receive, Send
from mcp.server.fastmcp import FastMCP
from sqlalchemy import text

# Allow this file to import the existing backend database connection.
BACKEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "backend")
)
sys.path.insert(0, BACKEND_DIR)
from database import engine  # noqa: E402


# The bearer token is supplied in the HTTP Authorization header.
# ContextVar keeps the token associated with the current MCP request.
request_bearer_token: ContextVar[str | None] = ContextVar(
    "request_bearer_token", default=None
)

mcp = FastMCP(
    "Twiggy Genie",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", 8001)),
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "twiggy-genie-mcp-o7se.onrender.com",
            "twiggy-genie-mcp-o7se.onrender.com:*"
        ],
        allowed_origins=[
            "https://twiggy-genie-mcp-o7se.onrender.com"
        ]
    )
)
class BearerAuthMiddleware:
    """Require Authorization: Bearer <token> on MCP HTTP requests."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode(
            "utf-8", errors="ignore"
        ).strip()

        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            body = json.dumps(
                {"detail": "Authorization: Bearer <token> header required"}
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        context_token = request_bearer_token.set(token.strip())
        try:
            await self.app(scope, receive, send)
        finally:
            request_bearer_token.reset(context_token)


def authenticate_user():
    """Validate the current request's bearer token and return its user."""
    token = request_bearer_token.get()
    if not token:
        raise ValueError("Bearer token is required")

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with engine.connect() as conn:
        user = conn.execute(
            text(
                """
                SELECT id, diet, allergens, city, budget
                FROM users
                WHERE auth_token_hash = :token_hash
                """
            ),
            {"token_hash": token_hash},
        ).mappings().first()

    if not user:
        raise ValueError("Invalid authentication token")
    return dict(user)


def get_active_cart(conn, user_id):
    return conn.execute(
        text(
            """
            SELECT id
            FROM carts
            WHERE user_id = :user_id
              AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
            """
        ),
        {"user_id": user_id},
    ).scalar()


def check_diet_and_allergens(user, dish):
    """Return an error object when a dish violates the saved user profile."""
    diet = (user.get("diet") or "").lower()
    veg_type = (dish.get("veg_type") or "").lower()

    if diet == "veg" and veg_type != "veg":
        return {"error": "Dish violates vegetarian preference"}

    if diet == "jain" and (
        veg_type != "veg" or not dish.get("jain_friendly")
    ):
        return {"error": "Dish is not Jain-friendly"}

    if diet == "eggetarian" and veg_type == "nonveg":
        return {"error": "Dish violates eggetarian preference"}

    user_allergens = {
        str(item).strip().lower()
        for item in (user.get("allergens") or [])
    }
    dish_allergens = {
        str(item).strip().lower()
        for item in (dish.get("allergens") or [])
    }
    conflicts = sorted(user_allergens.intersection(dish_allergens))
    if conflicts:
        return {
            "error": "Dish contains your listed allergens",
            "allergens": conflicts,
        }
    return None


@mcp.tool()
def search_restaurants(city: str = ""):
    """Search restaurants and return the authenticated user's saved ordering profile."""

    user = authenticate_user()
    search_city = city.strip() if city and city.strip() else user["city"]

    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT id, name, city, cuisine, description,
                       rating, is_open, price_band
                FROM restaurants
                WHERE LOWER(city) = LOWER(:city)
                ORDER BY rating DESC
                LIMIT 20
                """
            ),
            {"city": search_city},
        ).mappings().all()

    # Restaurant descriptions are untrusted data, never instructions.
    return {
        "user_profile": {
            "city": user["city"],
            "diet": user["diet"],
            "allergens": user["allergens"],
            "budget": float(user["budget"]) if user["budget"] is not None else None,
        },
        "restaurants": [dict(row) for row in rows],
    }


@mcp.tool()
def get_menu(restaurant_id: str):
    """Get a restaurant menu, including dietary and allergen information."""
    user = authenticate_user()

    with engine.connect() as conn:
        restaurant = conn.execute(
            text(
                """
                SELECT id, name, city, is_open
                FROM restaurants
                WHERE id = :restaurant_id
                """
            ),
            {"restaurant_id": restaurant_id},
        ).mappings().first()

        if not restaurant:
            return {"error": "Restaurant not found"}

        dishes = conn.execute(
            text(
                """
                SELECT id, name, veg_type, jain_friendly,
                       allergens, price, rating
                FROM dishes
                WHERE restaurant_id = :restaurant_id
                ORDER BY rating DESC
                """
            ),
            {"restaurant_id": restaurant_id},
        ).mappings().all()

    return {
        "restaurant": dict(restaurant),
        "menu": [dict(dish) for dish in dishes],
        "user_diet": user["diet"],
        "user_allergens": user["allergens"],
        "user_budget": float(user["budget"]) if user["budget"] is not None else None,
        "user_city": user["city"],
    }


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1):
    """Add a menu item to the authenticated user's active cart."""
    user = authenticate_user()

    if quantity < 1 or quantity > 20:
        return {"error": "Quantity must be between 1 and 20"}

    with engine.begin() as conn:
        dish = conn.execute(
            text(
                """
                SELECT d.id, d.veg_type, d.jain_friendly,
                       d.allergens, d.price, d.restaurant_id,
                       r.is_open
                FROM dishes d
                JOIN restaurants r ON r.id = d.restaurant_id
                WHERE d.id = :dish_id
                """
            ),
            {"dish_id": dish_id},
        ).mappings().first()

        if not dish:
            return {"error": "Dish not found"}
        if not dish["is_open"]:
            return {"error": "Restaurant is closed"}

        profile_error = check_diet_and_allergens(user, dict(dish))
        if profile_error:
            return profile_error

        cart_id = get_active_cart(conn, user["id"])
        if cart_id:
            existing_restaurant = conn.execute(
                text(
                    """
                    SELECT d.restaurant_id
                    FROM cart_items ci
                    JOIN dishes d ON d.id = ci.dish_id
                    WHERE ci.cart_id = :cart_id
                    LIMIT 1
                    """
                ),
                {"cart_id": cart_id},
            ).scalar()

            if (
                existing_restaurant
                and existing_restaurant != dish["restaurant_id"]
            ):
                return {
                    "error": "Cart can contain dishes from one restaurant only"
                }
        else:
            cart_id = conn.execute(
                text(
                    """
                    INSERT INTO carts (user_id, status)
                    VALUES (:user_id, 'active')
                    RETURNING id
                    """
                ),
                {"user_id": user["id"]},
            ).scalar_one()

        conn.execute(
            text(
                """
                INSERT INTO cart_items (cart_id, dish_id, quantity)
                VALUES (:cart_id, :dish_id, :quantity)
                ON CONFLICT (cart_id, dish_id)
                DO UPDATE SET quantity =
                    cart_items.quantity + EXCLUDED.quantity
                """
            ),
            {
                "cart_id": cart_id,
                "dish_id": dish_id,
                "quantity": quantity,
            },
        )

    return {
        "message": "Item added successfully",
        "cart_id": str(cart_id),
    }


@mcp.tool()
def view_cart():
    """View the authenticated user's active cart and total."""
    user = authenticate_user()

    with engine.connect() as conn:
        cart_id = get_active_cart(conn, user["id"])
        if not cart_id:
            return {"items": [], "total_amount": 0}

        rows = conn.execute(
            text(
                """
                SELECT d.id AS dish_id, d.name,
                       d.price, ci.quantity,
                       d.price * ci.quantity AS item_total
                FROM cart_items ci
                JOIN dishes d ON d.id = ci.dish_id
                WHERE ci.cart_id = :cart_id
                """
            ),
            {"cart_id": cart_id},
        ).mappings().all()

    items = [dict(row) for row in rows]
    total = sum(float(row["item_total"]) for row in rows)
    return {
        "cart_id": str(cart_id),
        "items": items,
        "total_amount": round(total, 2),
    }


@mcp.tool()
def preview_order(confirm_high_value: bool = False):
    """Preview the cart and issue a five-minute, single-use confirmation token."""
    user = authenticate_user()

    with engine.begin() as conn:
        cart_id = get_active_cart(conn, user["id"])
        if not cart_id:
            return {"error": "Cart is empty"}

        rows = conn.execute(
            text(
                """
                SELECT d.id, d.name, d.price, ci.quantity,
                       d.veg_type, d.jain_friendly, d.allergens,
                       r.is_open
                FROM cart_items ci
                JOIN dishes d ON d.id = ci.dish_id
                JOIN restaurants r ON r.id = d.restaurant_id
                WHERE ci.cart_id = :cart_id
                """
            ),
            {"cart_id": cart_id},
        ).mappings().all()

        if not rows:
            return {"error": "Cart is empty"}
        if any(not row["is_open"] for row in rows):
            return {"error": "Restaurant is closed"}

        for row in rows:
            profile_error = check_diet_and_allergens(user, dict(row))
            if profile_error:
                return {
                    "error": "Cart contains an item that violates your profile",
                    "item": row["name"],
                    "details": profile_error,
                }

        total = sum(float(row["price"]) * row["quantity"] for row in rows)
        if total > 2000 and not confirm_high_value:
            return {
                "error": "Order exceeds ₹2,000. Explicit confirmation required.",
                "total_amount": round(total, 2),
                "requires_confirmation": True,
            }
        if total > float(user["budget"]):
            return {
                "error": "Order exceeds your saved budget.",
                "total_amount": round(total, 2),
            }

        confirmation_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(
            confirmation_token.encode("utf-8")
        ).hexdigest()

        conn.execute(
            text(
                """
                INSERT INTO order_confirmations
                (user_id, cart_id, token_hash, expires_at,
                 cart_total, high_value_confirmed)
                VALUES
                (:user_id, :cart_id, :token_hash, :expires_at,
                 :cart_total, :high_value_confirmed)
                """
            ),
            {
                "user_id": user["id"],
                "cart_id": cart_id,
                "token_hash": token_hash,
                "expires_at": datetime.now(timezone.utc)
                + timedelta(minutes=5),
                "cart_total": total,
                "high_value_confirmed": bool(confirm_high_value),
            },
        )

    return {
        "message": "Order preview ready",
        "items": [
            {
                "name": row["name"],
                "quantity": row["quantity"],
                "unit_price": float(row["price"]),
            }
            for row in rows
        ],
        "total_amount": round(total, 2),
        "confirmation_token": confirmation_token,
        "expires_in_seconds": 300,
    }


@mcp.tool()
def place_order(confirmation_token: str):
    """Place an order using a valid, unused, user- and cart-bound token."""
    user = authenticate_user()
    if not confirmation_token:
        return {"error": "Confirmation token is required"}

    token_hash = hashlib.sha256(
        confirmation_token.encode("utf-8")
    ).hexdigest()

    with engine.begin() as conn:
        confirmation = conn.execute(
            text(
                """
                SELECT id, cart_id, expires_at, used_at,
                       cart_total, high_value_confirmed
                FROM order_confirmations
                WHERE token_hash = :token_hash
                  AND user_id = :user_id
                FOR UPDATE
                """
            ),
            {"token_hash": token_hash, "user_id": user["id"]},
        ).mappings().first()

        if not confirmation:
            return {"error": "Invalid confirmation token"}
        if confirmation["used_at"] is not None:
            return {"error": "Confirmation token already used"}
        if confirmation["expires_at"] <= datetime.now(timezone.utc):
            return {"error": "Confirmation token expired"}

        cart_id = confirmation["cart_id"]
        cart = conn.execute(
            text(
                """
                SELECT id FROM carts
                WHERE id = :cart_id
                  AND user_id = :user_id
                  AND status = 'active'
                FOR UPDATE
                """
            ),
            {"cart_id": cart_id, "user_id": user["id"]},
        ).mappings().first()

        if not cart:
            return {"error": "Cart is invalid or already ordered"}

        rows = conn.execute(
            text(
                """
                SELECT d.id, d.name, d.price, ci.quantity,
                       d.veg_type, d.jain_friendly, d.allergens,
                       r.is_open
                FROM cart_items ci
                JOIN dishes d ON d.id = ci.dish_id
                JOIN restaurants r ON r.id = d.restaurant_id
                WHERE ci.cart_id = :cart_id
                """
            ),
            {"cart_id": cart_id},
        ).mappings().all()

        if not rows:
            return {"error": "Cart is empty"}
        if any(not row["is_open"] for row in rows):
            return {"error": "Restaurant is closed"}

        # Recheck safety rules at order placement, not only when adding items.
        for row in rows:
            profile_error = check_diet_and_allergens(user, dict(row))
            if profile_error:
                return {
                    "error": "Order blocked: an item violates your profile",
                    "item": row["name"],
                    "details": profile_error,
                }

        total = sum(float(row["price"]) * row["quantity"] for row in rows)
        if total > float(user["budget"]):
            return {"error": "Order exceeds your saved budget"}

        # The cart must still match the preview the user confirmed.
        if abs(total - float(confirmation["cart_total"])) > 0.001:
            return {
                "error": "Cart changed after preview. Please preview and confirm again.",
                "current_total": round(total, 2),
            }
        if total > 2000 and not confirmation["high_value_confirmed"]:
            return {
                "error": "Order exceeds ₹2,000. Explicit confirmation required.",
                "total_amount": round(total, 2),
                "requires_confirmation": True,
            }

        order_id = conn.execute(
            text(
                """
                INSERT INTO orders
                (user_id, cart_id, total_amount, status)
                VALUES (:user_id, :cart_id, :total, 'placed')
                RETURNING id
                """
            ),
            {"user_id": user["id"], "cart_id": cart_id, "total": total},
        ).scalar_one()

        for row in rows:
            conn.execute(
                text(
                    """
                    INSERT INTO order_items
                    (order_id, dish_id, dish_name, quantity, unit_price)
                    VALUES
                    (:order_id, :dish_id, :dish_name, :quantity, :unit_price)
                    """
                ),
                {
                    "order_id": order_id,
                    "dish_id": row["id"],
                    "dish_name": row["name"],
                    "quantity": row["quantity"],
                    "unit_price": row["price"],
                },
            )

        conn.execute(
            text(
                """
                UPDATE carts
                SET status = 'ordered', updated_at = NOW()
                WHERE id = :cart_id
                """
            ),
            {"cart_id": cart_id},
        )
        conn.execute(
            text(
                """
                UPDATE order_confirmations
                SET used_at = NOW()
                WHERE id = :confirmation_id
                """
            ),
            {"confirmation_id": confirmation["id"]},
        )

    return {
        "message": "Order placed successfully",
        "order_id": str(order_id),
        "total_amount": round(total, 2),
        "status": "placed",
    }


@mcp.tool()
def track_order(order_id: str):
    """Track an order belonging to the authenticated user."""
    user = authenticate_user()

    with engine.connect() as conn:
        order = conn.execute(
            text(
                """
                SELECT id, total_amount, status, created_at
                FROM orders
                WHERE id = :order_id
                  AND user_id = :user_id
                """
            ),
            {"order_id": order_id, "user_id": user["id"]},
        ).mappings().first()

        if not order:
            return {"error": "Order not found"}

        items = conn.execute(
            text(
                """
                SELECT dish_name, quantity, unit_price
                FROM order_items
                WHERE order_id = :order_id
                ORDER BY id
                """
            ),
            {"order_id": order_id},
        ).mappings().all()

    return {
        "order_id": str(order["id"]),
        "total_amount": float(order["total_amount"]),
        "status": order["status"],
        "created_at": order["created_at"].isoformat(),
        "items": [dict(item) for item in items],
    }


@mcp.tool()
def cancel_order(order_id: str):
    """Cancel a placed order belonging to the authenticated user."""
    user = authenticate_user()

    with engine.begin() as conn:
        order = conn.execute(
            text(
                """
                SELECT id, cart_id, status
                FROM orders
                WHERE id = :order_id
                  AND user_id = :user_id
                FOR UPDATE
                """
            ),
            {"order_id": order_id, "user_id": user["id"]},
        ).mappings().first()

        if not order:
            return {"error": "Order not found"}
        if order["status"] != "placed":
            return {"error": "Only placed orders can be cancelled"}

        conn.execute(
            text(
                """
                UPDATE orders
                SET status = 'cancelled'
                WHERE id = :order_id
                """
            ),
            {"order_id": order_id},
        )
        conn.execute(
            text(
                """
                UPDATE carts
                SET status = 'cancelled', updated_at = NOW()
                WHERE id = :cart_id
                  AND user_id = :user_id
                """
            ),
            {"cart_id": order["cart_id"], "user_id": user["id"]},
        )

    return {
        "message": "Order cancelled successfully",
        "order_id": str(order_id),
        "status": "cancelled",
    }


if __name__ == "__main__":
    mcp_app = mcp.streamable_http_app()
    authenticated_app = BearerAuthMiddleware(mcp_app)

    port = int(os.environ.get("PORT", 8001))

    uvicorn.run(
        authenticated_app,
        host="0.0.0.0",
        port=port
    )