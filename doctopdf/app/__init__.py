"""
Application factory.
Call create_app() to get a configured Flask instance.
"""
import os
from flask import Flask, render_template

from .config import config_map, Config
from .extensions import db, migrate, jwt, bcrypt, csrf, limiter


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )

    # ------------------------------------------------------------------
    # Load config
    # ------------------------------------------------------------------
    env = config_name or os.environ.get("FLASK_ENV", "production")
    app.config.from_object(config_map.get(env, Config))

    # Ensure upload/converted directories exist
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["CONVERTED_FOLDER"], exist_ok=True)

    # ------------------------------------------------------------------
    # Initialise extensions
    # ------------------------------------------------------------------
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    # ------------------------------------------------------------------
    # Register blueprints
    # ------------------------------------------------------------------
    from .auth import auth_bp
    from .convert import convert_bp
    from .admin import admin_bp

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(convert_bp, url_prefix="/convert")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    # ------------------------------------------------------------------
    # Template context processors
    # ------------------------------------------------------------------
    from datetime import datetime, timezone as _tz

    @app.context_processor
    def inject_globals():
        """Make `current_user` and `now` available in every template."""
        from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

        current_user = None
        try:
            verify_jwt_in_request(optional=True)
            uid = get_jwt_identity()
            if uid:
                from .models import User
                current_user = db.session.get(User, int(uid))
        except Exception:
            pass

        return {
            "current_user": current_user,
            "now": datetime.now(_tz.utc),
        }

    # ------------------------------------------------------------------
    # Root routes
    # ------------------------------------------------------------------
    @app.route("/")
    def landing():
        return render_template("landing.html")

    # ------------------------------------------------------------------
    # Error handlers
    # ------------------------------------------------------------------
    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def too_large(e):
        return render_template("errors/413.html"), 413

    @app.errorhandler(500)
    def server_error(e):
        return render_template("errors/500.html"), 500

    # ------------------------------------------------------------------
    # JWT error handlers — redirect browser clients to login
    # ------------------------------------------------------------------
    from flask import redirect, url_for

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return redirect(url_for("auth.login"))

    @jwt.unauthorized_loader
    def missing_token_callback(reason):
        return redirect(url_for("auth.login"))

    @jwt.invalid_token_loader
    def invalid_token_callback(reason):
        return redirect(url_for("auth.login"))

    return app
