from flask import Flask, render_template

from app.config import Config
from app.extensions import db, migrate, login_manager, csrf


def Create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if not app.config.get("PASSWORD_PEPPER"):
        raise RuntimeError("Thiếu PASSWORD_PEPPER trong file .env")

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.modules.auth import auth_bp
    app.register_blueprint(auth_bp)

    @app.get("/")
    def home():
        # Trang tổng quan: chỉ render giao diện với dữ liệu mẫu (khai báo trong template).
        return render_template("index.html", active_page="dashboard", page_title="Tổng quan")

    return app