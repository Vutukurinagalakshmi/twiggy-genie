
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL missing in .env")

engine = create_engine(DATABASE_URL)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

with open(DATA_DIR / "restaurants.json", encoding="utf-8") as f:
    restaurants = json.load(f)

with open(DATA_DIR / "dishes.json", encoding="utf-8") as f:
    dishes = json.load(f)

restaurant_query = text("""
INSERT INTO restaurants
(id, name, city, cuisine, description, lat, lng, rating,
 open_hours, is_open, price_band)
VALUES
(:id, :name, :city, :cuisine, :description, :lat, :lng,
 :rating, :open_hours, :is_open, :price_band)
ON CONFLICT (id) DO UPDATE SET
name = EXCLUDED.name,
city = EXCLUDED.city,
cuisine = EXCLUDED.cuisine,
description = EXCLUDED.description,
lat = EXCLUDED.lat,
lng = EXCLUDED.lng,
rating = EXCLUDED.rating,
open_hours = EXCLUDED.open_hours,
is_open = EXCLUDED.is_open,
price_band = EXCLUDED.price_band
""")

dish_query = text("""
INSERT INTO dishes
(id, restaurant_id, name, veg_type, jain_friendly,
 spice_level, allergens, price, prep_minutes, rating)
VALUES
(:id, :restaurant_id, :name, :veg_type, :jain_friendly,
 :spice_level, CAST(:allergens AS jsonb), :price,
 :prep_minutes, :rating)
ON CONFLICT (id) DO UPDATE SET
restaurant_id = EXCLUDED.restaurant_id,
name = EXCLUDED.name,
veg_type = EXCLUDED.veg_type,
jain_friendly = EXCLUDED.jain_friendly,
spice_level = EXCLUDED.spice_level,
allergens = EXCLUDED.allergens,
price = EXCLUDED.price,
prep_minutes = EXCLUDED.prep_minutes,
rating = EXCLUDED.rating
""")

try:
    with engine.begin() as conn:

        print("Importing restaurants...")

        conn.execute(restaurant_query, restaurants)

        print("120 restaurants imported!")

        print("Preparing dishes...")

        dish_records = []
        for dish in dishes:
            dish_records.append({
                "id": dish["id"],
                "restaurant_id": dish["restaurant_id"],
                "name": dish["name"],
                "veg_type": dish.get("veg_type"),
                "jain_friendly": dish.get("jain_friendly", False),
                "spice_level": dish.get("spice_level"),
                "allergens": json.dumps(dish.get("allergens", [])),
                "price": dish["price"],
                "prep_minutes": dish.get("prep_minutes"),
                "rating": dish.get("rating")
            })

        print("Importing dishes in batches...")

        batch_size = 500

        for start in range(0, len(dish_records), batch_size):
            batch = dish_records[start:start + batch_size]
            conn.execute(dish_query, batch)
            print(f"Imported {min(start + batch_size, len(dish_records))}/{len(dish_records)} dishes")

    print("\nSUCCESS! Dataset imported.")

except Exception as error:
    print("\nIMPORT FAILED:", error)

finally:
    engine.dispose()
