import os
from dotenv import load_dotenv

load_dotenv()  # đọc các biến trong file .env vào môi trường


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    PASSWORD_PEPPER = os.environ.get("PASSWORD_PEPPER") 
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False  # tắt tính năng theo dõi không cần thiết, đỡ tốn bộ nhớ

    # Cookie "Ghi nhớ đăng nhập" giữ trong 14 ngày
    REMEMBER_COOKIE_DURATION = 60 * 60 * 24 * 14
    SESSION_COOKIE_HTTPONLY = True  # JavaScript không đọc được cookie phiên
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SAMESITE = "Lax"
    
class TestConfig(Config):
    """Cấu hình khi chạy pytest."""
    TESTING = True
    SECRET_KEY = "secret-for-tests"
    PASSWORD_PEPPER = "pepper-for-tests"
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL")
    WTF_CSRF_ENABLED = False  # test gửi form thẳng, không có trang để lấy mã CSRF