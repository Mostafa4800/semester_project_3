"""Entry point: python run.py  (host/port from APP_HOST/APP_PORT, default 127.0.0.1:8002)."""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host=app.config["APP_HOST"], port=app.config["APP_PORT"], debug=False)
