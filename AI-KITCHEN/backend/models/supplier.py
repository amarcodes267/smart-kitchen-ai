from backend.utils.database import db


class Supplier(db.Model):
    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True)

    kitchen_id = db.Column(
        db.Integer,
        db.ForeignKey("kitchens.id"),
        nullable=False,
        index=True
    )

    name = db.Column(db.String(150), nullable=False)
    contact_name = db.Column(db.String(150), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(150), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    rating = db.Column(db.Float, nullable=False, default=4.5)
    payment_terms = db.Column(db.String(100), nullable=False, default="Net 30")

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    # Relationships
    ingredients = db.relationship(
        "SupplierIngredient",
        backref="supplier",
        lazy=True,
        cascade="all, delete-orphan"
    )

    purchase_orders = db.relationship(
        "PurchaseOrder",
        backref="supplier",
        lazy=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "kitchen_id": self.kitchen_id,
            "name": self.name,
            "contact_name": self.contact_name,
            "phone": self.phone,
            "email": self.email,
            "address": self.address,
            "rating": self.rating,
            "payment_terms": self.payment_terms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "ingredient_count": len(self.ingredients) if self.ingredients else 0
        }


class SupplierIngredient(db.Model):
    __tablename__ = "supplier_ingredients"

    id = db.Column(db.Integer, primary_key=True)

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
        nullable=False,
        index=True
    )

    ingredient_name = db.Column(db.String(150), nullable=False, index=True)
    unit = db.Column(db.String(50), nullable=False, default="kg")
    unit_price = db.Column(db.Float, nullable=False, default=0.0)
    lead_time_days = db.Column(db.Integer, nullable=False, default=1)
    minimum_order_qty = db.Column(db.Float, nullable=False, default=1.0)
    is_preferred = db.Column(db.Boolean, nullable=False, default=True)

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    def to_dict(self):
        return {
            "id": self.id,
            "supplier_id": self.supplier_id,
            "ingredient_name": self.ingredient_name,
            "unit": self.unit,
            "unit_price": self.unit_price,
            "lead_time_days": self.lead_time_days,
            "minimum_order_qty": self.minimum_order_qty,
            "is_preferred": self.is_preferred,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
