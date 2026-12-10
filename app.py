"""App factory."""
import sqlite3

from flask import Flask

from config import Config
from db import check_cpr_db, close_dbs, init_users_db
from routes.auth import bp as auth_bp
from services.auth_service import ensure_admin
from services.csrf_service import init_csrf


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    print("SQLite version:", sqlite3.sqlite_version)
    init_users_db(app.config["USERS_DB_PATH"])
    print("cpr_synthetic.db (read-only) persons:",
          check_cpr_db(app.config["CPR_DB_PATH"]))
    if ensure_admin(app.config["USERS_DB_PATH"], app.config["CPR_DB_PATH"],
                    app.config["ADMIN_CPR"], app.config["ADMIN_PASSWORD"]):
        print("First admin created with CPR", app.config["ADMIN_CPR"],
              "(password in .env)")

    app.teardown_appcontext(close_dbs)
    init_csrf(app)
    app.register_blueprint(auth_bp)
    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host=Config.HOST, port=Config.PORT, debug=False)
