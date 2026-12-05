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
from backend.models.recipe import Recipe, RecipeIngredient
from backend.models.user import User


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
# 1. USER AUTHENTICATION & RBAC TESTS
# ============================================================================

def test_user_registration_and_login(client):
    """Verify user registration, password hashing, and token issuance."""
    # 1. Register with short password -> 400
    res_short = client.post("/api/auth/register", json={
        "username": "chef_mario",
        "email": "mario@kitchen.com",
        "password": "123"
    })
    assert res_short.status_code == 400
    assert "at least 6 characters" in res_short.get_json()["message"]

    # 2. Register with invalid email -> 400
    res_bad_email = client.post("/api/auth/register", json={
        "username": "chef_mario",
        "email": "invalid-email-address",
        "password": "secretpassword"
    })
    assert res_bad_email.status_code == 400

    # 3. Successful registration
    res_reg = client.post("/api/auth/register", json={
        "username": "chef_mario",
        "email": "mario@kitchen.com",
        "password": "securepassword123",
        "role": "chef"
    })
    assert res_reg.status_code == 201
    reg_data = res_reg.get_json()
    assert reg_data["success"] is True
    assert "token" in reg_data
    assert reg_data["user"]["username"] == "chef_mario"
    token = reg_data["token"]

    # 4. Duplicate registration -> 409
    res_dup = client.post("/api/auth/register", json={
        "username": "chef_mario",
        "email": "other@kitchen.com",
        "password": "anotherpassword"
    })
    assert res_dup.status_code == 409

    # 5. Login with invalid password -> 401
    res_wrong_pw = client.post("/api/auth/login", json={
        "username": "chef_mario",
        "password": "wrongpassword"
    })
    assert res_wrong_pw.status_code == 401

    # 6. Login successful with username
    res_login = client.post("/api/auth/login", json={
        "username": "chef_mario",
        "password": "securepassword123"
    })
    assert res_login.status_code == 200
    assert res_login.get_json()["success"] is True

    # 7. Access /me profile with token header
    res_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res_me.status_code == 200
    assert res_me.get_json()["user"]["email"] == "mario@kitchen.com"

    # 8. Access /me without token -> 401
    res_no_token = client.get("/api/auth/me")
    assert res_no_token.status_code == 401


# ============================================================================
# 2. BILL-OF-MATERIALS (BOM) INVENTORY AUTO-DEPLETION
# ============================================================================

def test_bom_inventory_auto_depletion_on_sale(client):
    """Verify that posting sales automatically deducts recipe ingredients from live inventory."""
    with app.app_context():
        k = Kitchen(name="BOM Bistro")
        db.session.add(k)
        db.session.commit()
        k_id = k.id

        m = MenuItem(kitchen_id=k_id, name="Artisan Pizza", price=300)
        # Starting inventory: 10 kg Flour, 5 kg Mozzarella
        inv_flour = Inventory(kitchen_id=k_id, ingredient_name="Flour", quantity=10.0, unit="kg")
        inv_cheese = Inventory(kitchen_id=k_id, ingredient_name="Mozzarella", quantity=5.0, unit="kg")
        db.session.add_all([m, inv_flour, inv_cheese])
        db.session.commit()
        m_id = m.id
        flour_id = inv_flour.id
        cheese_id = inv_cheese.id

        # Recipe for 2 pizzas requires: 500g Flour (0.5kg) and 300g Cheese (0.3kg)
        recipe = Recipe(kitchen_id=k_id, menu_item_id=m_id, food_item_name="Artisan Pizza", yield_quantity=2)
        db.session.add(recipe)
        db.session.commit()

        ing1 = RecipeIngredient(recipe_id=recipe.id, inventory_id=flour_id, name="Flour", quantity=500, unit="g")
        ing2 = RecipeIngredient(recipe_id=recipe.id, inventory_id=cheese_id, name="Mozzarella", quantity=300, unit="g")
        db.session.add_all([ing1, ing2])
        db.session.commit()

    # Post sale of 4 pizzas (scale factor = 4 / 2 = 2.0x)
    # Expected deduction: Flour = 500g * 2 = 1000g = 1.0 kg -> Remaining = 9.0 kg
    # Expected deduction: Cheese = 300g * 2 = 600g = 0.6 kg -> Remaining = 4.4 kg
    sale_payload = {
        "kitchen_id": k_id,
        "menu_item_id": m_id,
        "sale_date": date.today().isoformat(),
        "quantity_sold": 4
    }
    res_sale = client.post("/api/sales/", json=sale_payload)
    assert res_sale.status_code == 201
    data = res_sale.get_json()
    assert data["success"] is True
    assert "inventory_depleted" in data
    assert len(data["inventory_depleted"]) == 2

    with app.app_context():
        updated_flour = db.session.get(Inventory, flour_id)
        updated_cheese = db.session.get(Inventory, cheese_id)
        assert updated_flour.quantity == 9.0
        assert updated_cheese.quantity == 4.4


# ============================================================================
# 3. CSV POS SALES BATCH IMPORT
# ============================================================================

def test_pos_csv_sales_batch_import(client):
    """Verify importing sales records from CSV content with automatic item matching."""
    with app.app_context():
        k = Kitchen(name="POS Import Kitchen")
        db.session.add(k)
        db.session.commit()
        k_id = k.id

        m1 = MenuItem(kitchen_id=k_id, name="Veg Biryani", price=180)
        m2 = MenuItem(kitchen_id=k_id, name="Paneer Tikka", price=240)
        db.session.add_all([m1, m2])
        db.session.commit()

    csv_content = """Date,dish_name,quantity,price
2026-11-10,Veg Biryani,5,900
2026-11-10,Paneer Tikka,3,720
2026-11-11,Veg Biryani,8,1440
"""
    data = {
        "file": (io.BytesIO(csv_content.encode("utf-8")), "pos_daily_export.csv")
    }
    res = client.post(
        f"/api/sales/{k_id}/import-csv",
        data=data,
        content_type="multipart/form-data"
    )
    assert res.status_code == 201
    result = res.get_json()
    assert result["success"] is True
    assert result["imported_count"] == 3

    # Check imported sales in database
    with app.app_context():
        imported_sales = Sales.query.filter_by(kitchen_id=k_id).all()
        assert len(imported_sales) == 3


# ============================================================================
# 4. DATA EXPORT ENGINE (CSV & PREP SHEET)
# ============================================================================

def test_csv_exports_and_prep_sheet(client):
    """Verify CSV export endpoints and printable daily prep sheet."""
    with app.app_context():
        k = Kitchen(name="Export Kitchen")
        db.session.add(k)
        db.session.commit()
        k_id = k.id

        m = MenuItem(kitchen_id=k_id, name="Butter Chicken", price=320)
        inv = Inventory(kitchen_id=k_id, ingredient_name="Heavy Cream", quantity=8.0, unit="liters", minimum_stock=3.0)
        db.session.add_all([m, inv])
        db.session.commit()

        s = Sales(kitchen_id=k_id, menu_item_id=m.id, sale_date=date.today(), quantity_sold=12, revenue=3840)
        w = Waste(kitchen_id=k_id, menu_item_id=m.id, waste_date=date.today(), quantity_wasted=1.5, unit="servings", estimated_cost=150)
        db.session.add_all([s, w])
        db.session.commit()

    # 1. Sales CSV Export
    res_s = client.get(f"/api/analytics/export/sales/{k_id}")
    assert res_s.status_code == 200
    assert "text/csv" in res_s.content_type
    assert "Butter Chicken" in res_s.get_data(as_text=True)

    # 2. Waste CSV Export
    res_w = client.get(f"/api/analytics/export/waste/{k_id}")
    assert res_w.status_code == 200
    assert "text/csv" in res_w.content_type
    assert "1.5" in res_w.get_data(as_text=True)

    # 3. Inventory CSV Export
    res_inv = client.get(f"/api/analytics/export/inventory/{k_id}")
    assert res_inv.status_code == 200
    assert "text/csv" in res_inv.content_type
    assert "Heavy Cream" in res_inv.get_data(as_text=True)

    # 4. Daily Prep Sheet Clipboard Endpoint
    res_prep = client.get(f"/api/preparation/export/prep-sheet/{k_id}")
    assert res_prep.status_code == 200
    data_prep = res_prep.get_json()
    assert data_prep["success"] is True
    assert "prep_sheet" in data_prep


# ============================================================================
# 5. SERVER-SIDE PAGINATION & DATE FILTERING
# ============================================================================

def test_sales_and_waste_pagination(client):
    """Verify page and limit query parameters for large datasets."""
    with app.app_context():
        k = Kitchen(name="Pagination Kitchen")
        db.session.add(k)
        db.session.commit()
        k_id = k.id

        m = MenuItem(kitchen_id=k_id, name="Biryani", price=200)
        db.session.add(m)
        db.session.commit()

        # Seed 15 sales records
        for i in range(15):
            s = Sales(
                kitchen_id=k_id,
                menu_item_id=m.id,
                sale_date=date.today() - timedelta(days=i),
                quantity_sold=10 + i,
                revenue=(10 + i) * 200
            )
            db.session.add(s)
        db.session.commit()

    # Page 1, limit 5
    res_p1 = client.get(f"/api/sales/{k_id}?page=1&limit=5")
    assert res_p1.status_code == 200
    p1_data = res_p1.get_json()
    assert p1_data["total"] == 15
    assert len(p1_data["sales"]) == 5
    assert p1_data["page"] == 1

    # Page 2, limit 5
    res_p2 = client.get(f"/api/sales/{k_id}?page=2&limit=5")
    assert res_p2.status_code == 200
    p2_data = res_p2.get_json()
    assert len(p2_data["sales"]) == 5
    assert p2_data["page"] == 2


# ============================================================================
# 6. RAPID FLOOR WASTE, STOCK RECEIVING & POS LUNCH RUSH
# ============================================================================

def test_rapid_waste_logging(client):
    """Verify quick 1-tap floor waste logging with auto-calculated cost."""
    with app.app_context():
        k = Kitchen(name="Fast Waste Kitchen")
        db.session.add(k)
        db.session.commit()
        k_id = k.id

        m = MenuItem(kitchen_id=k_id, name="Grilled Salmon", cost_per_serving=65.0, price=220.0)
        db.session.add(m)
        db.session.commit()
        m_id = m.id

    # 1. Quick waste with linked menu item
    res = client.post("/api/waste/quick", json={
        "kitchen_id": k_id,
        "menu_item_id": m_id,
        "quantity": 2.5,
        "reason": "Overcooked"
    })
    assert res.status_code == 201
    data = res.get_json()
    assert data["success"] is True
    assert data["waste"]["quantity_wasted"] == 2.5
    assert data["waste"]["estimated_cost"] == 162.5  # 2.5 * 65.0
    assert "Logged 2.5 portions of Grilled Salmon" in data["message"]

    # 2. Quick waste without linked menu item (general kitchen scrap)
    res_general = client.post("/api/waste/quick", json={
        "kitchen_id": k_id,
        "quantity": 1.0,
        "reason": "Prep Scraps"
    })
    assert res_general.status_code == 201
    assert res_general.get_json()["waste"]["quantity_wasted"] == 1.0


def test_supplier_stock_receiving(client):
    """Verify supplier delivery receiving (stock-in) updates existing inventory and adds new items."""
    with app.app_context():
        k = Kitchen(name="Stock In Kitchen")
        db.session.add(k)
        db.session.commit()
        k_id = k.id

        # Existing inventory item
        inv = Inventory(kitchen_id=k_id, ingredient_name="Basmati Rice", quantity=10.0, unit="kg")
        db.session.add(inv)
        db.session.commit()

    # 1. Restock existing item
    res_update = client.post(f"/api/inventory/{k_id}/receive", json={
        "ingredient_name": "basmati rice",
        "quantity": 25.0,
        "unit": "kg",
        "expiry_date": "2026-12-31"
    })
    assert res_update.status_code == 200
    data_up = res_update.get_json()
    assert data_up["success"] is True
    assert data_up["inventory"]["quantity"] == 35.0  # 10 + 25
    assert data_up["action"] == "updated"

    # 2. Receive brand new item
    res_create = client.post(f"/api/inventory/{k_id}/receive", json={
        "ingredient_name": "Extra Virgin Olive Oil",
        "quantity": 5.0,
        "unit": "l"
    })
    assert res_create.status_code == 201
    data_cr = res_create.get_json()
    assert data_cr["success"] is True
    assert data_cr["inventory"]["quantity"] == 5.0
    assert data_cr["action"] == "created"


def test_pos_lunch_rush_simulation(client):
    """Verify POS lunch rush simulator logs multiple sales and triggers BOM inventory depletion."""
    with app.app_context():
        k = Kitchen(name="Lunch Rush Kitchen")
        db.session.add(k)
        db.session.commit()
        k_id = k.id

        # Inventory
        cheese = Inventory(kitchen_id=k_id, ingredient_name="Mozzarella", quantity=50.0, unit="kg")
        db.session.add(cheese)
        db.session.commit()
        cheese_id = cheese.id

        # Menu & Recipe
        pizza = MenuItem(kitchen_id=k_id, name="Margherita Pizza", price=180.0)
        db.session.add(pizza)
        db.session.commit()

        rec = Recipe(kitchen_id=k_id, menu_item_id=pizza.id, food_item_name="Margherita Pizza", yield_quantity=1.0)
        db.session.add(rec)
        db.session.commit()

        ing = RecipeIngredient(recipe_id=rec.id, inventory_id=cheese_id, name="Mozzarella", quantity=0.2, unit="kg")
        db.session.add(ing)
        db.session.commit()

    res = client.post(f"/api/sales/{k_id}/simulate-lunch")
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert data["total_revenue"] > 0
    assert data["total_portions"] > 0
    assert len(data["tickets"]) >= 1
    assert len(data["ingredients_depleted"]) >= 1

    # Check inventory was depleted
    with app.app_context():
        updated_cheese = db.session.get(Inventory, cheese_id)
        assert updated_cheese.quantity < 50.0

