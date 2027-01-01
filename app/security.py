
def register_security_headers(app):
    """Gắn header bảo mật vào mọi trang trước khi gửi cho trình duyệt."""
    
    @app.after_request
    def add_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        return response