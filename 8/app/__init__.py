"""Application factory."""
import sqlite3
from datetime import timedelta

from flask import Flask, redirect, render_template, request, session, url_for

from config import Config
from app.db import close_dbs, connect_ro, connect_rw, init_users_db
from app.models import StoredSecret


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.permanent_session_lifetime = timedelta(minutes=app.config["SESSION_MINUTES"])

    print(f"SQLite version: {sqlite3.sqlite_version}")

    # users.db: create tables (only here, never in cpr_synthetic.db).
    init_users_db(app.config["USERS_DB_PATH"])

    # Secrets: use .env values, otherwise generate once and keep them in users.db.
    conn = connect_rw(app.config["USERS_DB_PATH"])
    try:
        if not app.config["SECRET_KEY"] or app.config["SECRET_KEY"] == "change-me":
            app.config["SECRET_KEY"] = StoredSecret.get_or_create(conn, "flask_secret_key")
        if not app.config["JWT_SECRET"] or app.config["JWT_SECRET"] == "change-me":
            app.config["JWT_SECRET"] = StoredSecret.get_or_create(conn, "jwt_secret")
    finally:
        conn.close()

    # Fail fast if cpr_synthetic.db is missing or unreadable (read-only open).
    ro = connect_ro(app.config["CPR_DB_PATH"])
    ro.execute("SELECT 1 FROM persons LIMIT 1")
    ro.close()

    from app.services.auth_service import bootstrap_admin
    from app.services.security import csrf_token, load_current_user, verify_csrf
    bootstrap_admin(app.config)

    @app.before_request
    def _before():
        # Logout after the session already expired: just go to login instead of a CSRF error.
        if request.endpoint == "auth.logout" and "user_id" not in session:
            return redirect(url_for("auth.login"))
        verify_csrf()
        load_current_user()

    errors = {
        400: ("Something went wrong", "The form could not be accepted. It may have expired; please reload the page and try again."),
        403: ("No access", "Your role does not give access to this page."),
        404: ("Page not found", "The page you asked for does not exist."),
        405: ("Not allowed", "This action is not allowed here."),
    }

    def _error(e):
        heading, message = errors.get(e.code, ("Error", "Something went wrong."))
        return render_template("error.html", code=e.code, heading=heading, message=message), e.code

    for code in errors:
        app.register_error_handler(code, _error)

    @app.after_request
    def _headers(resp):
        resp.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    app.jinja_env.globals["csrf_token"] = csrf_token

    from app.routes.admin_routes import bp as admin_bp
    from app.routes.auth_routes import bp as auth_bp
    from app.routes.guardian_routes import bp as guardian_bp
    from app.routes.journal_routes import bp as journal_bp
    from app.routes.main_routes import bp as main_bp
    from app.routes.pharmacy_routes import bp as pharmacy_bp
    for blueprint in (auth_bp, main_bp, journal_bp, guardian_bp, admin_bp, pharmacy_bp):
        app.register_blueprint(blueprint)

    app.teardown_appcontext(close_dbs)
    return app
