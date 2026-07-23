"""
Admin blueprint routes — all require role == 'admin'.

  GET   /admin/                → redirect to stats
  GET   /admin/stats           → dashboard with key metrics
  GET   /admin/users           → paginated user list (search by email)
  PATCH /admin/users/<id>      → toggle is_active
  GET   /admin/conversions     → all conversions, filterable
"""
import functools
from datetime import datetime, timezone, date

from flask import (
    render_template, redirect, url_for, request,
    flash, jsonify, abort,
)
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import func

from ..extensions import db
from ..models import User, Conversion
from . import admin_bp


# --------------------------------------------------------------------------- #
# admin_required decorator
# --------------------------------------------------------------------------- #
def admin_required(fn):
    """
    Decorator that:
    1. Requires a valid JWT (via @jwt_required).
    2. Looks up the user and verifies role == 'admin'.
    Must be stacked BELOW @admin_bp.route / ABOVE the view function.
    """
    @functools.wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user_id = int(get_jwt_identity())
        user = db.session.get(User, user_id)
        if not user or not user.is_admin():
            abort(403)
        return fn(*args, **kwargs)
    return wrapper


def _current_admin() -> User:
    user_id = int(get_jwt_identity())
    return db.session.get(User, user_id)


# --------------------------------------------------------------------------- #
# Root → redirect to stats
# --------------------------------------------------------------------------- #
@admin_bp.route("/")
@admin_required
def index():
    return redirect(url_for("admin.stats"))


# --------------------------------------------------------------------------- #
# Stats dashboard
# --------------------------------------------------------------------------- #
@admin_bp.route("/stats")
@admin_required
def stats():
    admin = _current_admin()

    total_users = db.session.query(func.count(User.id)).scalar()
    total_conversions = db.session.query(func.count(Conversion.id)).scalar()
    failed_count = (
        db.session.query(func.count(Conversion.id))
        .filter(Conversion.status == "failed")
        .scalar()
    )

    today_start = datetime.combine(date.today(), datetime.min.time()).replace(
        tzinfo=timezone.utc
    )
    conversions_today = (
        db.session.query(func.count(Conversion.id))
        .filter(Conversion.created_at >= today_start)
        .scalar()
    )

    stats_data = {
        "total_users": total_users,
        "total_conversions": total_conversions,
        "conversions_today": conversions_today,
        "failed_count": failed_count,
    }

    if request.accept_mimetypes.best_match(["application/json", "text/html"]) == "application/json":
        return jsonify(stats_data)

    return render_template("admin/stats.html", admin=admin, stats=stats_data)


# --------------------------------------------------------------------------- #
# Users list
# --------------------------------------------------------------------------- #
@admin_bp.route("/users")
@admin_required
def users():
    admin = _current_admin()
    page = request.args.get("page", 1, type=int)
    search = request.args.get("q", "").strip()
    per_page = 20

    query = User.query.order_by(User.created_at.desc())
    if search:
        query = query.filter(User.email.ilike(f"%{search}%"))

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    return render_template(
        "admin/users.html",
        admin=admin,
        users=pagination.items,
        pagination=pagination,
        search=search,
    )


# --------------------------------------------------------------------------- #
# Toggle user active status
# --------------------------------------------------------------------------- #
@admin_bp.route("/users/<int:user_id>", methods=["POST", "PATCH"])
@admin_required
def toggle_user(user_id: int):
    admin = _current_admin()
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    if user.id == admin.id:
        msg = "You cannot deactivate your own admin account."
        if request.is_json:
            return jsonify({"error": msg}), 400
        flash(msg, "warning")
        return redirect(url_for("admin.users"))

    user.is_active = not user.is_active
    db.session.commit()

    action = "activated" if user.is_active else "deactivated"
    if request.is_json:
        return jsonify({"id": user.id, "is_active": user.is_active, "action": action})

    flash(f"User {user.email} has been {action}.", "success")
    return redirect(url_for("admin.users"))


# --------------------------------------------------------------------------- #
# All conversions
# --------------------------------------------------------------------------- #
@admin_bp.route("/conversions")
@admin_required
def conversions():
    admin = _current_admin()
    page = request.args.get("page", 1, type=int)
    status_filter = request.args.get("status", "").strip()
    date_filter = request.args.get("date", "").strip()
    per_page = 25

    query = (
        Conversion.query
        .join(User, Conversion.user_id == User.id)
        .order_by(Conversion.created_at.desc())
    )

    if status_filter in ("pending", "success", "failed"):
        query = query.filter(Conversion.status == status_filter)

    if date_filter:
        try:
            filter_date = datetime.strptime(date_filter, "%Y-%m-%d").date()
            day_start = datetime.combine(filter_date, datetime.min.time()).replace(
                tzinfo=timezone.utc
            )
            day_end = datetime.combine(filter_date, datetime.max.time()).replace(
                tzinfo=timezone.utc
            )
            query = query.filter(
                Conversion.created_at >= day_start,
                Conversion.created_at <= day_end,
            )
        except ValueError:
            pass  # bad date format — ignore filter

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    return render_template(
        "admin/conversions.html",
        admin=admin,
        conversions=pagination.items,
        pagination=pagination,
        status_filter=status_filter,
        date_filter=date_filter,
    )
