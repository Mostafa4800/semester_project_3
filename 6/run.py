"""Start the server:  python run.py   (defaults to http://127.0.0.1:8002)"""
import os

from app import create_app

os.environ.setdefault("FLASK_SKIP_DOTENV", "1")  # our own .env loader is used

app = create_app()

if __name__ == "__main__":
    app.run(host=app.config["HOST"], port=app.config["PORT"], debug=False)
