from functools import wraps
import re
from flask import Blueprint, request, jsonify

from backend.utils.database import db
from backend.models.user import User
from backend.models.kitchen import Kitchen


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


# =========================================================
# TOKEN DECORATORS
# =========================================================

def get_current_user_from_request():
    """Extract user from Authorization header, X-Auth-Token, or cookie."""
    token = None
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
    elif "X-Auth-Token" in request.headers:
        token = request.headers.get("X-Auth-Token").strip()
    elif request.cookies.get("auth_token"):
        token = request.cookies.get("auth_token")

    if not token:
        return None

    return User.verify_auth_token(token)


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user_from_request()
        if not user or not user.is_active:
            return jsonify({
                "success": False,
                "message": "Authentication token missing, invalid, or expired."
            }), 401
        return f(user, *args, **kwargs)
    return decorated


def role_required(*allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(current_user, *args, **kwargs):
            if current_user.role not in allowed_roles:
                return jsonify({
                    "success": False,
                    "message": f"Access denied. Requires role in: {', '.join(allowed_roles)}."
                }), 403
            return f(current_user, *args, **kwargs)
        return decorated_function
    return decorator


# =========================================================
# AUTHENTICATION ENDPOINTS
# =========================================================

@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    username = str(data.get("username", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", "")).strip()
    role = str(data.get("role", "chef")).strip().lower()
    kitchen_id = data.get("kitchen_id")

    if not username or not email or not password:
        return jsonify({
            "success": False,
            "message": "username, email, and password are required."
        }), 400

    if len(password) < 6:
        return jsonify({
            "success": False,
            "message": "Password must be at least 6 characters long."
        }), 400

    email_regex = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    if not re.match(email_regex, email):
        return jsonify({
            "success": False,
            "message": "Please enter a valid email address."
        }), 400

    allowed_roles = {"admin", "manager", "chef", "cook"}
    if role not in allowed_roles:
        role = "chef"

    if User.query.filter_by(username=username).first():
        return jsonify({
            "success": False,
            "message": f"Username '{username}' is already registered."
        }), 409

    if User.query.filter_by(email=email).first():
        return jsonify({
            "success": False,
            "message": f"Email '{email}' is already registered."
        }), 409

    if kitchen_id:
        try:
            k = db.session.get(Kitchen, int(kitchen_id))
            if not k:
                kitchen_id = None
        except (ValueError, TypeError):
            kitchen_id = None

    user = User(
        username=username,
        email=email,
        role=role,
        kitchen_id=kitchen_id,
        is_active=True
    )
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    token = user.generate_auth_token()

    return jsonify({
        "success": True,
        "message": "User registered successfully.",
        "token": token,
        "user": user.to_dict()
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    identifier = str(data.get("username") or data.get("email", "")).strip().lower()
    password = str(data.get("password", "")).strip()

    if not identifier or not password:
        return jsonify({
            "success": False,
            "message": "Username/email and password are required."
        }), 400

    user = User.query.filter(
        (User.username.ilike(identifier)) | (User.email.ilike(identifier))
    ).first()

    if not user or not user.check_password(password):
        return jsonify({
            "success": False,
            "message": "Invalid credentials provided."
        }), 401

    if not user.is_active:
        return jsonify({
            "success": False,
            "message": "This account is inactive. Please contact your kitchen manager."
        }), 403

    token = user.generate_auth_token()

    return jsonify({
        "success": True,
        "message": "Login successful.",
        "token": token,
        "user": user.to_dict()
    }), 200


@auth_bp.route("/me", methods=["GET"])
@token_required
def get_current_profile(current_user):
    return jsonify({
        "success": True,
        "user": current_user.to_dict()
    })


@auth_bp.route("/logout", methods=["POST"])
def logout():
    return jsonify({
        "success": True,
        "message": "Logged out successfully."
    })

