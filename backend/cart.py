from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from database import engine
from auth import get_current_user


router = APIRouter()


class AddCartItem(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


def get_cart_details(conn, cart_id):
    result = conn.execute(
        text("""
            SELECT
                ci.dish_id,
                d.name AS dish_name,
                d.veg_type,
                d.price,
                ci.quantity,
                r.id AS restaurant_id,
                r.name AS restaurant_name,
                (d.price * ci.quantity) AS item_total
            FROM cart_items ci
            JOIN dishes d ON d.id = ci.dish_id
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE ci.cart_id = :cart_id
            ORDER BY d.name
        """),
        {"cart_id": cart_id}
    ).mappings().all()

    items = []
    total = 0.0

    for row in result:
        item = dict(row)
        item["price"] = float(item["price"])
        item["item_total"] = float(item["item_total"])
        total += item["item_total"]
        items.append(item)

    return {
        "cart_id": str(cart_id),
        "items": items,
        "total_items": sum(item["quantity"] for item in items),
        "total_amount": round(total, 2)
    }


@router.post("/api/cart/items")
def add_to_cart(
    item: AddCartItem,
    user: dict = Depends(get_current_user)
):
    try:
        with engine.begin() as conn:
            dish = conn.execute(
                text("""
                    SELECT
                        d.id, d.name, d.veg_type,
                        d.jain_friendly, d.allergens,
                        d.price, d.restaurant_id,
                        r.name AS restaurant_name,
                        r.is_open
                    FROM dishes d
                    JOIN restaurants r ON r.id = d.restaurant_id
                    WHERE d.id = :dish_id
                """),
                {"dish_id": item.dish_id}
            ).mappings().first()

            if not dish:
                raise HTTPException(status_code=404, detail="Dish not found")

            if not dish["is_open"]:
                raise HTTPException(status_code=400, detail="This restaurant is currently closed")

            diet = user["diet"]
            veg_type = (dish["veg_type"] or "").lower()

            if diet == "veg" and veg_type != "veg":
                raise HTTPException(status_code=400, detail="This dish does not match your vegetarian preference")

            if diet == "jain" and (veg_type != "veg" or not dish["jain_friendly"]):
                raise HTTPException(status_code=400, detail="This dish is not Jain-friendly")

            if diet == "eggetarian" and veg_type == "nonveg":
                raise HTTPException(status_code=400, detail="This dish does not match your eggetarian preference")

            user_allergens = {str(a).strip().lower() for a in (user["allergens"] or [])}
            dish_allergens = {str(a).strip().lower() for a in (dish["allergens"] or [])}
            conflicts = user_allergens.intersection(dish_allergens)

            if conflicts:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "message": "This dish contains your listed allergen(s)",
                        "allergens": sorted(conflicts)
                    }
                )

            cart = conn.execute(
                text("""
                    SELECT id
                    FROM carts
                    WHERE user_id = :user_id AND status = 'active'
                    ORDER BY created_at DESC
                    LIMIT 1
                    FOR UPDATE
                """),
                {"user_id": user["id"]}
            ).mappings().first()

            if cart:
                cart_id = cart["id"]
                existing_restaurant = conn.execute(
                    text("""
                        SELECT d.restaurant_id
                        FROM cart_items ci
                        JOIN dishes d ON d.id = ci.dish_id
                        WHERE ci.cart_id = :cart_id
                        LIMIT 1
                    """),
                    {"cart_id": cart_id}
                ).scalar()

                if existing_restaurant and existing_restaurant != dish["restaurant_id"]:
                    raise HTTPException(
                        status_code=400,
                        detail="You can add dishes from only one restaurant to a cart"
                    )
            else:
                cart_id = conn.execute(
                    text("""
                        INSERT INTO carts (user_id, status)
                        VALUES (:user_id, 'active')
                        RETURNING id
                    """),
                    {"user_id": user["id"]}
                ).scalar_one()

            conn.execute(
                text("""
                    INSERT INTO cart_items (cart_id, dish_id, quantity)
                    VALUES (:cart_id, :dish_id, :quantity)
                    ON CONFLICT (cart_id, dish_id)
                    DO UPDATE SET quantity = cart_items.quantity + EXCLUDED.quantity
                """),
                {"cart_id": cart_id, "dish_id": item.dish_id, "quantity": item.quantity}
            )

            return {
                "message": "Item added to cart successfully",
                **get_cart_details(conn, cart_id)
            }

    except HTTPException:
        raise
    except Exception as error:
        print("Cart error:", error)
        raise HTTPException(status_code=500, detail="Unable to add item to cart")


@router.get("/api/cart")
def view_cart(user: dict = Depends(get_current_user)):
    try:
        with engine.connect() as conn:
            cart_id = conn.execute(
                text("""
                    SELECT id
                    FROM carts
                    WHERE user_id = :user_id AND status = 'active'
                    ORDER BY created_at DESC
                    LIMIT 1
                """),
                {"user_id": user["id"]}
            ).scalar()

            if not cart_id:
                return {
                    "message": "Your cart is empty",
                    "cart_id": None,
                    "items": [],
                    "total_items": 0,
                    "total_amount": 0
                }

            return get_cart_details(conn, cart_id)

    except Exception as error:
        print("Cart view error:", error)
        raise HTTPException(status_code=500, detail="Unable to retrieve cart")


@router.delete("/api/cart/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    user: dict = Depends(get_current_user)
):
    """Remove one dish completely from the authenticated user's active cart."""
    try:
        with engine.begin() as conn:
            cart_id = conn.execute(
                text("""
                    SELECT id
                    FROM carts
                    WHERE user_id = :user_id AND status = 'active'
                    ORDER BY created_at DESC
                    LIMIT 1
                    FOR UPDATE
                """),
                {"user_id": user["id"]}
            ).scalar()

            if not cart_id:
                raise HTTPException(status_code=404, detail="Your cart is empty")

            result = conn.execute(
                text("""
                    DELETE FROM cart_items
                    WHERE cart_id = :cart_id AND dish_id = :dish_id
                """),
                {"cart_id": cart_id, "dish_id": dish_id}
            )

            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="This dish is not in your active cart")

            return {
                "message": "Item removed from cart",
                **get_cart_details(conn, cart_id)
            }

    except HTTPException:
        raise
    except Exception as error:
        print("Cart item removal error:", error)
        raise HTTPException(status_code=500, detail="Unable to remove item from cart")


@router.delete("/api/cart")
def clear_cart(user: dict = Depends(get_current_user)):
    """Remove all items from the authenticated user's active cart."""
    try:
        with engine.begin() as conn:
            cart_id = conn.execute(
                text("""
                    SELECT id
                    FROM carts
                    WHERE user_id = :user_id AND status = 'active'
                    ORDER BY created_at DESC
                    LIMIT 1
                    FOR UPDATE
                """),
                {"user_id": user["id"]}
            ).scalar()

            if not cart_id:
                return {
                    "message": "Your cart is already empty",
                    "cart_id": None,
                    "items": [],
                    "total_items": 0,
                    "total_amount": 0
                }

            conn.execute(
                text("DELETE FROM cart_items WHERE cart_id = :cart_id"),
                {"cart_id": cart_id}
            )

            return {
                "message": "Cart cleared successfully",
                **get_cart_details(conn, cart_id)
            }

    except Exception as error:
        print("Clear cart error:", error)
        raise HTTPException(status_code=500, detail="Unable to clear cart")
