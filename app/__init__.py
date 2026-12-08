from flask import Flask, render_template


def Create_app():
    app = Flask(__name__)

    @app.get("/")
    def home():
        # Trang tổng quan: chỉ render giao diện với dữ liệu mẫu (khai báo trong template).
        return render_template("index.html", active_page="dashboard", page_title="Tổng quan")
    
    @app.route("/login", methods=["GET", "POST"])
    def login():
        return render_template("login.html")
    return app
