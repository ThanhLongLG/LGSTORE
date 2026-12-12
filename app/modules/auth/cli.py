import click
from sqlalchemy import or_

from app.extensions import db
from app.modules.auth import auth_bp
from app.modules.auth.models import User


@auth_bp.cli.command("create-admin")
@click.option("--username", prompt="Tên đăng nhập")
@click.option("--email", prompt="Email")
@click.option("--full-name", prompt="Họ tên")
@click.password_option(prompt="Mật khẩu", confirmation_prompt="Nhập lại mật khẩu")

def create_admin(username, email, full_name, password):
    """Tạo tài khoản admin.
    
    Lệnh sẽ hỏi username, email và mật khẩu,
    rồi tạo user với quyền admin.
    """
    # 1. Chuẩn hóa dữ liệu
    username = username.strip()
    email = email.strip().lower()
    full_name = full_name.strip()

    # 2. Kiểm tra
    if len(password) < 8:
        raise click.ClickException("Mật khẩu phải có ít nhất 8 ký tự.")

    existing = User.query.filter(
        or_(User.username == username, User.email == email)
    ).first()
    if existing:
        raise click.ClickException("Tên đăng nhập hoặc email đã tồn tại.")

    # 3. Tạo user và băm mật khẩu
    user = User(username=username, email=email, full_name=full_name, role="admin")
    user.set_password(password)

    # 4. Lưu vào DB
    db.session.add(user)
    db.session.commit()

    click.echo(f"Đã tạo admin: {username}")