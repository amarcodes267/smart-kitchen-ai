from backend.utils.database import db


class Waste(db.Model):
    __tablename__ = "waste"

    id = db.Column(db.Integer, primary_key=True)

    kitchen_id = db.Column(
        db.Integer,
        db.ForeignKey("kitchens.id"),
        nullable=False,
        index=True
    )

    menu_item_id = db.Column(
        db.Integer,
        db.ForeignKey("menu_items.id"),
        nullable=True,
        index=True
    )

    waste_date = db.Column(
        db.Date,
        nullable=False,
        index=True
    )

    quantity_wasted = db.Column(
        db.Float,
        nullable=False,
        default=0
    )

    unit = db.Column(
        db.String(50),
        nullable=False,
        default="servings"
    )

    reason = db.Column(
        db.String(255),
        nullable=True
    )

    waste_type = db.Column(
        db.String(50),
        nullable=False,
        default="spoilage"  # spoilage, overproduction, prep_error, expired, plate_return
    )

    item_type = db.Column(
        db.String(50),
        nullable=False,
        default="prepared_dish"  # prepared_dish, raw_ingredient
    )

    estimated_cost = db.Column(
        db.Float,
        nullable=True,
        default=0
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    menu_item = db.relationship(
        "MenuItem",
        foreign_keys=[menu_item_id],
        lazy=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "kitchen_id": self.kitchen_id,
            "menu_item_id": self.menu_item_id,
            "dish_name": self.menu_item.name if self.menu_item else "Kitchen Batch",
            "waste_date": (
                self.waste_date.isoformat()
                if self.waste_date else None
            ),
            "quantity_wasted": self.quantity_wasted,
            "unit": self.unit,
            "reason": self.reason,
            "waste_type": self.waste_type,
            "item_type": self.item_type,
            "estimated_cost": round(self.estimated_cost or 0.0, 2),
            "created_at": (
                self.created_at.isoformat()
                if self.created_at else None
            )
        }
