
import json
from pathlib import Path

# Locate dataset folder
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Read restaurants
with open(DATA_DIR / "restaurants.json", encoding="utf-8") as f:
    restaurants = json.load(f)

# Read dishes
with open(DATA_DIR / "dishes.json", encoding="utf-8") as f:
    dishes = json.load(f)

# Read sample intents
with open(DATA_DIR / "intents.json", encoding="utf-8") as f:
    intents = json.load(f)

# Display counts
print("========== TWIGGY DATASET ==========")

print("Total Restaurants:", len(restaurants))
print("Total Dishes:", len(dishes))
print("Total Sample Intents:", len(intents))

print("\nFirst Restaurant:")
print(restaurants[0])

print("\nFirst Dish:")
print(dishes[0])

print("\n====================================")