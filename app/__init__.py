from flask import Flask

def Create_app():
    app = Flask(__name__)
    @app.get("/")
    def home():
        return {"message":"Flask is running!"}
    return app
