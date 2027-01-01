<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
    <img alt="KHO.CTRL" src="docs/assets/logo-light.svg" width="320">
  </picture>
</p>

# KHO.CTRL: Hệ thống quản lý kho

[English](README.md) | Tiếng Việt

Ứng dụng web quản lý kho hàng: theo dõi sản phẩm, tồn kho, nhà cung cấp, đơn nhập, đơn xuất và mọi biến động kho. Viết bằng Flask + PostgreSQL, giao diện render phía server bằng Jinja2.

Dự án chỉ làm phần **kho**. Web bán hàng là hệ thống riêng, sẽ kết nối qua API ở giai đoạn 2.

## Trạng thái

Đang ở **giai đoạn 1 (bản lõi)**.

| Hạng mục | Trạng thái |
|---|---|
| Đăng nhập nhân viên (email hoặc username), 2 vai trò `admin` / `staff` | ✅ Xong |
| Tạo tài khoản admin bằng lệnh `flask auth create-admin` | ✅ Xong |
| Giao diện: trang tổng quan, trang đăng nhập, sáng/tối | ✅ Xong |
| Gỡ form đăng ký, quên mật khẩu ở trang đăng nhập (tài khoản do admin tạo) | ✅ Xong |
| Nhân viên và tài khoản: thêm nhân viên (tạo luôn tài khoản), phân quyền, khóa, cho nghỉ việc, đặt lại mật khẩu | ✅ Xong |
| Nhật ký hoạt động (chỉ admin xem) | ✅ Xong |
| Danh mục và sản phẩm: tìm, lọc, thêm, sửa, ngừng kinh doanh, bán lại | ✅ Xong |
| Kho, nhà cung cấp | ✅ Xong |
| Đơn mua và đơn bán: tạo, sửa, duyệt, hủy, in | ✅ Xong |
| Phiếu nhập, phiếu xuất, phiếu điều chỉnh: duyệt, hủy, in; biến động kho | ✅ Xong |
| Báo cáo (chỉ admin): tồn kho, sắp hết, nhập xuất, đơn hàng; lọc theo sản phẩm, danh mục, khoảng ngày | ✅ Xong |
| API cho web bán hàng (giai đoạn 2) | ⏳ Chưa làm |

Phạm vi và lộ trình chi tiết: [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md).

## Công nghệ

- **Backend:** Python, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF (CSRF)
- **Cơ sở dữ liệu:** PostgreSQL
- **Giao diện:** Jinja2, HTML, CSS, JavaScript thuần (không React, không bước build), Three.js cho cảnh 3D ở trang đăng nhập
- **Kiểm thử:** pytest, GitHub Actions tự chạy ở mỗi pull request

## Cài đặt

Yêu cầu: Python 3.10 trở lên, PostgreSQL, Git. Các lệnh dưới đây chạy trên Windows PowerShell.

### 1. Lấy mã nguồn và cài thư viện

```powershell
git clone https://github.com/ThanhLongLG/LGSTORE.git
cd LGSTORE
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Tạo database

Trong `psql` (hoặc pgAdmin):

```sql
CREATE USER kho_user WITH PASSWORD 'mat_khau_cua_ban';
CREATE DATABASE inventory OWNER kho_user;
```

User trong `DATABASE_URL` **phải là owner** của database. Nếu không, bước migrate sẽ báo `permission denied for schema public`.

### 3. Tạo file `.env`

```powershell
copy .env.example .env
```

Sửa các giá trị trong `.env`:

| Biến | Ý nghĩa |
|---|---|
| `FLASK_APP` | Giữ nguyên `wsgi.py` |
| `SECRET_KEY` | Chuỗi bí mật ký cookie phiên |
| `PASSWORD_PEPPER` | Chuỗi bí mật trộn vào mật khẩu trước khi băm. **Bắt buộc**, thiếu thì app không chạy |
| `DATABASE_URL` | Ví dụ: `postgresql://kho_user:mat_khau_cua_ban@localhost:5432/inventory` |
| `TEST_DATABASE_URL` | Chỉ cần khi chạy `pytest`. Database riêng, tên phải kết thúc bằng `_test` vì test xóa sạch dữ liệu trong đó |

Tạo chuỗi ngẫu nhiên cho `SECRET_KEY` và `PASSWORD_PEPPER`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

> ⚠️ Đặt `PASSWORD_PEPPER` một lần rồi **không đổi**. Đổi pepper thì mọi mật khẩu đã lưu đều không đăng nhập được nữa.

### 4. Tạo bảng và tài khoản admin

```powershell
flask db upgrade
flask auth create-admin
```

Lệnh `create-admin` sẽ hỏi tên đăng nhập, email, họ tên và mật khẩu (tối thiểu 8 ký tự).

Tùy chọn, chỉ dùng khi phát triển: `flask seed-demo` thêm sản phẩm, đơn và phiếu mẫu trong 45 ngày. Dữ liệu đang có được giữ nguyên, nhưng không có lệnh xóa riêng dữ liệu mẫu.

### 5. Chạy ứng dụng

```powershell
flask run --debug
```

Mở http://127.0.0.1:5000/login và đăng nhập bằng email hoặc tên đăng nhập vừa tạo.

## Lệnh thường dùng

```powershell
flask run --debug                    # chạy app ở chế độ phát triển
flask routes                         # liệt kê các route
flask db migrate -m "mô tả"          # sinh migration sau khi sửa model
flask db upgrade                     # áp dụng migration vào DB
flask auth create-admin              # tạo tài khoản admin
pytest                               # chạy test
```

Trước khi chạy `pytest` lần đầu, tạo database test:

```sql
CREATE DATABASE inventory_test OWNER kho_user;
```

## Cấu trúc thư mục

```
app/
├── __init__.py          # Create_app: tạo app, đăng ký extension và blueprint
├── config.py            # đọc cấu hình từ .env
├── extensions.py        # db, migrate, login_manager, csrf
├── modules/             # mỗi nghiệp vụ là một module (blueprint)
│   ├── auth/            # đăng nhập: models, routes, lệnh CLI
│   ├── users/           # nhân viên và tài khoản
│   ├── activity/        # nhật ký hoạt động
│   ├── categories/      # danh mục sản phẩm
│   └── products/        # sản phẩm
├── templates/           # Jinja2: base.html, index.html, login.html, partials/
└── static/              # css/, js/, fonts/
migrations/              # migration của Alembic (Flask-Migrate)
tests/                   # test bằng pytest
docs/                    # tài liệu phân tích, thiết kế
wsgi.py                  # điểm khởi chạy
```

Thêm module mới: tạo thư mục trong `app/modules/` theo mẫu của `auth`, rồi đăng ký blueprint bên trong `Create_app`. Chi tiết kiến trúc xem [CLAUDE.vi.md](CLAUDE.vi.md).

## Quy tắc nghiệp vụ chính

Danh sách đầy đủ (mã `BR-xx`, `NFR-xx`): [docs/02_USE_CASE.md](docs/02_USE_CASE.md).

- Giá tiền dùng `Numeric(12, 2)`, không dùng `Float`.
- Tồn kho chỉ thay đổi khi phiếu nhập, xuất hoặc điều chỉnh được duyệt. Lúc duyệt, cập nhật số lượng và ghi biến động kho trong **cùng một transaction**.
- Tồn kho không được âm. Phiếu đã duyệt không sửa được; sai thì lập phiếu điều chỉnh.
- Không xóa tài khoản; khóa bằng `is_active_account = False`. Nhân viên đã nghỉ việc thì tài khoản không mở lại được.
- Email lưu dạng chữ thường.
- Mọi form POST phải có CSRF token.

## Tài liệu

- [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md): mục tiêu, phạm vi, giai đoạn, công nghệ, chi phí
- [docs/02_USE_CASE.md](docs/02_USE_CASE.md): tác nhân, use case, quy tắc nghiệp vụ, yêu cầu phi chức năng
- [docs/README.md](docs/README.md): danh mục tài liệu thiết kế
- [CONTRIBUTING.md](CONTRIBUTING.md): quy ước commit và nhánh

## Đóng góp

Làm trên nhánh `feature/<tên>` hoặc `fix/<tên>`, commit theo [Conventional Commits](https://www.conventionalcommits.org/) (ví dụ `feat(auth): add login routes`), rồi mở Pull Request vào `main`. Xem [CONTRIBUTING.md](CONTRIBUTING.md).
