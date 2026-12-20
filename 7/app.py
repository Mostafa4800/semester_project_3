"""Application factory."""
import sqlite3

from flask import Flask, g, render_template

from config import Config
from db import check_person_db, close_dbs, get_person_db, get_user_db, init_users_db, open_person_db, open_user_db
from security import csrf_token, load_current_user, verify_csrf
from services import guardian_service, person_service
from services.auth_service import ensure_admin


def _bootstrap_admin(app: Flask) -> None:
    user_db = open_user_db(app.config["USERS_DB_PATH"])
    person_db = open_person_db(app.config["CPR_DB_PATH"])
    try:
        print("Admin bootstrap:", ensure_admin(user_db, person_db,
                                               app.config["ADMIN_CPR"], app.config["ADMIN_PASSWORD"]))
    finally:
        user_db.close()
        person_db.close()


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    print(f"SQLite version: {sqlite3.sqlite_version}")
    rows = check_person_db(app.config["CPR_DB_PATH"])  # read-only sanity check, fails fast
    print(f"cpr_synthetic.db opened read-only: {rows} persons")
    init_users_db(app.config["USERS_DB_PATH"])          # tables created ONLY here
    _bootstrap_admin(app)

    app.before_request(load_current_user)
    app.before_request(verify_csrf)
    app.teardown_appcontext(close_dbs)
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.after_request
    def security_headers(resp):
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'none'; object-src 'none'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.context_processor
    def nav():
        """Nav items for the current user (derived guardian role decides whether Journal shows)."""
        user = g.get("user")
        if user is None:
            return {"nav": [], "me": None}
        items = [("pages.dashboard", "Dashboard")]
        if user.person_id:                       # staff accounts without a person record have no journal
            items.append(("pages.my_journal", "My Journal"))
        is_guardian = user.person_id and guardian_service.effective_child_ids(get_user_db(), get_person_db(), user)
        if user.role == "doctor" or is_guardian:
            items.append(("journal.journal", "Journal"))
        if user.person_id:
            items.append(("guardian.guardian", "Guardian"))
        if user.role == "pharmacist":
            items.append(("pharmacy.pharmacist", "Drug store"))
        if user.role == "admin":
            items.append(("admin.admin", "Admin"))
        return {"nav": items, "me": person_service.display_name(get_person_db(), get_user_db(), user.id)}

    def error_page(err):
        code = getattr(err, "code", 500)
        return render_template("error.html", code=code, name=getattr(err, "name", "Error"),
                               description=getattr(err, "description", "")), code

    for code in (400, 403, 404, 405, 413):
        app.register_error_handler(code, error_page)

    from routes.admin import bp as admin_bp
    from routes.auth import bp as auth_bp
    from routes.guardian import bp as guardian_bp
    from routes.journal import bp as journal_bp
    from routes.pages import bp as pages_bp
    from routes.pharmacy import bp as pharmacy_bp
    for bp in (auth_bp, pages_bp, journal_bp, guardian_bp, admin_bp, pharmacy_bp):
        app.register_blueprint(bp)
    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host=application.config["HOST"], port=application.config["PORT"], debug=False)
