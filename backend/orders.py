import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text

from database import engine
from auth import get_current_user


router = APIRouter()


class OrderPreviewRequest(BaseModel):
    confirm_high_value: bool = False


class PlaceOrderRequest(BaseModel):
    confirmation_token: str


def _normalise_list(value):
    """Return JSON/array values as a safe list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return []


def _profile_error(user, item):
    """Recheck dietary and allergen rules at preview and placement."""
    diet = str(user.get("diet") or "").strip().lower()
    veg_type = str(item.get("veg_type") or "").strip().lower()

    if diet == "veg" and veg_type != "veg":
        return "This dish does not match your vegetarian preference."

    if diet == "jain" and (
        veg_type != "veg" or not bool(item.get("jain_friendly"))
    ):
        return "This dish is not suitable for your Jain preference."

    if diet == "eggetarian" and veg_type == "nonveg":
        return "This dish does not match your eggetarian preference."

    user_allergens = {
        str(value).strip().lower()
        for value in _normalise_list(user.get("allergens"))
    }
    dish_allergens = {
        str(value).strip().lower()
        for value in _normalise_list(item.get("allergens"))
    }
    conflicts = sorted(user_allergens.intersection(dish_allergens))

    if conflicts:
        return "This dish contains your listed allergen(s): " + ", ".join(conflicts)

    return None


def _load_cart_items(conn, cart_id):
    return conn.execute(
        text("""
            SELECT
                d.id AS dish_id,
                d.name,
                d.price,
                ci.quantity,
                d.veg_type,
                d.jain_friendly,
                d.allergens,
                d.restaurant_id,
                r.name AS restaurant_name,
                r.is_open
            FROM cart_items ci
            JOIN dishes d ON d.id = ci.dish_id
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE ci.cart_id = :cart_id
            ORDER BY d.name
        """),
        {"cart_id": cart_id}
    ).mappings().all()


def _validate_cart(user, items):
    if not items:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    if any(not item["is_open"] for item in items):
        raise HTTPException(
            status_code=400,
            detail="The restaurant is currently closed"
        )

    for item in items:
        error = _profile_error(user, dict(item))
        if error:
            raise HTTPException(status_code=400, detail=error)

    total = sum(float(item["price"]) * int(item["quantity"]) for item in items)

    if total > float(user["budget"]):
        raise HTTPException(
            status_code=400,
            detail="Order exceeds your saved budget."
        )

    return total


@router.post("/api/orders/preview")
def preview_order(
    request: OrderPreviewRequest,
    user: dict = Depends(get_current_user)
):
    try:
        with engine.begin() as conn:
            cart = conn.execute(
                text("""
                    SELECT id
                    FROM carts
                    WHERE user_id = :user_id
                      AND status = 'active'
                    ORDER BY created_at DESC
                    LIMIT 1
                    FOR UPDATE
                """),
                {"user_id": user["id"]}
            ).mappings().first()

            if not cart:
                raise HTTPException(
                    status_code=400,
                    detail="Your cart is empty"
                )

            cart_id = cart["id"]
            items = _load_cart_items(conn, cart_id)
            total = _validate_cart(user, items)

            # Orders above ₹2,000 require a separate high-value acknowledgement
            # before a confirmation token is created.
            if total > 2000 and not request.confirm_high_value:
                return {
                    "message": "This order exceeds ₹2,000. Please confirm before proceeding.",
                    "total_amount": round(total, 2),
                    "requires_additional_confirmation": True,
                    "confirmation_token": None
                }

            confirmation_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(
                confirmation_token.encode("utf-8")
            ).hexdigest()
            expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)

            conn.execute(
                text("""
                    INSERT INTO order_confirmations
                    (user_id, cart_id, token_hash, expires_at,
                     cart_total, high_value_confirmed, user_confirmed_at)
                    VALUES
                    (:user_id, :cart_id, :token_hash, :expires_at,
                     :cart_total, :high_value_confirmed, NULL)
                """),
                {
                    "user_id": user["id"],
                    "cart_id": cart_id,
                    "token_hash": token_hash,
                    "expires_at": expires_at,
                    "cart_total": total,
                    "high_value_confirmed": bool(
                        request.confirm_high_value
                    )
                }
            )

            return {
                "message": "Order preview generated. Review the details and confirm to place your order.",
                "cart_id": str(cart_id),
                "items": [
                    {
                        "dish_id": str(item["dish_id"]),
                        "name": item["name"],
                        "quantity": int(item["quantity"]),
                        "unit_price": float(item["price"]),
                        "restaurant": item["restaurant_name"]
                    }
                    for item in items
                ],
                "total_amount": round(total, 2),
                "requires_additional_confirmation": False,
                "confirmation_token": confirmation_token,
                "expires_in_seconds": 300
            }

    except HTTPException:
        raise
    except Exception as error:
        print("Order preview error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to preview order"
        )


@router.post("/api/orders/place")
def place_order(
    request: PlaceOrderRequest,
    user: dict = Depends(get_current_user)
):
    try:
        if not request.confirmation_token.strip():
            raise HTTPException(
                status_code=400,
                detail="Confirmation token is required"
            )

        token_hash = hashlib.sha256(
            request.confirmation_token.encode("utf-8")
        ).hexdigest()

        with engine.begin() as conn:
            confirmation = conn.execute(
                text("""
                    SELECT
                        id,
                        cart_id,
                        expires_at,
                        used_at,
                        cart_total,
                        high_value_confirmed,
                        user_confirmed_at
                    FROM order_confirmations
                    WHERE token_hash = :token_hash
                      AND user_id = :user_id
                    FOR UPDATE
                """),
                {
                    "token_hash": token_hash,
                    "user_id": user["id"]
                }
            ).mappings().first()

            if not confirmation:
                raise HTTPException(
                    status_code=401,
                    detail="Invalid confirmation token"
                )

            if confirmation["used_at"] is not None:
                raise HTTPException(
                    status_code=400,
                    detail="Confirmation token has already been used"
                )

            if confirmation["expires_at"] <= datetime.now(timezone.utc):
                raise HTTPException(
                    status_code=400,
                    detail="Confirmation token has expired. Preview your order again."
                )

            cart_id = confirmation["cart_id"]

            cart = conn.execute(
                text("""
                    SELECT id
                    FROM carts
                    WHERE id = :cart_id
                      AND user_id = :user_id
                      AND status = 'active'
                    FOR UPDATE
                """),
                {
                    "cart_id": cart_id,
                    "user_id": user["id"]
                }
            ).mappings().first()

            if not cart:
                raise HTTPException(
                    status_code=400,
                    detail="Cart is invalid or already ordered"
                )

            items = _load_cart_items(conn, cart_id)
            total = _validate_cart(user, items)

            # The confirmation token must still describe this exact cart.
            if confirmation["cart_total"] is None or abs(
                total - float(confirmation["cart_total"])
            ) > 0.001:
                raise HTTPException(
                    status_code=400,
                    detail="Cart changed after preview. Please preview your order again."
                )

            if total > 2000 and not confirmation["high_value_confirmed"]:
                raise HTTPException(
                    status_code=400,
                    detail="Order exceeds ₹2,000. Please confirm the high-value order and preview again."
                )

            # This endpoint is called by the explicit Confirm and Place Order
            # action in the frontend, after the user accepts window.confirm().
            # Record that approval in the database before creating the order.
            conn.execute(
                text("""
                    UPDATE order_confirmations
                    SET user_confirmed_at = NOW()
                    WHERE id = :confirmation_id
                      AND user_id = :user_id
                      AND used_at IS NULL
                      AND user_confirmed_at IS NULL
                """),
                {
                    "confirmation_id": confirmation["id"],
                    "user_id": user["id"]
                }
            )

            order_id = conn.execute(
                text("""
                    INSERT INTO orders
                    (user_id, cart_id, total_amount, status)
                    VALUES
                    (:user_id, :cart_id, :total, 'placed')
                    RETURNING id
                """),
                {
                    "user_id": user["id"],
                    "cart_id": cart_id,
                    "total": total
                }
            ).scalar_one()

            for item in items:
                conn.execute(
                    text("""
                        INSERT INTO order_items
                        (order_id, dish_id, dish_name, quantity, unit_price)
                        VALUES
                        (:order_id, :dish_id, :dish_name, :quantity, :unit_price)
                    """),
                    {
                        "order_id": order_id,
                        "dish_id": item["dish_id"],
                        "dish_name": item["name"],
                        "quantity": item["quantity"],
                        "unit_price": item["price"]
                    }
                )

            conn.execute(
                text("""
                    UPDATE carts
                    SET status = 'ordered',
                        updated_at = NOW()
                    WHERE id = :cart_id
                      AND user_id = :user_id
                      AND status = 'active'
                """),
                {
                    "cart_id": cart_id,
                    "user_id": user["id"]
                }
            )

            conn.execute(
                text("""
                    UPDATE order_confirmations
                    SET used_at = NOW()
                    WHERE id = :confirmation_id
                      AND user_id = :user_id
                """),
                {
                    "confirmation_id": confirmation["id"],
                    "user_id": user["id"]
                }
            )

        return {
            "message": "Order placed successfully",
            "order_id": str(order_id),
            "total_amount": round(total, 2),
            "status": "placed"
        }

    except HTTPException:
        raise
    except Exception as error:
        print("Place order error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to place order"
        )
