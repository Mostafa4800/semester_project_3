"""Application factory."""
import sqlite3

from flask import Flask

from app.config import Config
from app.database import UsersSession, init_databases, remove_sessions
from app.routes.auth import bp as auth_bp
from app.routes.pages import bp as pages_bp
from app.services.auth_service import ensure_admin


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY environment variable is required.")

    print("SQLite version: {}".format(sqlite3.sqlite_version))

    init_databases(app.config["CPR_DB_PATH"], app.config["USERS_DB_PATH"])
    app.teardown_appcontext(remove_sessions)

    ensure_admin(app.config["ADMIN_USERNAME"], app.config["ADMIN_PASSWORD"])
    UsersSession.remove()

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)

    return app
