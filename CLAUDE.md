# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

KHO.CTRL: hệ thống quản lý kho (Flask + PostgreSQL, giao diện Jinja2 render phía server). Giao diện, comment trong code và tài liệu viết bằng **tiếng Việt**; commit message viết bằng **tiếng Anh**.

## Lệnh thường dùng

Chạy trên Windows PowerShell, trong môi trường ảo `.venv`:

```powershell
.venv\Scripts\activate
pip install -r requirements.txt

flask run --debug                      # chạy app
flask routes                           # liệt kê route

flask db migrate -m "mô tả"            # sinh migration sau khi sửa model
flask db upgrade                       # áp dụng migration vào DB
flask auth create-admin                # tạo tài khoản admin (hỏi username, email, họ tên, mật khẩu)

pytest                                 # chạy toàn bộ test (chưa có test nào)
pytest tests/test_auth.py::test_name   # chạy một test
```

Trước khi chạy: copy `.env.example` thành `.env` và tạo sẵn database PostgreSQL. User trong `DATABASE_URL` phải là owner của database, nếu không `flask db upgrade` báo `permission denied for schema public`. `PASSWORD_PEPPER` trong `.env` là bắt buộc (thiếu thì app không chạy) và không được đổi sau khi đã có user.

## Cách hướng dẫn

Người dùng đang học và tự viết code. Mặc định là **hướng dẫn để họ tự làm**, không tự sửa file trừ khi được yêu cầu.

- **Trước mỗi bước lớn**, trình bày theo thứ tự, rồi chờ người dùng đồng ý mới đi vào chi tiết:
  1. **Hướng làm việc**: sơ đồ ASCII, gồm bảng "hiện tại → sau bước này" và thứ tự làm các bước con.
  2. **Thư viện cần dùng**: bảng gồm thư viện, lấy từ đâu, dùng để làm gì; ghi rõ có phải cài thêm không.
  3. **Những thứ bị ảnh hưởng**: bảng file, thay đổi, ảnh hưởng; ghi cả những gì *không* bị ảnh hưởng.
  4. **Rủi ro cần chú ý**: các lỗi dễ gặp và nguyên nhân.
  5. **Danh sách việc** dạng checklist, có điểm kiểm tra ✅ và commit gợi ý sau mỗi nhóm việc.
- **Mỗi lần chỉ làm một bước con**, rồi chờ người dùng báo xong hoặc dán lỗi.
- Khi đưa code: giải thích từng phần (thường bằng bảng), nói rõ **vì sao** làm vậy chứ không chỉ làm gì; ghi rõ file nào tạo mới, file nào sửa và sửa ở vị trí nào.
- Cuối mỗi bước con có mục **✅ Kiểm tra** với lệnh cụ thể và kết quả mong đợi, kèm commit gợi ý (liệt kê đúng file cần `git add`).
- Khi người dùng dán lỗi: nói ngắn gọn lỗi là gì và nguyên nhân, rồi đưa cách sửa. Nếu log có lộ mật khẩu hay khóa bí mật thì nhắc họ.
- Trả lời bằng tiếng Việt. Mô tả PR viết bằng tiếng Anh theo mẫu Summary / Changes / Notes; PR có code thì thêm How to test và Screenshots.
  - **Summary**: 1–2 câu; người đọc chỉ cần đọc phần này là hiểu PR.
  - **Changes**: gạch đầu dòng, mỗi dòng mở đầu bằng động từ (Add, Update, Fix, Remove), giống cách viết commit.
  - **Notes**: những gì người review cần biết, ví dụ phần còn thiếu, link tạm thời bị hỏng, có cần chạy lại gì không.

## Tài liệu

- `docs/PROJECT_OVERVIEW.md`: mục tiêu, phạm vi, giai đoạn (GĐ1 bản lõi, GĐ2 kết nối web bán hàng, GĐ3 mở rộng), công nghệ.
- `docs/02_USE_CASE.md`: actor, use case (`UC-xx.y`), quy tắc nghiệp vụ (`BR-xx`), yêu cầu phi chức năng (`NFR-xx`), có cột GĐ cho từng mục. **Chỉ code các mục GĐ1** trừ khi người dùng yêu cầu khác.
- `docs/03_CLASS_DIAGRAM.md`: sơ đồ lớp GĐ1. `docs/04_DATABASE_ERD.md` + nguồn `docs/erd.dbml`: bảng, cột, ràng buộc PostgreSQL; **lấy làm chuẩn khi viết model và migration** (sửa `erd.dbml` trước rồi cập nhật tài liệu).
- Đối chiếu vai trò: Manager trong tài liệu = `admin` trong code; Staff = `staff`.
- Nhân viên và tài khoản là cùng một dòng trong bảng `users` (không có bảng nhân viên riêng). UC-07 lo hồ sơ (thêm nhân viên là tạo luôn tài khoản; cho nghỉ việc là ghi `resigned_at` và khóa, không mở lại được, BR-17); UC-08 lo quyền, khóa/mở, đặt lại mật khẩu. Model `User` đã có `phone`, `must_change_password`, `resigned_at` và 2 `CHECK` (`ck_users_role`, `ck_users_resigned_locked`).
- GĐ1 có 3 loại phiếu: nhập (chọn đơn mua đã duyệt nếu có), xuất (theo đơn bán), điều chỉnh (UC-01.11, chỉ Manager lập và sửa, BR-27). Phiếu đã duyệt mà sai thì lập phiếu điều chỉnh, không sửa phiếu cũ.
- GĐ1 không lưu hạn sử dụng; hạn dùng quản lý theo lô ở GĐ3. Không thêm cột hạn dùng vào `products`.

## Kiến trúc

**App factory:** hàm tạo app là `Create_app` (chữ C viết hoa) trong `app/__init__.py`, được `wsgi.py` gọi. Extension (`db`, `migrate`, `login_manager`, `csrf`) khai báo ở `app/extensions.py` để tránh import vòng; model và route luôn import `db` từ đó.

**Module nghiệp vụ:** mỗi module là một thư mục trong `app/modules/`, theo mẫu của `auth`:
- `__init__.py` tạo blueprint `<tên>_bp`, rồi import `models, routes` ở **cuối file**. Quên import thì Flask-Migrate không thấy model và route báo 404.
- Blueprint được import và đăng ký **bên trong** `Create_app`, không import ở đầu `app/__init__.py`.
- `auth_bp` cố ý không có `url_prefix`: đường dẫn là `/login`, còn endpoint là `auth.login`.

**CSRF bật toàn cục:** mọi form POST phải có `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`, nếu không sẽ bị lỗi 400.

**Đăng nhập:** ô `identity` nhận email (so khớp chữ thường) hoặc username, nên email phải lưu dạng chữ thường. Mật khẩu được trộn với `PASSWORD_PEPPER` bằng HMAC-SHA256 rồi mới băm (scrypt), nên luôn đi qua `User.set_password` / `check_password`, không gọi thẳng `generate_password_hash`. Có 2 vai trò: `admin` và `staff`. Khóa tài khoản bằng `is_active_account = False` thay vì xóa (BR-18). Khi `must_change_password` bật, hook `require_password_change` (`before_app_request` trong `auth/routes.py`) chuyển mọi trang về `/change-password` (BR-20); route mới của module khác không cần làm gì thêm, nhưng endpoint nào phải vào được trong lúc đó thì thêm vào `ALLOWED_WHILE_MUST_CHANGE`.

**Template:** trang trong app kế thừa `base.html` (sidebar, topbar, footer; phần `<head>` dùng chung ở `partials/head.html`) và truyền `active_page` để tô sáng mục trên sidebar (các `key` nằm trong `partials/sidebar.html`). Riêng `login.html` là trang độc lập, không kế thừa `base.html` nhưng dùng chung `head.html`, `brand.html`, `theme_toggle.html`. Topbar đọc `current_user`; đăng xuất là form POST kèm CSRF. Dữ liệu mẫu trong `index.html` nằm trong khối `{% if x is not defined %}`: truyền biến cùng tên từ route là tự thay thế.

**CSS/JS:** JavaScript thuần, không React, không bước build. Design token và component dùng chung ở `css/base.css`; media query nằm luôn trong CSS của từng trang. Font tự host trong `static/fonts/` (đường dẫn preload trong `head.html` phải trùng y nguyên với `@font-face` trong `base.css`). Trang login dùng Three.js (`login3d.js` import `three.module.min.js`). `base.js` phải nạp đồng bộ trong `<head>` để tránh nháy màu theme. `url_for('static', ...)` tự thêm `?v=<mtime>` (khai báo trong `Create_app`) vì file tĩnh được cache 1 năm.

## Phần chưa hoàn thiện

- Chưa có trang quản lý nhân viên và tài khoản (UC-07, UC-08): thêm nhân viên, phân quyền, khóa/mở, cho nghỉ việc, đặt lại mật khẩu (bật `must_change_password`). Hiện chỉ tạo được admin bằng `flask auth create-admin`.
- Hàm `login` luôn chuyển về `home` và bỏ qua `?next=`; khi xử lý phải chặn chuyển hướng ra ngoài site (open redirect).
- `docs/README.md` liệt kê các file `01_` đến `12_` nhưng phần lớn chưa tồn tại; hiện có `PROJECT_OVERVIEW.md`, `02_USE_CASE.md`, `03_CLASS_DIAGRAM.md`, `04_DATABASE_ERD.md`.

## Quy tắc nghiệp vụ

Danh sách đầy đủ ở `docs/02_USE_CASE.md` (mục BR và NFR). Khi code một quy tắc, ghi mã trong comment, ví dụ `# BR-02: Không xuất quá tồn kho`; test tương ứng đặt tên kèm mã `TC-xx`.

Các quy tắc bắt buộc cần nhớ khi code:
- Giá tiền dùng `Numeric(12, 2)`, không dùng `Float` (NFR-07).
- Tồn kho chỉ thay đổi khi phiếu được duyệt (BR-03). Lúc duyệt: cập nhật số lượng và ghi stock movement trong cùng một transaction (NFR-05, BR-26).
- Tồn kho không được âm (BR-02): khóa dòng tồn kho bằng `SELECT ... FOR UPDATE` khi duyệt **mọi loại phiếu** (không chỉ phiếu xuất), để `balance_after` của stock movement không sai (NFR-05).
- Duyệt phiếu theo đơn: kiểm tra lại đơn còn hiệu lực ngay trong transaction duyệt. Hủy đơn: chặn khi còn phiếu chờ duyệt và báo mã phiếu (BR-10).
- Phiếu xuất bán xuất đủ số lượng trên đơn; mỗi đơn bán chỉ có một phiếu xuất được duyệt (BR-24).
- Admin không tự khóa hoặc tự hạ quyền mình; luôn còn ít nhất một admin hoạt động (BR-19).
- Dự án chỉ làm phần kho; web bán hàng là hệ thống riêng, kết nối qua API ở giai đoạn 2.

## Quy ước Git

Chi tiết trong `CONTRIBUTING.md`. Conventional Commits với `scope` là tên module, ví dụ `feat(auth): add login routes`; dòng đầu tối đa 72 ký tự, thể mệnh lệnh, không dấu chấm cuối. Làm trên nhánh `feature/<tên>` hoặc `fix/<tên>` rồi mở PR vào `main`.