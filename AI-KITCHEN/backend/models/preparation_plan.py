from backend.utils.database import db


class PreparationPlan(db.Model):
    """Chef-approved kitchen preparation batch plan derived from AI demand predictions."""
    __tablename__ = "preparation_plans"

    id = db.Column(db.Integer, primary_key=True)

    kitchen_id = db.Column(
        db.Integer,
        db.ForeignKey("kitchens.id"),
        nullable=False,
        index=True
    )

    plan_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(50), nullable=False, default="draft")  # draft, approved, in_prep, completed
    total_dishes = db.Column(db.Integer, nullable=False, default=0)
    total_portions = db.Column(db.Integer, nullable=False, default=0)
    approved_by = db.Column(db.String(100), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )
    updated_at = db.Column(
        db.DateTime,
        server_default=db.func.now(),
        onupdate=db.func.now()
    )

    items = db.relationship(
        "PreparationPlanItem",
        backref="preparation_plan",
        lazy=True,
        cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "kitchen_id": self.kitchen_id,
            "plan_date": self.plan_date.isoformat(),
            "status": self.status,
            "total_dishes": self.total_dishes,
            "total_portions": self.total_portions,
            "approved_by": self.approved_by,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "items": [item.to_dict() for item in self.items]
        }


class PreparationPlanItem(db.Model):
    __tablename__ = "preparation_plan_items"

    id = db.Column(db.Integer, primary_key=True)

    plan_id = db.Column(
        db.Integer,
        db.ForeignKey("preparation_plans.id"),
        nullable=False,
        index=True
    )

    menu_item_id = db.Column(
        db.Integer,
        db.ForeignKey("menu_items.id"),
        nullable=False
    )

    dish_name = db.Column(db.String(150), nullable=False)
    predicted_demand = db.Column(db.Integer, nullable=False, default=0)
    safety_buffer = db.Column(db.Integer, nullable=False, default=2)
    recommended_prep = db.Column(db.Integer, nullable=False, default=0)
    actual_prep = db.Column(db.Integer, nullable=True)
    morning_batch = db.Column(db.Integer, nullable=False, default=0)
    evening_line_finish = db.Column(db.Integer, nullable=False, default=0)
    station = db.Column(db.String(50), nullable=False, default="Main Line")  # Grill, Sauté, Prep, Pastry, Wok
    priority = db.Column(db.String(20), nullable=False, default="medium")  # high, medium, low
    estimated_prep_minutes = db.Column(db.Integer, nullable=False, default=20)
    stock_status = db.Column(db.String(50), nullable=False, default="sufficient")  # sufficient, low_warning, critical_shortage

    def to_dict(self):
        return {
            "id": self.id,
            "plan_id": self.plan_id,
            "menu_item_id": self.menu_item_id,
            "dish_name": self.dish_name,
            "predicted_demand": self.predicted_demand,
            "safety_buffer": self.safety_buffer,
            "recommended_prep": self.recommended_prep,
            "actual_prep": self.actual_prep,
            "morning_batch": self.morning_batch,
            "evening_line_finish": self.evening_line_finish,
            "station": self.station,
            "priority": self.priority,
            "estimated_prep_minutes": self.estimated_prep_minutes,
            "stock_status": self.stock_status
        }
