import csv
import io
from flask import Blueprint, jsonify, request, Response

from backend.utils.database import db
from backend.models.sales import Sales
from backend.models.waste import Waste
from backend.models.inventory import Inventory
from backend.models.menu import MenuItem
from backend.models.kitchen import Kitchen
from backend.services.sales_analytics_service import SalesAnalytics, MenuIntelligence


analytics_bp = Blueprint(
    "analytics",
    __name__,
    url_prefix="/api/analytics",
)


sales_analyzer = SalesAnalytics()
menu_intel = MenuIntelligence()


# =========================================================
# CSV EXPORT ENGINE
# =========================================================

@analytics_bp.route("/export/sales/<int:kitchen_id>", methods=["GET"])
def export_sales_csv(kitchen_id):
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    sales = (
        Sales.query
        .filter_by(kitchen_id=kitchen_id)
        .order_by(Sales.sale_date.desc())
        .all()
    )

    menu_map = {m.id: m.name for m in MenuItem.query.filter_by(kitchen_id=kitchen_id).all()}

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Sale ID", "Date", "Menu Item ID", "Dish Name", "Quantity Sold", "Revenue ($)"])

    for s in sales:
        writer.writerow([
            s.id,
            s.sale_date.isoformat(),
            s.menu_item_id,
            menu_map.get(s.menu_item_id, "Unknown"),
            s.quantity_sold,
            round(float(s.revenue or 0), 2)
        ])

    csv_data = output.getvalue()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=sales_kitchen_{kitchen_id}.csv"}
    )


@analytics_bp.route("/export/waste/<int:kitchen_id>", methods=["GET"])
def export_waste_csv(kitchen_id):
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    waste_records = (
        Waste.query
        .filter_by(kitchen_id=kitchen_id)
        .order_by(Waste.waste_date.desc())
        .all()
    )

    menu_map = {m.id: m.name for m in MenuItem.query.filter_by(kitchen_id=kitchen_id).all()}

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Waste ID", "Date", "Menu Item ID", "Dish Name", "Quantity Wasted", "Unit", "Reason", "Cost ($)"])

    for w in waste_records:
        writer.writerow([
            w.id,
            w.waste_date.isoformat(),
            w.menu_item_id or "",
            menu_map.get(w.menu_item_id, "Unspecified"),
            w.quantity_wasted,
            w.unit,
            w.reason or "",
            round(float(w.estimated_cost or 0), 2)
        ])

    csv_data = output.getvalue()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=waste_kitchen_{kitchen_id}.csv"}
    )


@analytics_bp.route("/export/inventory/<int:kitchen_id>", methods=["GET"])
def export_inventory_csv(kitchen_id):
    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    inventory = (
        Inventory.query
        .filter_by(kitchen_id=kitchen_id)
        .order_by(Inventory.ingredient_name.asc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Inventory ID", "Ingredient Name", "Current Quantity", "Unit", "Minimum Par Stock", "Expiry Date"])

    for inv in inventory:
        writer.writerow([
            inv.id,
            inv.ingredient_name,
            inv.quantity,
            inv.unit,
            inv.minimum_stock,
            inv.expiry_date.isoformat() if inv.expiry_date else ""
        ])

    csv_data = output.getvalue()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=inventory_kitchen_{kitchen_id}.csv"}
    )


@analytics_bp.route("/sales/kitchen/<int:kitchen_id>", methods=["GET"])
def get_sales_analytics(kitchen_id):
    try:
        days = int(request.args.get("days", 30))
        days = max(1, min(days, 365))
    except (TypeError, ValueError):
        days = 30

    try:
        result = sales_analyzer.analyze_kitchen_sales(kitchen_id, days)
        return jsonify({"success": True, "analytics": result})
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 404
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500


@analytics_bp.route("/menu/kitchen/<int:kitchen_id>", methods=["GET"])
def get_menu_analytics(kitchen_id):
    try:
        result = menu_intel.analyze_menu(kitchen_id)
        return jsonify({"success": True, "analytics": result})
    except ValueError as error:
        return jsonify({"success": False, "message": str(error)}), 404
    except Exception as error:
        return jsonify({"success": False, "message": str(error)}), 500
