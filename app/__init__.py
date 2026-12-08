"""Application factory."""
import sqlite3

from flask import Flask

from app.config import Config
from app.database import init_databases, remove_sessions


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY environment variable is required.")

    print("SQLite version: {}".format(sqlite3.sqlite_version))

    init_databases(app.config["CPR_DB_PATH"], app.config["USERS_DB_PATH"])
    app.teardown_appcontext(remove_sessions)

    return app
