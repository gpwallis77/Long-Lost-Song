import os
import logging
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix

from config import LOCAL_MODE

logging.basicConfig(level=logging.DEBUG)

class Base(DeclarativeBase):
    pass

app = Flask(__name__)

@app.context_processor
def inject_local_mode():
    return {"local_mode": LOCAL_MODE}

app.secret_key = os.environ.get("SESSION_SECRET") or "long-lost-music-local-dev-key"
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

if LOCAL_MODE:
    db_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "instance",
        "long_lost_music.db",
    )
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
}

db = SQLAlchemy(app, model_class=Base)

with app.app_context():
    import models  # noqa: F401
    db.create_all()
    logging.info("Database tables created successfully")
