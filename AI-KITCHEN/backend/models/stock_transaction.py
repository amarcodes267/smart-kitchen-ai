from backend.utils.database import db


class StockTransaction(db.Model):
    """Auditable movement ledger for all inventory adjustments, depletions, and receipts."""
    __tablename__ = "stock_transactions"

    id = db.Column(db.Integer, primary_key=True)

    kitchen_id = db.Column(
        db.Integer,
        db.ForeignKey("kitchens.id"),
        nullable=False,
        index=True
    )

    inventory_id = db.Column(
        db.Integer,
        db.ForeignKey("inventory.id"),
        nullable=False,
        index=True
    )

    ingredient_name = db.Column(db.String(150), nullable=False)
    transaction_type = db.Column(db.String(50), nullable=False)  # purchase_receipt, sales_depletion, waste, manual_adjustment
    quantity_change = db.Column(db.Float, nullable=False)  # positive for stock-in, negative for consumption
    remaining_balance = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(50), nullable=False, default="kg")
    unit_cost = db.Column(db.Float, nullable=True, default=0.0)
    total_cost = db.Column(db.Float, nullable=True, default=0.0)

    reference_id = db.Column(db.String(100), nullable=True)  # e.g. PO number, sale ID, waste ID
    notes = db.Column(db.String(300), nullable=True)

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now(),
        index=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "kitchen_id": self.kitchen_id,
            "inventory_id": self.inventory_id,
            "ingredient_name": self.ingredient_name,
            "transaction_type": self.transaction_type,
            "quantity_change": round(self.quantity_change, 3),
            "remaining_balance": round(self.remaining_balance, 3),
            "unit": self.unit,
            "unit_cost": round(self.unit_cost or 0.0, 2),
            "total_cost": round(self.total_cost or 0.0, 2),
            "reference_id": self.reference_id,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
