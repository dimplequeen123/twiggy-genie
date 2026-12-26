
import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.entities import Restaurant, Dish


DATASET_DIR = (
    Path(__file__).resolve().parents[2]
    / "dataset"
    / "extracted"
    / "twiggy_genie_v1"
)


def load_json(filename):
    file_path = DATASET_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def import_dataset():
    restaurants_data = load_json("restaurants.json")
    dishes_data = load_json("dishes.json")

    if len(restaurants_data) != 120:
        raise ValueError(
            f"Expected 120 restaurants, found {len(restaurants_data)}"
        )

    if len(dishes_data) != 3000:
        raise ValueError(
            f"Expected 3000 dishes, found {len(dishes_data)}"
        )

    db: Session = SessionLocal()

    try:
        existing_restaurants = db.query(Restaurant).count()
        existing_dishes = db.query(Dish).count()

        if existing_restaurants or existing_dishes:
            print("Dataset already contains database records.")
            print(f"Restaurants: {existing_restaurants}")
            print(f"Dishes: {existing_dishes}")
            print("Import cancelled to prevent duplicate records.")
            return

        restaurant_rows = [
            {
                "id": item["id"],
                "name": item["name"],
                "city": item["city"],
                "cuisine": item["cuisine"],
                "description": item.get("description"),
                "latitude": item["lat"],
                "longitude": item["lng"],
                "rating": item.get("rating"),
                "open_hours": item.get("open_hours"),
                "is_open": item["is_open"],
                "price_band": item.get("price_band"),
            }
            for item in restaurants_data
        ]

        dish_rows = [
            {
                "id": item["id"],
                "restaurant_id": item["restaurant_id"],
                "name": item["name"],
                "veg_type": item["veg_type"],
                "jain_friendly": item["jain_friendly"],
                "spice_level": item.get("spice_level"),
                "allergens": item.get("allergens", []),
                "price": item["price"],
                "prep_minutes": item["prep_minutes"],
                "rating": item.get("rating"),
            }
            for item in dishes_data
        ]

        db.bulk_insert_mappings(Restaurant, restaurant_rows)
        db.bulk_insert_mappings(Dish, dish_rows)

        db.commit()

        print("Dataset imported successfully!")
        print(f"Restaurants imported: {len(restaurant_rows)}")
        print(f"Dishes imported: {len(dish_rows)}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    import_dataset()
