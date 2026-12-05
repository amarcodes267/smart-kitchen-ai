from backend.utils.database import db


class MenuItem(db.Model):
    __tablename__ = "menu_items"

    id = db.Column(db.Integer, primary_key=True)

    kitchen_id = db.Column(
        db.Integer,
        db.ForeignKey("kitchens.id"),
        nullable=False,
        index=True
    )

    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(100), nullable=True)
    price = db.Column(db.Float, nullable=True)

    serving_unit = db.Column(
        db.String(50),
        nullable=False,
        default="servings"
    )

    portion_size = db.Column(
        db.String(50),
        nullable=True,
        default="Standard"
    )

    prep_time_minutes = db.Column(
        db.Integer,
        nullable=False,
        default=15
    )

    cost_per_serving = db.Column(
        db.Float,
        nullable=True
    )

    is_available = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    image_url = db.Column(
        db.String(500),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    def to_dict(self):
        sell_price = float(self.price or 0.0)
        cogs = float(self.cost_per_serving or 0.0)
        profit_margin = round(sell_price - cogs, 2)
        profit_pct = round((profit_margin / sell_price * 100), 1) if sell_price > 0 else 0.0

        return {
            "id": self.id,
            "kitchen_id": self.kitchen_id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "price": sell_price,
            "serving_unit": self.serving_unit,
            "portion_size": self.portion_size,
            "prep_time_minutes": self.prep_time_minutes,
            "cost_per_serving": cogs,
            "profit_margin": profit_margin,
            "profit_percentage": profit_pct,
            "is_available": self.is_available,
            "image_url": self.image_url,
            "has_recipe": (self.recipes.first() is not None) if hasattr(self, "recipes") else False,
            "created_at": (
                self.created_at.isoformat()
                if self.created_at else None
            )
        }
