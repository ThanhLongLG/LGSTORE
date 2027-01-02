# CLAUDE.md (bản tiếng Việt)

Bản dịch của [CLAUDE.md](CLAUDE.md) để người đọc tham khảo. Claude Code chỉ tự đọc bản tiếng Anh; nếu hai bản khác nhau thì lấy bản tiếng Anh làm chuẩn. Sửa một bản thì sửa luôn bản kia.

KHO.CTRL: hệ thống quản lý kho (Flask + PostgreSQL, giao diện Jinja2 render phía server). Giao diện, comment trong code và mọi tài liệu trong `docs/` viết bằng **tiếng Việt**; commit message và mô tả PR viết bằng **tiếng Anh**.

Quy tắc riêng của từng người để ở `CLAUDE.local.md` (không đưa lên git), không ghi vào file này.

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
flask api create-key                   # tạo API key cho web bán hàng (chỉ in ra một lần)
flask seed-demo                        # thêm dữ liệu mẫu 45 ngày (chỉ dùng khi phát triển; xem app/seed.py)

pytest                                 # chạy toàn bộ test (cần TEST_DATABASE_URL)
pytest tests/test_auth.py              # chạy một file
pytest -k tc13                         # chạy một test theo mã TC
```

Trước khi chạy: copy `.env.example` thành `.env` và tạo sẵn database PostgreSQL. User trong `DATABASE_URL` phải là owner của database, nếu không `flask db upgrade` báo `permission denied for schema public`. `PASSWORD_PEPPER` trong `.env` là bắt buộc (thiếu thì app không chạy) và không được đổi sau khi đã có user. Muốn chạy `pytest` thì tạo thêm một database riêng, khai báo ở `TEST_DATABASE_URL`; tên phải kết thúc bằng `_test` vì test xóa sạch database này.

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
- Module có nhiều quy tắc thì tách như `users`: `routes.py` nhận request và `commit`; `services.py` kiểm tra quy tắc, sửa dữ liệu, không commit, sai quy tắc thì báo `BusinessError` (`app/errors.py`); `forms.py` đọc và kiểm tra form.

**Các module hiện có:** `auth` (đăng nhập, model `User`), `users` (`/users`: UC-07 và UC-08, dùng lại model `User` nên không có `models.py`), `activity` (`/activity-logs`: nhật ký, chỉ xem, BR-21), `categories` (`/categories`: UC-02.7, chỉ admin), `products` (`/products`: UC-02; mọi người xem, admin thêm, sửa, ngừng kinh doanh, bán lại, xóa), `suppliers` (`/suppliers`: UC-06, chỉ admin; mã số thuế được chuẩn hóa và không được trùng, BR-15; còn đơn chưa hoàn thành thì không dừng được, BR-16; đã dừng thì mở hợp tác lại được, BR-29), `warehouses` (`/warehouses`: UC-09.1 và UC-09.3, chỉ admin; chứa cả model `Stock`, và hàm `total_stock`, `lock_stocks` trong `services.py`), `orders` (`/orders`: UC-03; đơn mua và đơn bán chung một bảng, phân biệt bằng `type`; mọi người xem, tạo, sửa, in, admin duyệt và hủy; chỉ sửa được đơn đang chờ duyệt, BR-09; còn phiếu chờ duyệt thì không hủy được đơn, BR-10), `documents` (`/documents`: UC-01; ba loại phiếu chung một bảng, phân biệt bằng `type`; mọi người xem, lập, sửa phiếu nhập và phiếu xuất, admin duyệt và hủy; phiếu xuất lập từ đơn bán và chép các dòng của đơn, nên chỉ sửa được ghi chú, BR-24; phiếu điều chỉnh chỉ admin được lập và sửa, mỗi dòng có số lượng mang dấu và lý do, không có đơn giá, BR-27: kiểm tra `StockDocument.editable_by(user)` trước khi hiện nút sửa hoặc lưu), `stock_movements` (`/stock-movements`: UC-01.10, chỉ xem, BR-26; model `StockMovement` nằm trong `documents/models.py`; `?product=<id>` là thẻ kho của một sản phẩm), `reports` (`/reports`: UC-05, chỉ admin, chỉ xem; các tab tồn kho, sắp hết, nhập xuất, đơn hàng; không có `models.py`, câu truy vấn nằm trong `services.py`), `dashboard` (trang `/`; chỉ có `services.py`, vì route `home` nằm trong `Create_app`; ai cũng xem được), `api` (`/api/v1`: GĐ2, trả JSON cho web bán hàng; không đăng nhập, request nào cũng phải có API key).

**Phân quyền:** route chỉ dành cho admin phải có `@admin_required` (`auth/decorators.py`), đặt **ngay dưới** dòng `@..._bp.route`; đặt phía trên thì không có tác dụng. Ẩn link trên sidebar không thay được việc chặn ở server (NFR-02).

**Nhật ký:** thao tác quan trọng gọi `log_action(...)` (`activity/services.py`) trước khi route `commit`. Hàm này không tự commit, để thao tác và nhật ký cùng lưu hoặc cùng hủy (NFR-03). Thêm mã thao tác mới thì thêm nhãn tiếng Việt vào `ACTIONS`. Không ghi mật khẩu vào nhật ký.

**Thao tác đổi trạng thái:** theo mẫu `run_action` trong `products/routes.py`: khóa dòng bằng `get_for_update`, gọi hàm trong `services.py`, `commit` rồi mới `flash` thành công; gặp `BusinessError` thì `rollback` và `flash` lỗi.

**Trang lỗi:** `register_error_pages` (`app/errors.py`) xử lý lỗi 404, 405, form hết hạn (`CSRFError`, 400) và 500 bằng trang độc lập `errors/error.html`; lỗi 403 có trang riêng. Tiêu đề các trang này cố ý để tiếng Anh. Handler 500 hiện một mã 6 ký tự và ghi đúng mã đó vào log kèm method, đường dẫn và id người dùng, nên người dùng báo mã nào thì tìm mã đó trong terminal. Handler này không được đụng tới database, vì có thể chính database đang hỏng: nó render bằng `app.jinja_env.get_template(...)`, vì `render_template` sẽ chạy context processor `stock_alerts`, và lấy id người dùng từ `session` thay vì `current_user`. `flask run --debug` hiện trang gỡ lỗi thay cho trang 500.

**API (GĐ2):** `require_key` trong `api/routes.py` chạy trước mọi route của `api_bp` và trả 401 nếu header `X-API-Key` không chứa key còn hiệu lực. Giữ nó ở `before_request`, không đổi thành `before_app_request` vì sẽ khóa cả trang web. Tạo key bằng `flask api create-key`: key chỉ in ra một lần và database chỉ lưu bản băm SHA-256, nên luôn đi qua `hash_key` (`api/services.py`). Thu hồi key bằng `is_active = False`. Lỗi phải là JSON (`jsonify(error=...), <mã>`), không dùng `abort()` vì nó trả về trang HTML.

**Header bảo mật (NFR-08):** `register_security_headers` (`app/security.py`) gắn header vào mọi response qua `after_request`; hàm này chạy cả với trang 500 nên không được đụng tới database. CSP chặn script viết thẳng trong HTML: JavaScript phải để trong `static/js/`, không dùng `<script>` có code bên trong hay thuộc tính như `onclick` (TC-198 kiểm tra các template). `style="..."` viết trong HTML thì được phép. Muốn tải thứ gì từ tên miền khác thì phải thêm vào `CSP`. Giữ `Referrer-Policy` là `same-origin`: nếu đổi thành `no-referrer`, Flask-WTF từ chối mọi form POST khi chạy HTTPS. Cookie `session` và `remember_token` đều đặt `SameSite=Lax`. Chưa đặt HSTS và cookie `Secure` vì cần HTTPS.

**Tiền và mã sản phẩm:** hiện giá bằng bộ lọc `|money`, đọc giá từ form bằng `parse_money` (`app/formatting.py`; nhận `25000` hoặc `25.000`, từ chối `25.50`). Mã sản phẩm luôn đổi thành chữ hoa trước khi so trùng và lưu (BR-05).

**Trang danh sách:** lọc và phân trang bằng tham số trên URL (`db.paginate`), theo mẫu `users/index.html`; dùng lại `partials/pagination.html` và `css/list.css`. Tìm kiếm không phân biệt dấu dùng `matches()` trong `app/search.py` (dựa vào `translate()` của PostgreSQL). Trang có hiện dữ liệu từ bảng liên quan thì dùng `joinedload` để tránh N+1.

**Báo cáo:** hàm trong `reports/services.py` trả về câu `select` chưa chạy, để route gắn thêm bộ lọc và phân trang. Mỗi dòng có nhiều cột nên phân trang bằng `RowPagination` (`app/pagination.py`), vì `db.paginate` chỉ giữ cột đầu tiên; lấy bảng liên quan bằng `selectinload`, vì `joinedload` làm hỏng câu có `GROUP BY`. Số liệu tồn kho chỉ lấy từ `stocks` và `stock_movements`, hai bảng này chỉ đổi khi duyệt phiếu (BR-13). Khoảng ngày lấy từ `read_period`, tính cả hai ngày, nên so sánh bằng `< end + timedelta(days=1)`. Mốc 0h của mỗi ngày theo múi giờ của phiên PostgreSQL, phải là UTC+7. Báo cáo đơn hàng tính theo ngày tạo đơn và không cộng đơn đã hủy vào tổng tiền.

**In trang:** trang in được thì nạp `css/print.css` với `media="print"` và có nút mang thuộc tính `data-print` (xử lý trong `base.js`). Phần nào trong nội dung trang không được in thì thêm class `no-print`. Chỗ ký tên trên phiếu kho (`.signatures`) thì ngược lại: `order.css` ẩn trên màn hình, `print.css` hiện khi in.

**Kho và tồn kho:** GĐ1 chỉ có một kho `WH-01`, do migration tạo sẵn; không sửa được mã kho, không có trang thêm hoặc xóa kho. Sản phẩm chưa từng nhập thì không có dòng nào trong `stocks`, nên luôn lấy tổng tồn qua `total_stock` (trường hợp này trả về 0).

**Duyệt phiếu:** `approve` trong `documents/services.py` là chỗ duy nhất làm đổi tồn kho, thông qua `apply_to_stock` (cập nhật `stocks` và ghi `stock_movements`). Luôn khóa dòng theo cùng thứ tự để tránh deadlock: phiếu, đơn, rồi các dòng tồn theo `product_id` (`lock_stocks` tạo luôn dòng còn thiếu). Lúc duyệt thì khóa đơn bằng `FOR UPDATE`; lập hoặc sửa phiếu nhập chỉ cần `FOR SHARE` (`lock_order_to_receive`), còn lập phiếu xuất phải dùng `FOR UPDATE`, vì mỗi đơn bán chỉ được có một phiếu xuất chờ duyệt. Duyệt phiếu xuất thì kiểm tra lại đơn bằng `require_can_ship` rồi chuyển đơn sang `shipped`. `remaining_quantities` chỉ tính phiếu đã duyệt, nên gọi `check_remaining` trước khi đổi trạng thái phiếu và gọi `update_received_status` sau khi đổi.

**Import vòng:** `orders`, `products` và `documents` import lẫn nhau. Trong `documents/services.py`, giữ `from app.modules.orders import services as order_services` và gọi hàm qua tên đó lúc chạy, không import thẳng từng hàm.

**CSRF bật toàn cục:** mọi form POST phải có `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`, nếu không sẽ bị lỗi 400.

**Đăng nhập:** ô `identity` nhận email (so khớp chữ thường) hoặc username, nên email phải lưu dạng chữ thường. Mật khẩu được trộn với `PASSWORD_PEPPER` bằng HMAC-SHA256 rồi mới băm (scrypt), nên luôn đi qua `User.set_password` / `check_password`, không gọi thẳng `generate_password_hash`. Đăng nhập xong thì quay lại `?next=`, nhưng chỉ khi `is_safe_next` cho phép (chặn open redirect); địa chỉ chuyển hướng nào lấy từ request cũng phải qua hàm này. `go_to_login` (`unauthorized_handler`) chỉ đặt `next` cho request GET, vì quay lại địa chỉ chỉ nhận POST sẽ gặp lỗi 405. Có 2 vai trò: `admin` và `staff`. Khóa tài khoản bằng `is_active_account = False` thay vì xóa (BR-18). Khi `must_change_password` bật, hook `require_password_change` (`before_app_request` trong `auth/routes.py`) chuyển mọi trang về `/change-password` (BR-20); route mới của module khác không cần làm gì thêm, nhưng endpoint nào phải vào được trong lúc đó thì thêm vào `ALLOWED_WHILE_MUST_CHANGE`.

**Sidebar:** link chỉ admin được vào thì thêm `'admin': true` trong `partials/sidebar.html` (ô tắt ở `index.html` cũng vậy); trang có ô tìm `?q=` thì thêm `'search': true`.

**Template:** trang trong app kế thừa `base.html` (sidebar, topbar, footer; phần `<head>` dùng chung ở `partials/head.html`) và truyền `active_page` để tô sáng mục trên sidebar (các `key` nằm trong `partials/sidebar.html`). Riêng `login.html` là trang độc lập, không kế thừa `base.html` nhưng dùng chung `head.html`, `brand.html`, `theme_toggle.html`. Topbar đọc `current_user`; đăng xuất là form POST kèm CSRF. Mọi template đều có biến `stock_alerts` (hàng sắp hết, cho chuông trên topbar) từ context processor trong `Create_app`; mỗi trang của người đã đăng nhập tốn thêm một câu truy vấn.

**CSS/JS:** JavaScript thuần, không React, không bước build. Design token và component dùng chung ở `css/base.css`; media query nằm luôn trong CSS của từng trang. Font tự host trong `static/fonts/` (đường dẫn preload trong `head.html` phải trùng y nguyên với `@font-face` trong `base.css`). Trang login dùng Three.js (`login3d.js` import `three.module.min.js`). `base.js` phải nạp đồng bộ trong `<head>` để tránh nháy màu theme. `url_for('static', ...)` tự thêm `?v=<mtime>` (khai báo trong `Create_app`) vì file tĩnh được cache 1 năm.

## Test

- Test chạy trên PostgreSQL, không dùng SQLite, vì code cần `translate()` và `SELECT ... FOR UPDATE`. `conftest.py` dừng ngay nếu tên database không kết thúc bằng `_test`. Bảng được tạo bằng `db.create_all()` nên test **không** kiểm tra file migration; việc đó do CI làm.
- CI (`.github/workflows/tests.yml`) chạy ở mọi PR và mỗi lần push vào `main`: `flask db upgrade` trên database trống, `flask db check` (báo lỗi khi sửa model mà chưa có migration), rồi `pytest`. `main` chỉ nhận PR có check `test` xanh; đó là tên job, nên đổi tên job thì phải sửa cả ruleset `main` trên GitHub. Repo công khai: trong workflow chỉ dùng giá trị tạm, không đưa gì từ `.env` vào. `TZ` và `PGTZ` phải giống nhau (UTC+7), nếu không các test tính theo ngày có thể lỗi.
- `TestConfig` (`app/config.py`) tắt CSRF, vì vậy test không phát hiện được form thiếu `csrf_token`; phải thử trên trình duyệt.
- Fixture dùng chung trong `tests/conftest.py`: `client`, `make_user`, `login`, `admin_client`, `staff_client`, `get_user`, `make_category`, `make_product`, `make_supplier`, `make_warehouse` (test không chạy migration nên phải tự tạo `WH-01`), `make_stock`, `make_order`, `make_document` (ghi thẳng phiếu vào database, nên phiếu `approved` tạo ở đây **không** làm đổi tồn kho), `make_movement` (ghi một dòng thẻ kho kèm phiếu đã duyệt, cũng không làm đổi tồn kho), `count_queries` (đếm câu SQL, chống N+1). Dữ liệu bị xóa sau mỗi test.
- Tên hàm: `test_tcXX_<mô tả tiếng Anh>`. Đã dùng TC-01 đến TC-206; test mới đánh số tiếp từ TC-207. Trang GET chỉ dành cho admin thì thêm đường dẫn vào `ADMIN_PAGES` (`tests/test_auth.py`).
- Viết xong nên thử làm hỏng code để chắc chắn test báo đỏ, rồi trả code lại như cũ.

## Phần chưa hoàn thiện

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

Mô tả PR theo mẫu Summary / Changes / Notes; PR có code thì thêm How to test và Screenshots.
- **Summary**: 1–2 câu; người đọc chỉ cần đọc phần này là hiểu PR.
- **Changes**: gạch đầu dòng, mỗi dòng mở đầu bằng động từ (Add, Update, Fix, Remove), giống cách viết commit.
- **Notes**: những gì người review cần biết, ví dụ phần còn thiếu, link tạm thời bị hỏng, có cần chạy lại gì không.
