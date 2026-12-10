"""App factory. No routes yet (Step 2)."""
import sqlite3

from flask import Flask

from config import Config
from db import check_cpr_db, close_dbs, init_users_db


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    print("SQLite version:", sqlite3.sqlite_version)
    init_users_db(app.config["USERS_DB_PATH"])
    print("cpr_synthetic.db (read-only) persons:",
          check_cpr_db(app.config["CPR_DB_PATH"]))

    app.teardown_appcontext(close_dbs)
    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host=Config.HOST, port=Config.PORT, debug=False)
