from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text

from backend.utils.config import Config


db = SQLAlchemy()


def init_db(app):
    app.config.setdefault(
        "SQLALCHEMY_DATABASE_URI",
        Config.SQLALCHEMY_DATABASE_URI
    )
    app.config.setdefault(
        "SQLALCHEMY_TRACK_MODIFICATIONS",
        False
    )
    db.init_app(app)


def ensure_schema_compatibility():
    """Apply additive schema changes required across all commercial modules safely."""
    db.create_all()
    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())
    missing_columns = []

    # 1. menu_items
    if "menu_items" in existing_tables:
        menu_cols = {col["name"] for col in inspector.get_columns("menu_items")}
        if "price" not in menu_cols:
            missing_columns.append("ALTER TABLE menu_items ADD COLUMN price FLOAT")
        if "cost_per_serving" not in menu_cols:
            missing_columns.append("ALTER TABLE menu_items ADD COLUMN cost_per_serving FLOAT")
        if "image_url" not in menu_cols:
            missing_columns.append("ALTER TABLE menu_items ADD COLUMN image_url VARCHAR(500)")
        if "description" not in menu_cols:
            missing_columns.append("ALTER TABLE menu_items ADD COLUMN description TEXT")
        if "prep_time_minutes" not in menu_cols:
            missing_columns.append("ALTER TABLE menu_items ADD COLUMN prep_time_minutes INTEGER DEFAULT 15")
        if "is_available" not in menu_cols:
            missing_columns.append("ALTER TABLE menu_items ADD COLUMN is_available BOOLEAN DEFAULT 1")
        if "portion_size" not in menu_cols:
            missing_columns.append("ALTER TABLE menu_items ADD COLUMN portion_size VARCHAR(50) DEFAULT 'Standard'")

    # 2. inventory
    if "inventory" in existing_tables:
        inv_cols = {col["name"] for col in inspector.get_columns("inventory")}
        if "cost_per_unit" not in inv_cols:
            missing_columns.append("ALTER TABLE inventory ADD COLUMN cost_per_unit FLOAT DEFAULT 0.0")
        if "batch_number" not in inv_cols:
            missing_columns.append("ALTER TABLE inventory ADD COLUMN batch_number VARCHAR(100)")
        if "supplier_id" not in inv_cols:
            missing_columns.append("ALTER TABLE inventory ADD COLUMN supplier_id INTEGER")
        if "storage_location" not in inv_cols:
            missing_columns.append("ALTER TABLE inventory ADD COLUMN storage_location VARCHAR(100) DEFAULT 'Main Cold Storage'")

    # 3. waste
    if "waste" in existing_tables:
        waste_cols = {col["name"] for col in inspector.get_columns("waste")}
        if "waste_type" not in waste_cols:
            missing_columns.append("ALTER TABLE waste ADD COLUMN waste_type VARCHAR(50) DEFAULT 'spoilage'")
        if "item_type" not in waste_cols:
            missing_columns.append("ALTER TABLE waste ADD COLUMN item_type VARCHAR(50) DEFAULT 'prepared_dish'")

    if missing_columns:
        with db.engine.begin() as connection:
            for statement in missing_columns:
                try:
                    connection.execute(text(statement))
                except Exception:
                    pass

    # Ensure performance indexes exist safely
    index_statements = [
        "CREATE INDEX IF NOT EXISTS ix_menu_items_kitchen_id ON menu_items (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_inventory_kitchen_id ON inventory (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_sales_kitchen_id ON sales (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_sales_menu_item_id ON sales (menu_item_id)",
        "CREATE INDEX IF NOT EXISTS ix_sales_sale_date ON sales (sale_date)",
        "CREATE INDEX IF NOT EXISTS ix_waste_kitchen_id ON waste (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_waste_menu_item_id ON waste (menu_item_id)",
        "CREATE INDEX IF NOT EXISTS ix_waste_waste_date ON waste (waste_date)",
        "CREATE INDEX IF NOT EXISTS ix_predictions_kitchen_id ON predictions (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_predictions_menu_item_id ON predictions (menu_item_id)",
        "CREATE INDEX IF NOT EXISTS ix_predictions_prediction_date ON predictions (prediction_date)",
        "CREATE INDEX IF NOT EXISTS ix_alerts_kitchen_id ON alerts (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_alerts_is_read ON alerts (is_read)",
        "CREATE INDEX IF NOT EXISTS ix_users_kitchen_id ON users (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_suppliers_kitchen_id ON suppliers (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_purchase_orders_kitchen_id ON purchase_orders (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_stock_transactions_kitchen_id ON stock_transactions (kitchen_id)",
        "CREATE INDEX IF NOT EXISTS ix_stock_transactions_inventory_id ON stock_transactions (inventory_id)",
        "CREATE INDEX IF NOT EXISTS ix_preparation_plans_kitchen_id ON preparation_plans (kitchen_id)",
    ]
    with db.engine.begin() as connection:
        for stmt in index_statements:
            try:
                connection.execute(text(stmt))
            except Exception:
                pass
