from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadTimeSignature
from backend.utils.database import db
from backend.utils.config import Config


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False,
        index=True
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(20),
        nullable=False,
        default="chef"
    )

    kitchen_id = db.Column(
        db.Integer,
        db.ForeignKey("kitchens.id"),
        nullable=True,
        index=True
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    # Relationship to Kitchen
    kitchen = db.relationship("Kitchen", backref=db.backref("users", lazy="dynamic"))

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password: str) -> bool:
        if not self.password_hash or not password:
            return False
        return check_password_hash(self.password_hash, password)

    def generate_auth_token(self, expires_sec: int = 86400) -> str:
        s = URLSafeTimedSerializer(Config.SECRET_KEY)
        return s.dumps({
            "user_id": self.id,
            "username": self.username,
            "role": self.role,
            "kitchen_id": self.kitchen_id
        }, salt="smart-kitchen-auth")

    @staticmethod
    def verify_auth_token(token: str, max_age: int = 86400):
        s = URLSafeTimedSerializer(Config.SECRET_KEY)
        try:
            data = s.loads(token, salt="smart-kitchen-auth", max_age=max_age)
        except (SignatureExpired, BadTimeSignature, Exception):
            return None
        user_id = data.get("user_id")
        if not user_id:
            return None
        return db.session.get(User, user_id)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "role": self.role,
            "kitchen_id": self.kitchen_id,
            "kitchen_name": self.kitchen.name if self.kitchen else None,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

