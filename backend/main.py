from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from database import engine
from auth import router as auth_router
from cart import router as cart_router
from orders import router as orders_router
from tracking import router as tracking_router
from ai_agent import router as agent_router


app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="Food ordering backend API",
    version="1.0.0"
)


# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://twiggy-genie-frontend-2vs3.onrender.com"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register API routers
app.include_router(auth_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(tracking_router)
app.include_router(agent_router)


@app.get("/")
def home():
    return {"message": "Welcome to Twiggy Genie API"}


@app.get("/api/restaurants")
def get_restaurants(city: str | None = None):

    query = """
        SELECT id, name, city, cuisine, rating, is_open, price_band
        FROM restaurants
    """

    params = {}

    if city:
        query += " WHERE LOWER(city) = LOWER(:city)"
        params["city"] = city

    query += " ORDER BY rating DESC"

    with engine.connect() as conn:
        result = conn.execute(text(query), params)
        return [dict(row) for row in result.mappings().all()]


@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str):

    with engine.connect() as conn:

        restaurant = conn.execute(
            text("""
                SELECT id, name
                FROM restaurants
                WHERE id = :id
            """),
            {"id": restaurant_id}
        ).mappings().first()

        if not restaurant:
            raise HTTPException(
                status_code=404,
                detail="Restaurant not found"
            )

        dishes = conn.execute(
            text("""
                SELECT
                    id, restaurant_id, name, veg_type,
                    jain_friendly, spice_level, allergens,
                    price, prep_minutes, rating
                FROM dishes
                WHERE restaurant_id = :id
                ORDER BY rating DESC
            """),
            {"id": restaurant_id}
        ).mappings().all()

        return {
            "restaurant": dict(restaurant),
            "menu": [dict(dish) for dish in dishes]
        }