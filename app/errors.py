import secrets

from flask import render_template
from flask_wtf.csrf import CSRFError
from flask import render_template, request, session

class BusinessError(Exception):
    """Thao tác trái quy tắc nghiệp vụ. Nội dung lỗi hiện thẳng cho người dùng."""


def register_error_pages(app):
    """Trang lỗi tiếng Việt, thay cho trang tiếng Anh mặc định."""

    @app.errorhandler(404)
    @app.errorhandler(405)
    def not_found(error):
        return render_template(
            "errors/error.html",
            code=error.code,        
            title="Not Found",       
            message="yêu cầu hiện tại không thể thực hiện",     
        ), error.code
        
    @app.errorhandler(CSRFError)
    def form_expired(error):
        return render_template(
            "errors/error.html",
            code = error.code,
            title = "Bad Request",
            message = "Đừng làm như vậy"
        ), error.code
    
    @app.errorhandler(500)
    def server_error(error):
        ref = secrets.token_hex(3).upper()
        app.logger.error("Mã lỗi %s: %s %s, user %s", ref, request.method, request.path, session.get("_user_id"))
        template = app.jinja_env.get_template("errors/error.html")
        return template.render(
            code=500,
            title= "Hỏng mất rồi",
            message = "Xin lỗi vì sự bất tiện. Hãy báo mã lỗi dưới đây cho quản trị viên.",
            ref = ref,
        ),500