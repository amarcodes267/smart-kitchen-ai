import io
from datetime import date, timedelta
import pytest
from app import app
from backend.utils.database import db
from backend.models.kitchen import Kitchen
from backend.models.menu import MenuItem
from backend.models.inventory import Inventory
from backend.models.sales import Sales
from backend.models.waste import Waste
from backend.models.prediction import Prediction
from backend.models.alert import Alert
from backend.models.recipe import Recipe, RecipeIngredient


@pytest.fixture(autouse=True)
def clean_db():
    with app.app_context():
        db.drop_all()
        db.create_all()
    yield
    with app.app_context():
        db.session.remove()


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


# ============================================================================
# 1. CASCADE DELETION TESTS
# ============================================================================

def test_kitchen_full_cascade_delete(client):
    """Verify that deleting a kitchen cascades to recipes, ingredients, predictions, alerts, sales, waste, inventory, and menu items."""
    with app.app_context():
        k = Kitchen(name="Cascade Master Kitchen")
        db.session.add(k)
        db.session.commit()
        k_id = k.id

        m = MenuItem(kitchen_id=k_id, name="Dum Biryani", price=250, cost_per_serving=100)
        inv = Inventory(kitchen_id=k_id, ingredient_name="Basmati Rice", quantity=25, unit="kg")
        db.session.add_all([m, inv])
        db.session.commit()
        m_id = m.id
        inv_id = inv.id

        # Recipe & ingredient
        rec = Recipe(kitchen_id=k_id, menu_item_id=m_id, food_item_name="Dum Biryani", yield_quantity=4)
        db.session.add(rec)
        db.session.commit()
        rec_id = rec.id

        ing = RecipeIngredient(recipe_id=rec_id, inventory_id=inv_id, name="Basmati Rice", quantity=500, unit="g")
        s = Sales(kitchen_id=k_id, menu_item_id=m_id, sale_date=date.today(), quantity_sold=15, revenue=3750)
        w = Waste(kitchen_id=k_id, menu_item_id=m_id, waste_date=date.today(), quantity_wasted=2, estimated_cost=200)
        p = Prediction(kitchen_id=k_id, menu_item_id=m_id, prediction_date=date.today() + timedelta(days=1), predicted_demand=18)
        a = Alert(kitchen_id=k_id, level="info", category="waste", title="Daily Waste", message="Waste logged.")
        db.session.add_all([ing, s, w, p, a])
        db.session.commit()

    # Now delete the kitchen via API
    res = client.delete(f"/api/kitchen/{k_id}")
    assert res.status_code == 200
    assert res.get_json()["success"] is True

    # Verify everything is cleaned up in DB
    with app.app_context():
        assert db.session.get(Kitchen, k_id) is None
        assert db.session.get(MenuItem, m_id) is None
        assert db.session.get(Inventory, inv_id) is None
        assert db.session.get(Recipe, rec_id) is None
        assert RecipeIngredient.query.filter_by(recipe_id=rec_id).count() == 0
        assert Sales.query.filter_by(kitchen_id=k_id).count() == 0
        assert Waste.query.filter_by(kitchen_id=k_id).count() == 0
        assert Prediction.query.filter_by(kitchen_id=k_id).count() == 0
        assert Alert.query.filter_by(kitchen_id=k_id).count() == 0


def test_menu_item_dissociates_recipe_on_delete(client):
    """Deleting a menu item must not fail if recipes link to it; it should disassociate menu_item_id to None."""
    with app.app_context():
        k = Kitchen(name="Recipe Test Kitchen")
        db.session.add(k)
        db.session.commit()
        m = MenuItem(kitchen_id=k.id, name="Paneer Tikka")
        db.session.add(m)
        db.session.commit()
        m_id = m.id

        rec = Recipe(kitchen_id=k.id, menu_item_id=m_id, food_item_name="Paneer Tikka Recipe")
        db.session.add(rec)
        db.session.commit()
        rec_id = rec.id

    res = client.delete(f"/api/menu/{m_id}")
    assert res.status_code == 200
    assert res.get_json()["success"] is True

    with app.app_context():
        assert db.session.get(MenuItem, m_id) is None
        updated_rec = db.session.get(Recipe, rec_id)
        assert updated_rec is not None
        assert updated_rec.menu_item_id is None


def test_inventory_dissociates_recipe_ingredient_on_delete(client):
    """Deleting an inventory item must not fail if recipe ingredients link to it; inventory_id should become None."""
    with app.app_context():
        k = Kitchen(name="Inv Test Kitchen")
        db.session.add(k)
        db.session.commit()
        inv = Inventory(kitchen_id=k.id, ingredient_name="Saffron", quantity=100, unit="g")
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

        rec = Recipe(kitchen_id=k.id, food_item_name="Kheer")
        db.session.add(rec)
        db.session.commit()

        ing = RecipeIngredient(recipe_id=rec.id, inventory_id=inv_id, name="Saffron", quantity=2, unit="g")
        db.session.add(ing)
        db.session.commit()
        ing_id = ing.id

    res = client.delete(f"/api/inventory/{inv_id}")
    assert res.status_code == 200
    assert res.get_json()["success"] is True

    with app.app_context():
        assert db.session.get(Inventory, inv_id) is None
        updated_ing = db.session.get(RecipeIngredient, ing_id)
        assert updated_ing is not None
        assert updated_ing.inventory_id is None


# ============================================================================
# 2. IMAGE UPLOAD VALIDATION & SECURITY HEADERS
# ============================================================================

def test_image_upload_magic_byte_validation(client):
    """Verify upload rejects disguised binary/script files with fake extensions."""
    with app.app_context():
        k = Kitchen(name="Upload Kitchen")
        db.session.add(k)
        db.session.commit()
        m = MenuItem(kitchen_id=k.id, name="Test Burger")
        db.session.add(m)
        db.session.commit()
        m_id = m.id

    # 1. Fake PNG file containing plain ASCII shell script
    fake_png = (io.BytesIO(b"#!/bin/bash\necho evil\n"), "malicious.png")
    res_fake = client.post(
        f"/api/menu/{m_id}/image",
        data={"image": fake_png},
        content_type="multipart/form-data"
    )
    assert res_fake.status_code == 400
    assert "Invalid image content" in res_fake.get_json()["message"]

    # 2. Valid PNG with proper magic bytes \x89PNG\r\n\x1a\n
    valid_png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"
    valid_png = (io.BytesIO(valid_png_bytes), "sample.png")
    res_valid = client.post(
        f"/api/menu/{m_id}/image",
        data={"image": valid_png},
        content_type="multipart/form-data"
    )
    assert res_valid.status_code == 200
    assert res_valid.get_json()["success"] is True
    image_url = res_valid.get_json()["image_url"]
    assert "/static/uploads/menu/" in image_url

    # Clean up uploaded test file
    import os
    from backend.routes.menu import UPLOAD_FOLDER
    filename = os.path.basename(image_url)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    if os.path.exists(filepath):
        try:
            os.remove(filepath)
        except OSError:
            pass


def test_production_security_headers_present(client):
    """Verify essential HTTP security headers are set on all responses."""
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


# ============================================================================
# 3. CENTRALIZED API ERROR HANDLERS
# ============================================================================

def test_centralized_api_404_handler(client):
    """API 404 calls must return standard JSON response, not HTML."""
    res = client.get("/api/unknown_endpoint_xyz")
    assert res.status_code == 404
    assert res.is_json
    data = res.get_json()
    assert data["success"] is False
    assert "API endpoint or resource not found" in data["message"]


# ============================================================================
# 4. PREPARATION SERVICE DOMAIN FALLBACK
# ============================================================================

def test_preparation_service_domain_fallback(client):
    """When unconfigured without external LLM keys, preparation API must provide realistic culinary estimation with HTTP 200."""
    res = client.post(
        "/api/preparation/",
        json={
            "ingredients": "5 kg Basmati Rice, 3 kg Chicken, 500 g Onions",
            "people": 25
        }
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert "Suggested servings to prepare" in data["estimate"]
    assert "conservative adjustment to reduce waste" in data["estimate"]


# ============================================================================
# 5. HEALTH CHECK CONNECTIVITY
# ============================================================================

def test_enhanced_health_check(client):
    """Health check reports application and live database connectivity status."""
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
