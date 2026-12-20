"""App factory."""
import sqlite3

from flask import Flask

from .config import build_config
from .db import check_cpr_db, close_dbs, get_or_create_secret, init_users_db


def create_app():
    app = Flask(__name__)
    app.config.from_object(build_config())

    print(f"SQLite version: {sqlite3.sqlite_version}")

    init_users_db(app.config["USERS_DB_PATH"])
    check_cpr_db(app.config["CPR_DB_PATH"])

    users_db = app.config["USERS_DB_PATH"]
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = get_or_create_secret(users_db, "flask_secret_key")
    if not app.config["JWT_SECRET"]:
        app.config["JWT_SECRET"] = get_or_create_secret(users_db, "jwt_secret")

    app.teardown_appcontext(close_dbs)

    from . import security
    app.before_request(security.check_csrf)
    app.before_request(security.load_current_user)
    app.after_request(security.set_security_headers)
    app.jinja_env.globals["csrf_token"] = security.csrf_token

    from .routes import admin, auth, guardian, journal, pages, pharmacist
    for module in (auth, pages, journal, guardian, admin, pharmacist):
        app.register_blueprint(module.bp)

    _register_error_pages(app)

    from .services.auth_service import ensure_admin
    with app.app_context():
        print(ensure_admin(app.config["ADMIN_CPR"], app.config["ADMIN_PASSWORD"]))

    return app


ERROR_TEXT = {
    400: ("Bad request", "The form could not be accepted. Reload the page and try again."),
    403: ("Access denied", "You do not have permission to see this page."),
    404: ("Page not found", "The page you are looking for does not exist."),
    405: ("Not allowed", "This action is not allowed here."),
    413: ("Too large", "The submitted form was too large."),
}


def _register_error_pages(app):
    """Friendly error pages (no stack traces, no new routes)."""
    from flask import render_template

    def handler(error):
        title, message = ERROR_TEXT[error.code]
        return render_template("error.html", code=error.code, title=title,
                               message=message), error.code

    for code in ERROR_TEXT:
        app.register_error_handler(code, handler)
