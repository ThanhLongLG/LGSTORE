import os

from flask import Flask, render_template
from flask_login import current_user, login_required
from app.config import Config
from app.extensions import db, migrate, login_manager, csrf
from app.formatting import format_money
from app.errors import register_error_pages
from app.security import register_security_headers


def Create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if not app.config.get("PASSWORD_PEPPER"):
        raise RuntimeError("Thiếu PASSWORD_PEPPER trong file .env")

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    app.jinja_env.filters["money"] = format_money

    # File tĩnh được trình duyệt giữ 1 năm; đường dẫn kèm ?v=<giờ sửa file>
    # nên sửa CSS/JS là người dùng nhận bản mới ngay.
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 60 * 60 * 24 * 365

    @app.url_defaults
    def add_static_version(endpoint, values):
        if endpoint == "static" and values.get("filename"):
            path = os.path.join(app.static_folder, values["filename"])
            if os.path.isfile(path):
                values.setdefault("v", int(os.path.getmtime(path)))

    from app.modules.auth import auth_bp
    app.register_blueprint(auth_bp)

    from app.modules.activity import activity_bp
    app.register_blueprint(activity_bp)

    from app.modules.users import users_bp
    app.register_blueprint(users_bp)

    from app.modules.categories import categories_bp
    app.register_blueprint(categories_bp)

    from app.modules.products import products_bp
    app.register_blueprint(products_bp)

    from app.modules.suppliers import suppliers_bp
    app.register_blueprint(suppliers_bp)

    from app.modules.warehouses import warehouses_bp
    app.register_blueprint(warehouses_bp)

    from app.modules.orders import orders_bp
    app.register_blueprint(orders_bp)

    from app.modules.documents import documents_bp
    app.register_blueprint(documents_bp)

    from app.modules.stock_movements import stock_movements_bp
    app.register_blueprint(stock_movements_bp)

    from app.modules.reports import reports_bp
    app.register_blueprint(reports_bp)

    from app.seed import seed_demo
    app.cli.add_command(seed_demo)
    
    from app.modules.api import api_bp
    app.register_blueprint(api_bp)

    from app.modules.dashboard import services as dashboard

    @app.context_processor
    def add_stock_alerts():
        # Chuông trên thanh đầu trang có ở mọi trang, nên mọi template đều cần biến này
        return {"stock_alerts": dashboard.low_stock_alerts()} if current_user.is_authenticated else {}

    @app.get("/")
    @login_required
    def home():
        return render_template("index.html", **dashboard.overview())

    @app.errorhandler(403)
    def forbidden(error):
        # NFR-02: abort(403) ở bất kỳ đâu trong app đều hiện trang này
        return render_template("errors/403.html"), 403
    
    register_error_pages(app)
    register_security_headers(app)

    return app
