import csv
import io
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify

from backend.utils.database import db
from backend.models.sales import Sales
from backend.models.kitchen import Kitchen
from backend.models.menu import MenuItem
from backend.models.inventory import Inventory
from backend.models.recipe import Recipe, RecipeIngredient


sales_bp = Blueprint(
    "sales",
    __name__,
    url_prefix="/api/sales"
)


# =========================================================
# INVENTORY AUTO-DEPLETION VIA RECIPE BOM
# =========================================================

def deplete_inventory_for_sale(menu_item_id: int, quantity_sold: float):
    """Automatically decrement raw inventory items linked via the Recipe Bill of Materials."""
    if not menu_item_id or quantity_sold <= 0:
        return []

    recipe = Recipe.query.filter_by(menu_item_id=menu_item_id).first()
    if not recipe or not recipe.ingredients or (recipe.yield_quantity or 0) <= 0:
        return []

    scale_factor = float(quantity_sold) / float(recipe.yield_quantity)
    depleted = []

    for ing in recipe.ingredients:
        if not ing.inventory_id:
            continue
        inv_item = db.session.get(Inventory, ing.inventory_id)
        if not inv_item:
            continue

        raw_needed = float(ing.quantity or 0) * scale_factor
        ing_unit = (ing.unit or "").strip().lower()
        inv_unit = (inv_item.unit or "").strip().lower()

        # Handle unit conversion between ingredient measure and bulk inventory measure
        if ing_unit == "g" and inv_unit == "kg":
            deducted = raw_needed / 1000.0
        elif ing_unit == "ml" and inv_unit in ["l", "liter", "litre"]:
            deducted = raw_needed / 1000.0
        elif ing_unit == "kg" and inv_unit == "g":
            deducted = raw_needed * 1000.0
        elif ing_unit in ["l", "liter"] and inv_unit == "ml":
            deducted = raw_needed * 1000.0
        else:
            deducted = raw_needed

        current_qty = float(inv_item.quantity or 0)
        new_qty = max(0.0, round(current_qty - deducted, 3))
        inv_item.quantity = new_qty

        depleted.append({
            "ingredient_name": inv_item.ingredient_name,
            "deducted": round(deducted, 3),
            "unit": inv_item.unit,
            "remaining": new_qty
        })

    return depleted


# -------------------------
# Add Daily Sales
# -------------------------

@sales_bp.route("/", methods=["POST"])
def add_sales():

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "No data provided."
        }), 400

    kitchen_id = data.get("kitchen_id")
    menu_item_id = data.get("menu_item_id")
    sale_date = data.get("sale_date")
    quantity_sold = data.get("quantity_sold")

    if not all([
        kitchen_id,
        menu_item_id,
        sale_date,
        quantity_sold is not None
    ]):
        return jsonify({
            "success": False,
            "message": (
                "kitchen_id, menu_item_id, sale_date "
                "and quantity_sold are required."
            )
        }), 400

    # Check kitchen
    kitchen = db.session.get(Kitchen, kitchen_id)

    if not kitchen:
        return jsonify({
            "success": False,
            "message": "Kitchen not found."
        }), 404

    # Check menu item
    menu_item = db.session.get(MenuItem, menu_item_id)

    if not menu_item:
        return jsonify({
            "success": False,
            "message": "Menu item not found."
        }), 404

    # Make sure menu item belongs to this kitchen
    if menu_item.kitchen_id != kitchen_id:
        return jsonify({
            "success": False,
            "message": "Menu item does not belong to this kitchen."
        }), 400

    # Validate date
    try:
        sale_date = datetime.strptime(
            sale_date,
            "%Y-%m-%d"
        ).date()
    except ValueError:
        return jsonify({
            "success": False,
            "message": "sale_date must be YYYY-MM-DD."
        }), 400

    # Validate quantity
    try:
        quantity_sold = float(quantity_sold)
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "quantity_sold must be a number."
        }), 400

    if quantity_sold < 0:
        return jsonify({
            "success": False,
            "message": "quantity_sold cannot be negative."
        }), 400

    # Calculate revenue from the menu item's selling price when available.
    revenue = data.get("revenue")

    if revenue is None and menu_item.price is not None:
        revenue = quantity_sold * menu_item.price

    if revenue is not None:
        try:
            revenue = float(revenue)
        except (TypeError, ValueError):
            return jsonify({
                "success": False,
                "message": "Revenue must be a number."
            }), 400

        if revenue < 0:
            return jsonify({
                "success": False,
                "message": "Revenue cannot be negative."
            }), 400

    sale = Sales(
        kitchen_id=kitchen_id,
        menu_item_id=menu_item_id,
        sale_date=sale_date,
        quantity_sold=quantity_sold,
        revenue=revenue if revenue is not None else 0
    )

    db.session.add(sale)

    # Automatic Bill-of-Materials stock depletion
    depleted = deplete_inventory_for_sale(menu_item_id, quantity_sold)

    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Sales record added successfully.",
        "sale": sale.to_dict(),
        "inventory_depleted": depleted
    }), 201


# -------------------------
# Get Sales for Kitchen
# -------------------------

@sales_bp.route("/<int:kitchen_id>", methods=["GET"])
def get_sales(kitchen_id):

    kitchen = db.session.get(Kitchen, kitchen_id)

    if not kitchen:
        return jsonify({
            "success": False,
            "message": "Kitchen not found."
        }), 404

    query = Sales.query.filter_by(kitchen_id=kitchen_id)

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    if start_date:
        try:
            s_date = datetime.strptime(start_date, "%Y-%m-%d").date()
            query = query.filter(Sales.sale_date >= s_date)
        except ValueError:
            pass

    if end_date:
        try:
            e_date = datetime.strptime(end_date, "%Y-%m-%d").date()
            query = query.filter(Sales.sale_date <= e_date)
        except ValueError:
            pass

    query = query.order_by(Sales.sale_date.desc(), Sales.id.desc())

    page = request.args.get("page", type=int)
    limit = request.args.get("limit", default=50, type=int)

    if page is not None and page > 0:
        total = query.count()
        sales = query.offset((page - 1) * limit).limit(limit).all()
        return jsonify({
            "success": True,
            "page": page,
            "limit": limit,
            "total": total,
            "sales": [sale.to_dict() for sale in sales]
        })

    sales = query.all()
    return jsonify({
        "success": True,
        "sales": [
            sale.to_dict()
            for sale in sales
        ]
    })


# -------------------------
# Batch POS / CSV Sales Import
# -------------------------

@sales_bp.route("/<int:kitchen_id>/import-csv", methods=["POST"])
def import_sales_csv(kitchen_id):
    """Import sales records from CSV or JSON payload and trigger inventory depletion."""
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    # Build menu items lookup map by id and by lowercase name
    menu_items = MenuItem.query.filter_by(kitchen_id=kitchen_id).all()
    name_map = {m.name.strip().lower(): m for m in menu_items}
    id_map = {m.id: m for m in menu_items}

    rows = []
    if "file" in request.files:
        file = request.files["file"]
        if not file or file.filename == "":
            return jsonify({"success": False, "message": "No file selected."}), 400

        content = file.read().decode("utf-8-sig", errors="replace")
        csv_reader = csv.DictReader(io.StringIO(content))
        for r in csv_reader:
            rows.append(r)
    else:
        data = request.get_json(silent=True) or {}
        rows = data.get("rows", [])

    if not rows:
        return jsonify({"success": False, "message": "No sales rows found in payload."}), 400

    imported = []
    errors = []

    for idx, row in enumerate(rows, start=1):
        # Resolve item
        raw_item = row.get("menu_item_id") or row.get("item_id") or row.get("dish_id")
        raw_name = str(row.get("item_name") or row.get("dish_name") or row.get("menu_item") or "").strip()
        menu_item = None

        if raw_item:
            try:
                menu_item = id_map.get(int(raw_item))
            except (ValueError, TypeError):
                pass
        if not menu_item and raw_name:
            menu_item = name_map.get(raw_name.lower())

        if not menu_item:
            errors.append(f"Row {idx}: Menu item '{raw_name or raw_item}' could not be matched.")
            continue

        # Resolve date
        raw_date = row.get("sale_date") or row.get("date")
        sale_date = None
        if raw_date:
            for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%Y/%m/%d"):
                try:
                    sale_date = datetime.strptime(str(raw_date).strip(), fmt).date()
                    break
                except ValueError:
                    pass
        if not sale_date:
            sale_date = datetime.now(timezone.utc).date()

        # Resolve quantity
        try:
            quantity = float(row.get("quantity_sold") or row.get("quantity") or 1)
        except (ValueError, TypeError):
            errors.append(f"Row {idx}: Invalid quantity value.")
            continue

        if quantity <= 0:
            continue

        # Resolve revenue
        raw_rev = row.get("revenue") or row.get("price") or row.get("total")
        try:
            revenue = float(raw_rev) if raw_rev is not None else (quantity * (menu_item.price or 0.0))
        except (ValueError, TypeError):
            revenue = quantity * (menu_item.price or 0.0)

        sale = Sales(
            kitchen_id=kitchen_id,
            menu_item_id=menu_item.id,
            sale_date=sale_date,
            quantity_sold=quantity,
            revenue=max(0.0, revenue)
        )
        db.session.add(sale)

        # Trigger auto-depletion
        deplete_inventory_for_sale(menu_item.id, quantity)
        imported.append(sale)

    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Successfully imported {len(imported)} sales transactions.",
        "imported_count": len(imported),
        "errors": errors
    }), 201


# -------------------------
# Get Sales for Menu Item
# -------------------------

@sales_bp.route(
    "/<int:kitchen_id>/item/<int:menu_item_id>",
    methods=["GET"]
)
def get_item_sales(kitchen_id, menu_item_id):

    sales = Sales.query.filter_by(
        kitchen_id=kitchen_id,
        menu_item_id=menu_item_id
    ).order_by(
        Sales.sale_date.asc()
    ).all()

    return jsonify({
        "success": True,
        "sales": [
            sale.to_dict()
            for sale in sales
        ]
    })


# -------------------------
# Delete Sales Record
# -------------------------

@sales_bp.route("/<int:sale_id>", methods=["DELETE"])
def delete_sales(sale_id):

    sale = db.session.get(Sales, sale_id)

    if not sale:
        return jsonify({
            "success": False,
            "message": "Sales record not found."
        }), 404

    try:
        db.session.delete(sale)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Sales record deleted successfully."
        })
    except Exception as error:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": f"Failed to delete sales record: {str(error)}"
        }), 500


# -------------------------
# Simulate POS Lunch Service Rush
# -------------------------

@sales_bp.route("/<int:kitchen_id>/simulate-lunch", methods=["POST"])
def simulate_lunch_rush(kitchen_id):
    """Simulate a realistic batch of POS lunch tickets, auto-depleting recipe inventory."""
    import random
    from datetime import date
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    menu_items = MenuItem.query.filter_by(kitchen_id=kitchen_id).all()
    if not menu_items:
        return jsonify({"success": False, "message": "No menu items found. Please add dishes to menu first."}), 400

    today = date.today()
    sample_count = min(len(menu_items), random.randint(3, 7))
    selected_items = random.sample(menu_items, sample_count)
    total_revenue = 0.0
    total_portions = 0
    all_depletions = []
    recorded_sales = []

    for item in selected_items:
        qty = random.randint(3, 10)
        price = float(item.price or 150.0)
        rev = round(qty * price, 2)
        total_portions += qty
        total_revenue += rev

        sale = Sales(
            kitchen_id=kitchen_id,
            menu_item_id=item.id,
            sale_date=today,
            quantity_sold=qty,
            revenue=rev
        )
        db.session.add(sale)
        recorded_sales.append({"dish": item.name, "portions": qty, "revenue": rev})

        depleted = deplete_inventory_for_sale(item.id, qty)
        if depleted:
            all_depletions.extend(depleted)

    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Simulated POS lunch rush: {total_portions} portions served across {len(selected_items)} dishes.",
        "total_revenue": round(total_revenue, 2),
        "total_portions": total_portions,
        "sales_count": len(recorded_sales),
        "tickets": recorded_sales,
        "ingredients_depleted": all_depletions
    })
