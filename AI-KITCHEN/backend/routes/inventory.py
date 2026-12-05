from datetime import datetime, date, timedelta
from flask import Blueprint, request, jsonify

from backend.utils.database import db
from backend.models.inventory import Inventory
from backend.models.kitchen import Kitchen
from backend.models.recipe import RecipeIngredient
from backend.models.stock_transaction import StockTransaction


inventory_bp = Blueprint(
    "inventory",
    __name__,
    url_prefix="/api/inventory"
)


# -------------------------
# Add Inventory Item
# -------------------------

@inventory_bp.route("/", methods=["POST"])
def add_inventory():
    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "No data provided."
        }), 400

    kitchen_id = data.get("kitchen_id")
    ingredient_name = data.get("ingredient_name")
    quantity = data.get("quantity")

    if not kitchen_id or not ingredient_name or quantity is None:
        return jsonify({
            "success": False,
            "message": "kitchen_id, ingredient_name and quantity are required."
        }), 400

    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({
            "success": False,
            "message": "Kitchen not found."
        }), 404

    try:
        quantity = float(quantity)
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Quantity must be a number."
        }), 400

    if quantity < 0:
        return jsonify({
            "success": False,
            "message": "Quantity cannot be negative."
        }), 400

    try:
        minimum_stock = float(data.get("minimum_stock", 0))
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Minimum stock must be a number."
        }), 400

    if minimum_stock < 0:
        return jsonify({
            "success": False,
            "message": "Minimum stock cannot be negative."
        }), 400

    try:
        cost_per_unit = max(0.0, float(data.get("cost_per_unit", 0.0)))
    except (TypeError, ValueError):
        cost_per_unit = 0.0

    expiry_date = None
    if data.get("expiry_date"):
        try:
            expiry_date = datetime.strptime(
                data["expiry_date"],
                "%Y-%m-%d"
            ).date()
        except ValueError:
            return jsonify({
                "success": False,
                "message": "Expiry date must be YYYY-MM-DD."
            }), 400

    unit = str(data.get("unit", "kg")).strip().lower()
    batch_number = data.get("batch_number")
    supplier_id = data.get("supplier_id")
    storage_location = data.get("storage_location", "Main Cold Storage")

    inventory = Inventory(
        kitchen_id=kitchen_id,
        ingredient_name=ingredient_name.strip(),
        quantity=quantity,
        unit=unit,
        minimum_stock=minimum_stock,
        cost_per_unit=cost_per_unit,
        batch_number=batch_number,
        supplier_id=supplier_id,
        storage_location=storage_location,
        expiry_date=expiry_date
    )

    db.session.add(inventory)
    db.session.flush()

    # Log initial stock movement
    tx = StockTransaction(
        kitchen_id=kitchen_id,
        inventory_id=inventory.id,
        ingredient_name=inventory.ingredient_name,
        transaction_type="initial_stock",
        quantity_change=quantity,
        remaining_balance=quantity,
        unit=unit,
        unit_cost=cost_per_unit,
        total_cost=round(quantity * cost_per_unit, 2),
        notes="Initial stock registration"
    )
    db.session.add(tx)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Inventory item added successfully.",
        "inventory": inventory.to_dict()
    }), 201


# -------------------------
# Get Kitchen Inventory
# -------------------------

@inventory_bp.route("/<int:kitchen_id>", methods=["GET"])
def get_inventory(kitchen_id):
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({
            "success": False,
            "message": "Kitchen not found."
        }), 404

    inventory = Inventory.query.filter_by(
        kitchen_id=kitchen_id
    ).order_by(
        Inventory.ingredient_name.asc()
    ).all()

    return jsonify({
        "success": True,
        "inventory": [item.to_dict() for item in inventory]
    })


# -------------------------
# Inventory Valuation & Health Summary
# -------------------------

@inventory_bp.route("/<int:kitchen_id>/valuation", methods=["GET"])
def get_inventory_valuation(kitchen_id):
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    items = Inventory.query.filter_by(kitchen_id=kitchen_id).all()
    today = date.today()
    three_days = today + timedelta(days=3)

    total_value = 0.0
    low_stock = []
    expiring_soon = []
    expired = []

    for item in items:
        qty = float(item.quantity or 0.0)
        cost = float(item.cost_per_unit or 0.0)
        total_value += qty * cost

        if qty <= float(item.minimum_stock or 0.0):
            low_stock.append(item.to_dict())

        if item.expiry_date:
            if item.expiry_date < today:
                expired.append(item.to_dict())
            elif item.expiry_date <= three_days:
                expiring_soon.append(item.to_dict())

    return jsonify({
        "success": True,
        "total_valuation": round(total_value, 2),
        "total_items": len(items),
        "low_stock_count": len(low_stock),
        "low_stock_items": low_stock,
        "expiring_soon_count": len(expiring_soon),
        "expiring_soon_items": expiring_soon,
        "expired_count": len(expired),
        "expired_items": expired
    })


# -------------------------
# Update Inventory
# -------------------------

@inventory_bp.route("/<int:item_id>", methods=["PUT"])
def update_inventory(item_id):
    inventory = db.session.get(Inventory, item_id)
    if not inventory:
        return jsonify({
            "success": False,
            "message": "Inventory item not found."
        }), 404

    data = request.get_json() or {}
    old_qty = float(inventory.quantity or 0.0)

    if "quantity" in data:
        try:
            quantity = float(data["quantity"])
            if quantity < 0:
                return jsonify({
                    "success": False,
                    "message": "Quantity cannot be negative."
                }), 400

            inventory.quantity = quantity
            delta = quantity - old_qty
            if abs(delta) > 0.0001:
                tx = StockTransaction(
                    kitchen_id=inventory.kitchen_id,
                    inventory_id=inventory.id,
                    ingredient_name=inventory.ingredient_name,
                    transaction_type="manual_adjustment",
                    quantity_change=delta,
                    remaining_balance=quantity,
                    unit=inventory.unit,
                    unit_cost=inventory.cost_per_unit,
                    total_cost=round(delta * (inventory.cost_per_unit or 0.0), 2),
                    notes="Manual inventory adjustment"
                )
                db.session.add(tx)
        except (TypeError, ValueError):
            return jsonify({
                "success": False,
                "message": "Quantity must be a number."
            }), 400

    if "ingredient_name" in data:
        name = str(data["ingredient_name"]).strip()
        if not name:
            return jsonify({"success": False, "message": "Ingredient name cannot be empty."}), 400
        inventory.ingredient_name = name

    if "minimum_stock" in data:
        try:
            minimum_stock = float(data["minimum_stock"])
        except (TypeError, ValueError):
            return jsonify({
                "success": False,
                "message": "Minimum stock must be a number."
            }), 400

        if minimum_stock < 0:
            return jsonify({
                "success": False,
                "message": "Minimum stock cannot be negative."
            }), 400

        inventory.minimum_stock = minimum_stock

    if "cost_per_unit" in data:
        try:
            inventory.cost_per_unit = max(0.0, float(data["cost_per_unit"]))
        except (TypeError, ValueError):
            pass

    if "batch_number" in data:
        inventory.batch_number = data["batch_number"]
    if "supplier_id" in data:
        inventory.supplier_id = data["supplier_id"]
    if "storage_location" in data:
        inventory.storage_location = data["storage_location"]
    if "unit" in data:
        inventory.unit = data["unit"]

    if "expiry_date" in data:
        if data["expiry_date"]:
            try:
                inventory.expiry_date = datetime.strptime(data["expiry_date"], "%Y-%m-%d").date()
            except ValueError:
                return jsonify({"success": False, "message": "Expiry date must be YYYY-MM-DD."}), 400
        else:
            inventory.expiry_date = None

    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Inventory updated successfully.",
        "inventory": inventory.to_dict()
    })


# -------------------------
# Delete Inventory Item
# -------------------------

@inventory_bp.route("/<int:item_id>", methods=["DELETE"])
def delete_inventory(item_id):
    inventory = db.session.get(Inventory, item_id)
    if not inventory:
        return jsonify({
            "success": False,
            "message": "Inventory item not found."
        }), 404

    try:
        RecipeIngredient.query.filter_by(inventory_id=item_id).update({"inventory_id": None})
        StockTransaction.query.filter_by(inventory_id=item_id).delete()
        db.session.delete(inventory)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Inventory item deleted successfully."
        })
    except Exception as error:
        db.session.rollback()
        return jsonify({
            "success": False,
            "message": f"Failed to delete inventory item: {str(error)}"
        }), 500


# -------------------------
# Receive Supplier Shipment (Stock In)
# -------------------------

@inventory_bp.route("/<int:kitchen_id>/receive", methods=["POST"])
def receive_shipment(kitchen_id):
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    data = request.get_json() or {}
    ingredient_name = str(data.get("ingredient_name", "")).strip()
    quantity = data.get("quantity")

    if not ingredient_name or quantity is None:
        return jsonify({"success": False, "message": "ingredient_name and quantity are required."}), 400

    try:
        quantity = float(quantity)
        if quantity <= 0:
            return jsonify({"success": False, "message": "Quantity must be greater than zero."}), 400
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Quantity must be a valid number."}), 400

    unit = str(data.get("unit", "kg")).strip().lower()
    cost_per_unit = float(data.get("cost_per_unit", 0.0))
    batch_number = data.get("batch_number")
    supplier_id = data.get("supplier_id")
    notes = data.get("notes", "Supplier delivery received")

    expiry_date = None
    if data.get("expiry_date"):
        try:
            expiry_date = datetime.strptime(data["expiry_date"], "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"success": False, "message": "expiry_date must be YYYY-MM-DD."}), 400

    existing = Inventory.query.filter(
        Inventory.kitchen_id == kitchen_id,
        db.func.lower(Inventory.ingredient_name) == ingredient_name.lower()
    ).first()

    if existing:
        old_qty = float(existing.quantity or 0)
        existing.quantity = round(old_qty + quantity, 3)
        if expiry_date:
            existing.expiry_date = expiry_date
        if cost_per_unit > 0:
            existing.cost_per_unit = cost_per_unit
        if batch_number:
            existing.batch_number = batch_number
        if supplier_id:
            existing.supplier_id = supplier_id

        inv_item = existing
        action = "updated"
    else:
        new_item = Inventory(
            kitchen_id=kitchen_id,
            ingredient_name=ingredient_name,
            quantity=quantity,
            unit=unit,
            minimum_stock=float(data.get("minimum_stock", 5.0)),
            cost_per_unit=cost_per_unit,
            batch_number=batch_number,
            supplier_id=supplier_id,
            expiry_date=expiry_date
        )
        db.session.add(new_item)
        db.session.flush()
        inv_item = new_item
        action = "created"

    # Audit transaction
    tx = StockTransaction(
        kitchen_id=kitchen_id,
        inventory_id=inv_item.id,
        ingredient_name=inv_item.ingredient_name,
        transaction_type="purchase_receipt",
        quantity_change=quantity,
        remaining_balance=inv_item.quantity,
        unit=unit,
        unit_cost=cost_per_unit,
        total_cost=round(quantity * cost_per_unit, 2),
        reference_id=data.get("po_number"),
        notes=notes
    )
    db.session.add(tx)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Shipment received! Restocked {inv_item.ingredient_name}: +{quantity} {inv_item.unit}.",
        "action": action,
        "inventory": inv_item.to_dict()
    }), 200 if action == "updated" else 201


# -------------------------
# Stock Movement Transactions History
# -------------------------

@inventory_bp.route("/<int:kitchen_id>/transactions", methods=["GET"])
def get_stock_transactions(kitchen_id):
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    page = request.args.get("page", 1, type=int)
    limit = request.args.get("limit", 50, type=int)

    query = StockTransaction.query.filter_by(kitchen_id=kitchen_id).order_by(StockTransaction.created_at.desc())
    total = query.count()
    txs = query.offset((page - 1) * limit).limit(limit).all()

    return jsonify({
        "success": True,
        "total": total,
        "page": page,
        "limit": limit,
        "transactions": [t.to_dict() for t in txs]
    })
