import os
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify

from backend.utils.database import db
from backend.models.menu import MenuItem
from backend.models.kitchen import Kitchen
from backend.models.sales import Sales
from backend.models.prediction import Prediction
from backend.models.waste import Waste
from backend.models.recipe import Recipe, RecipeIngredient
from backend.models.inventory import Inventory


menu_bp = Blueprint(
    "menu",
    __name__,
    url_prefix="/api/menu"
)

UPLOAD_FOLDER = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "static",
    "uploads",
    "menu"
)

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# -------------------------
# Add Menu Item
# -------------------------

@menu_bp.route("/", methods=["POST"])
def add_menu_item():
    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "No data provided."
        }), 400

    kitchen_id = data.get("kitchen_id")
    name = data.get("name")

    if not kitchen_id or not name:
        return jsonify({
            "success": False,
            "message": "kitchen_id and name are required."
        }), 400

    # Check whether kitchen exists
    kitchen = db.session.get(Kitchen, kitchen_id)

    if not kitchen:
        return jsonify({
            "success": False,
            "message": "Kitchen not found."
        }), 404

    try:
        price = (
            float(data["price"])
            if data.get("price") is not None
            else None
        )
        cost_per_serving = (
            float(data["cost_per_serving"])
            if data.get("cost_per_serving") is not None
            else None
        )
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Price and cost_per_serving must be numbers."
        }), 400

    if (
        (price is not None and price < 0)
        or (
            cost_per_serving is not None
            and cost_per_serving < 0
        )
    ):
        return jsonify({
            "success": False,
            "message": "Price and cost_per_serving cannot be negative."
        }), 400

    menu_item = MenuItem(
        kitchen_id=kitchen_id,
        name=name,
        description=data.get("description"),
        category=data.get("category"),
        price=price,
        serving_unit=data.get("serving_unit", "servings"),
        portion_size=data.get("portion_size", "Standard"),
        prep_time_minutes=int(data.get("prep_time_minutes", 15)),
        cost_per_serving=cost_per_serving,
        is_available=bool(data.get("is_available", True)),
        image_url=data.get("image_url")
    )

    db.session.add(menu_item)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Menu item added successfully.",
        "menu_item": menu_item.to_dict()
    }), 201


# -------------------------
# Upload Menu Item Image
# -------------------------

@menu_bp.route("/<int:item_id>/image", methods=["POST"])
def upload_menu_image(item_id):

    menu_item = db.session.get(MenuItem, item_id)

    if not menu_item:
        return jsonify({
            "success": False,
            "message": "Menu item not found."
        }), 404

    if "image" not in request.files:
        return jsonify({
            "success": False,
            "message": "No image file provided."
        }), 400

    file = request.files["image"]

    if file.filename == "":
        return jsonify({
            "success": False,
            "message": "No file selected."
        }), 400

    allowed_extensions = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
    _, ext = os.path.splitext(file.filename)

    if ext.lower() not in allowed_extensions:
        return jsonify({
            "success": False,
            "message": "Unsupported file type."
        }), 400

    # Validate file size (max 5 MB)
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    if file_size > 5 * 1024 * 1024:
        return jsonify({
            "success": False,
            "message": "File exceeds maximum size limit of 5 MB."
        }), 400

    # Validate image file header magic bytes
    header = file.read(32)
    file.seek(0)
    is_valid_image = False
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        is_valid_image = True
    elif header.startswith(b"\xff\xd8\xff"):
        is_valid_image = True
    elif header.startswith(b"GIF87a") or header.startswith(b"GIF89a"):
        is_valid_image = True
    elif header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WEBP":
        is_valid_image = True

    if not is_valid_image:
        return jsonify({
            "success": False,
            "message": "Invalid image content. File signature does not match allowed image formats."
        }), 400

    # Clean up old uploaded image if present
    old_url = menu_item.image_url
    if old_url and old_url.startswith("/static/uploads/menu/"):
        old_filename = os.path.basename(old_url)
        old_path = os.path.join(UPLOAD_FOLDER, old_filename)
        if os.path.exists(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    filename = f"menu_{item_id}_{timestamp}{ext.lower()}"
    save_path = os.path.join(UPLOAD_FOLDER, filename)

    file.save(save_path)

    menu_item.image_url = f"/static/uploads/menu/{filename}"
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Image uploaded successfully.",
        "image_url": menu_item.image_url,
        "menu_item": menu_item.to_dict()
    })


# -------------------------
# Get Menu Items
# -------------------------

@menu_bp.route("/<int:kitchen_id>", methods=["GET"])
def get_menu_items(kitchen_id):

    kitchen = db.session.get(Kitchen, kitchen_id)

    if not kitchen:
        return jsonify({
            "success": False,
            "message": "Kitchen not found."
        }), 404

    menu_items = MenuItem.query.filter_by(
        kitchen_id=kitchen_id
    ).order_by(
        MenuItem.id.desc()
    ).all()

    return jsonify({
        "success": True,
        "menu_items": [
            item.to_dict()
            for item in menu_items
        ]
    })


# -------------------------
# Delete Menu Item
# -------------------------

@menu_bp.route("/<int:item_id>", methods=["DELETE"])
def delete_menu_item(item_id):

    menu_item = db.session.get(MenuItem, item_id)

    if not menu_item:
        return jsonify({
            "success": False,
            "message": "Menu item not found."
        }), 404

    try:
        Recipe.query.filter_by(menu_item_id=item_id).update({"menu_item_id": None})
        Prediction.query.filter_by(menu_item_id=item_id).delete()
        Sales.query.filter_by(menu_item_id=item_id).delete()
        Waste.query.filter_by(menu_item_id=item_id).update({"menu_item_id": None})

        db.session.delete(menu_item)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Menu item deleted successfully."
        })
    except Exception as error:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": f"Failed to delete menu item: {str(error)}"
        }), 500


# -------------------------
# Update Menu Item
# -------------------------

@menu_bp.route("/<int:item_id>", methods=["PUT"])
def update_menu_item(item_id):
    menu_item = db.session.get(MenuItem, item_id)
    if not menu_item:
        return jsonify({"success": False, "message": "Menu item not found."}), 404

    data = request.get_json() or {}

    if "name" in data and str(data["name"]).strip():
        menu_item.name = str(data["name"]).strip()
    if "category" in data:
        menu_item.category = data["category"]
    if "description" in data:
        menu_item.description = data["description"]
    if "price" in data and data["price"] is not None:
        try:
            menu_item.price = max(0.0, float(data["price"]))
        except (TypeError, ValueError):
            pass
    if "cost_per_serving" in data and data["cost_per_serving"] is not None:
        try:
            menu_item.cost_per_serving = max(0.0, float(data["cost_per_serving"]))
        except (TypeError, ValueError):
            pass
    if "serving_unit" in data:
        menu_item.serving_unit = data["serving_unit"]
    if "portion_size" in data:
        menu_item.portion_size = data["portion_size"]
    if "prep_time_minutes" in data:
        try:
            menu_item.prep_time_minutes = max(1, int(data["prep_time_minutes"]))
        except (TypeError, ValueError):
            pass
    if "is_available" in data:
        menu_item.is_available = bool(data["is_available"])

    db.session.commit()
    return jsonify({
        "success": True,
        "message": "Menu item updated successfully.",
        "menu_item": menu_item.to_dict()
    })


# -------------------------
# Toggle Dish Availability
# -------------------------

@menu_bp.route("/<int:item_id>/toggle-availability", methods=["POST"])
def toggle_availability(item_id):
    menu_item = db.session.get(MenuItem, item_id)
    if not menu_item:
        return jsonify({"success": False, "message": "Menu item not found."}), 404

    menu_item.is_available = not menu_item.is_available
    db.session.commit()
    status_str = "Available" if menu_item.is_available else "Deactivated / 86'd"
    return jsonify({
        "success": True,
        "message": f"Dish status changed to: {status_str}",
        "is_available": menu_item.is_available,
        "menu_item": menu_item.to_dict()
    })


# -------------------------
# Recalculate Food Cost From Recipe BOM
# -------------------------

@menu_bp.route("/<int:item_id>/recalculate-cost", methods=["POST"])
def recalculate_recipe_cost(item_id):
    menu_item = db.session.get(MenuItem, item_id)
    if not menu_item:
        return jsonify({"success": False, "message": "Menu item not found."}), 404

    recipe = Recipe.query.filter_by(menu_item_id=item_id).first()
    if not recipe or not recipe.ingredients or (recipe.yield_quantity or 0) <= 0:
        return jsonify({
            "success": False,
            "message": "No recipe or recipe ingredients found for this menu item. Please add recipe ingredients first."
        }), 400

    total_recipe_cost = 0.0
    ingredient_breakdown = []

    for ing in recipe.ingredients:
        if not ing.inventory_id:
            continue
        inv = db.session.get(Inventory, ing.inventory_id)
        if not inv:
            continue

        cost_unit = float(inv.cost_per_unit or 0.0)
        ing_unit = (ing.unit or "").strip().lower()
        inv_unit = (inv.unit or "").strip().lower()
        qty = float(ing.quantity or 0.0)

        if ing_unit == "g" and inv_unit == "kg":
            scaled_qty = qty / 1000.0
        elif ing_unit == "ml" and inv_unit in ["l", "liter", "litre"]:
            scaled_qty = qty / 1000.0
        elif ing_unit == "kg" and inv_unit == "g":
            scaled_qty = qty * 1000.0
        elif ing_unit in ["l", "liter"] and inv_unit == "ml":
            scaled_qty = qty * 1000.0
        else:
            scaled_qty = qty

        item_cost = scaled_qty * cost_unit
        total_recipe_cost += item_cost
        ingredient_breakdown.append({
            "ingredient": inv.ingredient_name,
            "quantity": qty,
            "unit": ing.unit,
            "unit_cost": cost_unit,
            "ingredient_cost": round(item_cost, 2)
        })

    cost_per_serving = round(total_recipe_cost / float(recipe.yield_quantity), 2)
    menu_item.cost_per_serving = cost_per_serving
    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Recalculated food cost: ₹{cost_per_serving} per serving.",
        "cost_per_serving": cost_per_serving,
        "profit_margin": menu_item.to_dict()["profit_margin"],
        "profit_percentage": menu_item.to_dict()["profit_percentage"],
        "ingredient_breakdown": ingredient_breakdown,
        "menu_item": menu_item.to_dict()
    })
