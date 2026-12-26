
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text

from database import engine
from auth import get_current_user


router = APIRouter()


# Track order
@router.get("/api/orders/{order_id}")
def track_order(
    order_id: str,
    user: dict = Depends(get_current_user)
):
    try:
        with engine.connect() as conn:
            order = conn.execute(
                text("""
                    SELECT
                        id,
                        total_amount,
                        status,
                        created_at
                    FROM orders
                    WHERE id = :order_id
                      AND user_id = :user_id
                """),
                {
                    "order_id": order_id,
                    "user_id": user["id"]
                }
            ).mappings().first()

            if not order:
                raise HTTPException(
                    status_code=404,
                    detail="Order not found"
                )

            items = conn.execute(
                text("""
                    SELECT
                        dish_name,
                        quantity,
                        unit_price
                    FROM order_items
                    WHERE order_id = :order_id
                """),
                {"order_id": order_id}
            ).mappings().all()

            return {
                "order_id": str(order["id"]),
                "status": order["status"],
                "total_amount": float(order["total_amount"]),
                "created_at": order["created_at"].isoformat(),
                "items": [
                    {
                        "dish_name": item["dish_name"],
                        "quantity": item["quantity"],
                        "unit_price": float(item["unit_price"])
                    }
                    for item in items
                ]
            }

    except HTTPException:
        raise
    except Exception as error:
        print("Tracking error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to track order"
        )


# Cancel order
@router.post("/api/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    user: dict = Depends(get_current_user)
):
    try:
        with engine.begin() as conn:

            order = conn.execute(
                text("""
                    SELECT id, cart_id, status
                    FROM orders
                    WHERE id = :order_id
                      AND user_id = :user_id
                    FOR UPDATE
                """),
                {
                    "order_id": order_id,
                    "user_id": user["id"]
                }
            ).mappings().first()

            if not order:
                raise HTTPException(
                    status_code=404,
                    detail="Order not found"
                )

            if order["status"] != "placed":
                raise HTTPException(
                    status_code=400,
                    detail="Only placed orders can be cancelled"
                )

            conn.execute(
                text("""
                    UPDATE orders
                    SET status = 'cancelled'
                    WHERE id = :order_id
                """),
                {"order_id": order_id}
            )

            conn.execute(
                text("""
                    UPDATE carts
                    SET status = 'cancelled',
                        updated_at = NOW()
                    WHERE id = :cart_id
                      AND user_id = :user_id
                """),
                {
                    "cart_id": order["cart_id"],
                    "user_id": user["id"]
                }
            )

        return {
            "message": "Order cancelled successfully",
            "order_id": order_id,
            "status": "cancelled"
        }

    except HTTPException:
        raise
    except Exception as error:
        print("Cancellation error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to cancel order"
        )
