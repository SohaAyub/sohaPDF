"""
Auth blueprint routes:
  POST /auth/register
  POST /auth/login
  POST /auth/logout
  GET  /auth/me
"""
from flask import (
    render_template, redirect, url_for, request,
    flash, jsonify, make_response,
)
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity,
    set_access_cookies, set_refresh_cookies,
    unset_jwt_cookies,
)
from sqlalchemy.exc import IntegrityError

from ..extensions import db, bcrypt, limiter
from ..models import User
from .forms import validate_register, validate_login
from . import auth_bp


# --------------------------------------------------------------------------- #
# Register
# --------------------------------------------------------------------------- #
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    # Accept both form-data (browser) and JSON (API clients)
    if request.is_json:
        data = request.get_json(silent=True) or {}
    else:
        data = request.form

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()

    error = validate_register(email, password, full_name)
    if error:
        if request.is_json:
            return jsonify({"error": error}), 422
        flash(error, "danger")
        return render_template("register.html"), 422

    pw_hash = bcrypt.generate_password_hash(password).decode("utf-8")
    user = User(email=email, password_hash=pw_hash, full_name=full_name)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        msg = "An account with that email already exists."
        if request.is_json:
            return jsonify({"error": msg}), 409
        flash(msg, "danger")
        return render_template("register.html"), 409

    if request.is_json:
        return jsonify({"message": "Account created. Please log in."}), 201

    flash("Account created! Please log in.", "success")
    return redirect(url_for("auth.login"))


# --------------------------------------------------------------------------- #
# Login
# --------------------------------------------------------------------------- #
@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if request.method == "GET":
        return render_template("login.html")

    if request.is_json:
        data = request.get_json(silent=True) or {}
    else:
        data = request.form

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    from .forms import validate_login
    error = validate_login(email, password)
    if error:
        if request.is_json:
            return jsonify({"error": error}), 422
        flash(error, "danger")
        return render_template("login.html"), 422

    user = User.query.filter_by(email=email).first()
    if not user or not bcrypt.check_password_hash(user.password_hash, password):
        msg = "Invalid email or password."
        if request.is_json:
            return jsonify({"error": msg}), 401
        flash(msg, "danger")
        return render_template("login.html"), 401

    if not user.is_active:
        msg = "Your account has been deactivated. Please contact support."
        if request.is_json:
            return jsonify({"error": msg}), 403
        flash(msg, "warning")
        return render_template("login.html"), 403

    # Create tokens — identity is the user's integer id (stored as string)
    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    if request.is_json:
        return jsonify(
            access_token=access_token,
            refresh_token=refresh_token,
            user=user.to_dict(),
        )

    # Browser path: set httpOnly cookies
    response = make_response(redirect(url_for("convert.dashboard")))
    set_access_cookies(response, access_token)
    set_refresh_cookies(response, refresh_token)
    return response


# --------------------------------------------------------------------------- #
# Refresh token
# --------------------------------------------------------------------------- #
@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    identity = get_jwt_identity()
    access_token = create_access_token(identity=identity)
    if request.is_json:
        return jsonify(access_token=access_token)
    response = make_response(redirect(request.referrer or url_for("convert.dashboard")))
    set_access_cookies(response, access_token)
    return response


# --------------------------------------------------------------------------- #
# Logout
# --------------------------------------------------------------------------- #
@auth_bp.route("/logout", methods=["POST"])
def logout():
    response = make_response(redirect(url_for("auth.login")))
    unset_jwt_cookies(response)
    flash("You have been logged out.", "info")
    return response


# --------------------------------------------------------------------------- #
# Current user profile
# --------------------------------------------------------------------------- #
@auth_bp.route("/me")
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(user.to_dict())
