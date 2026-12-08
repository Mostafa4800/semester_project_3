"""Entry point: serves the app on 127.0.0.1:8002."""
from app import create_app
from app.config import Config

app = create_app()

if __name__ == "__main__":
    app.run(host=Config.HOST, port=Config.PORT)
