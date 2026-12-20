"""App factory."""
import sqlite3

from flask import Flask, g, render_template
from werkzeug.exceptions import HTTPException

from . import db
from .config import Config, load_dotenv
from .security import Cipher, apply_security_headers, csrf_token, verify_csrf


def create_app(overrides: dict | None = None) -> Flask:
    load_dotenv()
    cfg = Config()
    app = Flask(__name__)
    app.config.update(cfg.as_flask_dict())
    if overrides:
        app.config.update(overrides)

    print(f"[startup] sqlite3.sqlite_version = {sqlite3.sqlite_version}")

    # Encryption key is mandatory (medical data at rest).
    app.extensions["cipher"] = Cipher(app.config["DATA_ENCRYPTION_KEY"])

    # Databases: verify cpr db read-only, create tables ONLY in users.db.
    rows = db.check_cpr_db(app.config["CPR_DB_PATH"])
    print(f"[startup] cpr_synthetic.db opened read-only ({rows} persons)")
    db.init_users_db(app.config["USERS_DB_PATH"])
    print(f"[startup] users.db ready at {app.config['USERS_DB_PATH']}")
    db.init_app(app)

    from .services import auth_service, guardian_service
    with app.app_context():
        auth_service.ensure_secrets(app)
        auth_service.ensure_first_admin()

    from .routes import admin, auth, guardian, journal, main, pharmacist
    for module in (main, auth, journal, guardian, admin, pharmacist):
        app.register_blueprint(module.bp)

    @app.before_request
    def load_user_and_check_csrf():
        verify_csrf()
        g.user = auth_service.current_user_from_session()

    app.after_request(apply_security_headers)
    app.jinja_env.globals["csrf_token"] = csrf_token  # visible inside imported macros too

    @app.context_processor
    def inject():
        user = g.get("user")
        return {"current_user": user,
                "derived_roles": guardian_service.derived_roles(user) if user else []}

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return render_template("error.html", code=exc.code, name=exc.name,
                               description=exc.description), exc.code

    @app.errorhandler(Exception)
    def server_error(exc):  # never leak tracebacks
        app.logger.exception(exc)
        return render_template("error.html", code=500, name="Server error",
                               description="Something went wrong. Please try again."), 500

    return app
