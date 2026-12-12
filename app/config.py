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