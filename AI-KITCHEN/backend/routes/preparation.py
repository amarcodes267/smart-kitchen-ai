from flask import Blueprint, jsonify, request

from backend.services.gemini_service import generate_text


preparation_bp = Blueprint(
    "preparation",
    __name__,
    url_prefix="/api/preparation",
)


@preparation_bp.route("/", methods=["POST"])
def estimate_preparation():
    data = request.get_json(silent=True) or {}
    ingredients = str(data.get("ingredients", "")).strip()
    people = data.get("people")

    if not ingredients:
        return jsonify({
            "success": False,
            "message": "Please provide the available ingredients and quantities.",
        }), 400

    if len(ingredients) > 2000:
        return jsonify({
            "success": False,
            "message": "Ingredients must be 2,000 characters or fewer.",
        }), 400

    try:
        people = int(people)
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Number of people must be a whole number.",
        }), 400

    if not 1 <= people <= 10000:
        return jsonify({
            "success": False,
            "message": "Number of people must be between 1 and 10,000.",
        }), 400

    prompt = f"""You are assisting a kitchen owner with an initial food-preparation estimate.
Number of people to serve: {people}
Available ingredients (including quantities supplied):
{ingredients}

Give a concise, practical response with these headings:
1. Suggested servings to prepare
2. Ingredient allocation or portions, only where supplied quantities support it
3. Assumptions and missing information
4. A conservative adjustment to reduce waste

Do not claim exact nutritional, safety, or inventory facts. If the ingredients or their
quantities do not identify a dish clearly enough, say so and explain what the owner
needs to confirm before preparing food."""

    estimate = generate_text(prompt)

    if not estimate:
        return jsonify({
            "success": False,
            "message": "Could not generate a preparation estimate.",
        }), 503

    return jsonify({
        "success": True,
        "estimate": estimate,
    })


@preparation_bp.route("/export/prep-sheet/<int:kitchen_id>", methods=["GET"])
def export_prep_sheet(kitchen_id):
    """Generate a structured, clipboard-ready daily prep sheet for line cooks."""
    from backend.utils.database import db
    from backend.models.kitchen import Kitchen
    from backend.models.menu import MenuItem
    from backend.services.demand_service import DemandAnalyzer
    from datetime import date, timedelta

    kitchen = db.session.get(Kitchen, kitchen_id)
    if not kitchen:
        return jsonify({"success": False, "message": "Kitchen not found."}), 404

    analyzer = DemandAnalyzer()
    demand_data = analyzer.analyze_kitchen_demand(kitchen_id, days=30)
    items = demand_data.get("items", [])

    tomorrow = date.today() + timedelta(days=1)

    prep_tasks = []
    for item in items:
        pred = float(item.get("predicted_demand_tomorrow", 0.0))
        buffer = max(1, int(pred * 0.10)) if pred > 5 else 0
        target = int(pred + buffer)
        batch_size = max(5, int(target / 2)) if target >= 10 else target

        prep_tasks.append({
            "menu_item_id": item["menu_item_id"],
            "dish_name": item["name"],
            "forecasted_demand": pred,
            "safety_buffer": buffer,
            "recommended_prep_target": target,
            "morning_batch": batch_size,
            "evening_line_finish": target - batch_size,
            "unit": "servings"
        })

    return jsonify({
        "success": True,
        "kitchen_id": kitchen_id,
        "kitchen_name": kitchen.name,
        "prep_date": tomorrow.isoformat(),
        "total_dishes": len(prep_tasks),
        "prep_sheet": prep_tasks
    })
