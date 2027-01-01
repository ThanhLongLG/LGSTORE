# Danh sách nơi trang được phép tải script, ảnh, style...; ngoài danh sách thì trình duyệt chặn
CSP = "; ".join([
    "default-src 'self'",
    "img-src 'self' data:",  # icon viết dạng data: trong head.html
    "style-src 'self' 'unsafe-inline'",  # style="..." trong index.html và icons.html
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])


def register_security_headers(app):
    """Gắn header bảo mật vào mọi trang trước khi gửi cho trình duyệt."""

    @app.after_request
    def add_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy-Report-Only'] = CSP
        return response
