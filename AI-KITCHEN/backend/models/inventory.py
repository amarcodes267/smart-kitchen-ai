from backend.utils.database import db


class Inventory(db.Model):
    __tablename__ = "inventory"

    id = db.Column(db.Integer, primary_key=True)

    kitchen_id = db.Column(
        db.Integer,
        db.ForeignKey("kitchens.id"),
        nullable=False,
        index=True
    )

    ingredient_name = db.Column(
        db.String(150),
        nullable=False
    )

    quantity = db.Column(
        db.Float,
        nullable=False,
        default=0
    )

    unit = db.Column(
        db.String(50),
        nullable=False,
        default="kg"
    )

    minimum_stock = db.Column(
        db.Float,
        nullable=True,
        default=0
    )

    cost_per_unit = db.Column(
        db.Float,
        nullable=False,
        default=0.0
    )

    batch_number = db.Column(
        db.String(100),
        nullable=True
    )

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
        nullable=True
    )

    storage_location = db.Column(
        db.String(100),
        nullable=True,
        default="Main Cold Storage"
    )

    expiry_date = db.Column(
        db.Date,
        nullable=True
    )

    updated_at = db.Column(
        db.DateTime,
        server_default=db.func.now(),
        onupdate=db.func.now()
    )

    def to_dict(self):
        unit_cost = float(self.cost_per_unit or 0.0)
        qty = float(self.quantity or 0.0)
        return {
            "id": self.id,
            "kitchen_id": self.kitchen_id,
            "ingredient_name": self.ingredient_name,
            "quantity": qty,
            "unit": self.unit,
            "minimum_stock": float(self.minimum_stock or 0.0),
            "cost_per_unit": round(unit_cost, 2),
            "total_value": round(qty * unit_cost, 2),
            "batch_number": self.batch_number,
            "supplier_id": self.supplier_id,
            "storage_location": self.storage_location,
            "expiry_date": (
                self.expiry_date.isoformat()
                if self.expiry_date else None
            ),
            "updated_at": (
                self.updated_at.isoformat()
                if self.updated_at else None
            )
        }
