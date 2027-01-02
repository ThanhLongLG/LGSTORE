# Thiết kế database (ERD) – Hệ thống quản lý kho

Phạm vi: **GĐ1** (xem `02_USE_CASE.md`), cộng bảng `api_keys` của GĐ2. Bảng của GĐ3 chỉ liệt kê ở mục 9.

Tài liệu này chuyển sơ đồ lớp (`03_CLASS_DIAGRAM.md`) thành **bảng PostgreSQL**: cột, kiểu, khóa, ràng buộc. Khi viết model SQLAlchemy và migration, lấy tài liệu này làm chuẩn.

- **File nguồn:** [`erd.dbml`](erd.dbml), viết bằng [DBML](https://dbml.dbdiagram.io/docs/). Dán toàn bộ file vào https://dbdiagram.io để xem sơ đồ có màu theo nhóm.
- Sửa thiết kế thì **sửa `erd.dbml` trước**, rồi cập nhật tài liệu này cho khớp.
- Kiểm tra cú pháp và xem SQL sinh ra (cần Node.js):

  ```powershell
  npx -p @dbml/cli dbml2sql docs/erd.dbml --postgres
  ```

Quy ước:

| Mục | Quy ước | Lý do |
|---|---|---|
| Tên bảng | Tiếng Anh, số nhiều, `snake_case` | Trùng `__tablename__` trong model |
| Khóa chính | `id serial` (riêng `stock_movements`, `activity_logs` dùng `bigserial`) | Hai bảng này chỉ thêm mới và tăng nhanh nhất |
| Khóa ngoại | `<tên bảng số ít>_id`; riêng `created_by`, `approved_by` trỏ tới `users` | Đọc tên cột là biết trỏ đi đâu |
| Enum | `varchar` + `CHECK (... IN (...))`, giá trị chữ thường | Thêm giá trị mới chỉ cần sửa `CHECK`, không phải `ALTER TYPE` như enum của PostgreSQL |
| Tiền | `numeric(12,2)` | NFR-07 |
| Thời gian | `timestamptz`, mặc định `now()` | Khớp `db.DateTime(timezone=True)` trong model hiện có |
| Xóa dữ liệu | Khóa ngoại `ON DELETE RESTRICT`, trừ 2 quan hệ hợp thành dùng `CASCADE` | Hệ thống khóa / ngừng chứ không xóa (BR-06, BR-18, BR-26) |
| Tên ràng buộc | `ck_<bảng>_<ý nghĩa>`, `uq_...`, `ix_...` | Lỗi vi phạm ràng buộc báo tên, đọc là biết lỗi gì |

---

## 1. Sơ đồ tổng quan

Chỉ thể hiện khóa và quan hệ. Danh sách cột đầy đủ ở mục 2 đến 5.

```mermaid
erDiagram
    users ||--o{ activity_logs : "ghi"
    categories ||--o{ products : "chứa"
    products ||--o{ stocks : "có tồn"
    warehouses ||--o{ stocks : "chứa"

    suppliers |o--o{ orders : "đơn mua"
    orders ||--|{ order_lines : "gồm"
    products ||--o{ order_lines : ""

    warehouses ||--o{ stock_documents : "thuộc kho"
    suppliers |o--o{ stock_documents : "phiếu nhập"
    orders |o--o{ stock_documents : "purchase_order_id / sales_order_id"
    stock_documents ||--|{ stock_document_lines : "gồm"
    products ||--o{ stock_document_lines : ""

    stock_documents ||--o{ stock_movements : "sinh ra khi duyệt"
    products ||--o{ stock_movements : ""
    warehouses ||--o{ stock_movements : ""

    users {
        int id PK
    }
    api_keys {
        int id PK
    }
    activity_logs {
        bigint id PK
        int user_id FK
    }
    categories {
        int id PK
    }
    products {
        int id PK
        int category_id FK
    }
    warehouses {
        int id PK
    }
    stocks {
        int product_id PK, FK
        int warehouse_id PK, FK
    }
    suppliers {
        int id PK
    }
    orders {
        int id PK
        int supplier_id FK
    }
    order_lines {
        int id PK
        int order_id FK
        int product_id FK
    }
    stock_documents {
        int id PK
        int warehouse_id FK
        int supplier_id FK
        int purchase_order_id FK
        int sales_order_id FK
    }
    stock_document_lines {
        int id PK
        int document_id FK
        int product_id FK
    }
    stock_movements {
        bigint id PK
        int document_id FK
        int product_id FK
        int warehouse_id FK
    }
```

Các khóa ngoại `created_by`, `approved_by` (của `orders`, `stock_documents`, `stock_movements`) trỏ tới `users` nhưng không vẽ để sơ đồ gọn.

| Ký hiệu Mermaid | Ý nghĩa |
|---|---|
| `\|\|--o{` | Một – không hoặc nhiều |
| `\|\|--\|{` | Một – một hoặc nhiều (hợp thành: đơn phải có ít nhất một dòng) |
| `\|o--o{` | Không hoặc một – không hoặc nhiều (khóa ngoại cho phép `NULL`) |

---

## 2. Người dùng và nhật ký

### `users`

Vừa là hồ sơ nhân viên (UC-07) vừa là tài khoản đăng nhập (UC-08). Không có bảng nhân viên riêng.

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `id` | `serial` | | | PK |
| `username` | `varchar(50)` | không | | `UNIQUE` |
| `email` | `varchar(120)` | không | | `UNIQUE`; lưu chữ thường (đăng nhập so khớp chữ thường) |
| `full_name` | `varchar(120)` | không | | |
| `phone` | `varchar(20)` | có | | |
| `role` | `varchar(20)` | không | `'staff'` | `CHECK IN ('admin', 'staff')`; admin = Manager |
| `password_hash` | `varchar(255)` | không | | Pepper + scrypt, chỉ ghi qua `User.set_password` (NFR-01) |
| `is_active_account` | `boolean` | không | `true` | `false` = bị khóa (BR-18) |
| `must_change_password` | `boolean` | không | `false` | Bật khi admin tạo tài khoản hoặc đặt lại mật khẩu (BR-20) |
| `resigned_at` | `timestamptz` | có | | Có giá trị = đã nghỉ việc (BR-17) |
| `created_at` | `timestamptz` | không | `now()` | |

| Ràng buộc bảng | Biểu thức | Quy tắc |
|---|---|---|
| `ck_users_resigned_locked` | `resigned_at IS NULL OR is_active_account = false` | BR-17: đã nghỉ việc thì không thể đang hoạt động |

### `activity_logs`

Nhật ký thao tác. Chỉ thêm mới, không sửa, không xóa (BR-21, NFR-03).

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `id` | `bigserial` | | | PK |
| `user_id` | `int` | không | | FK → `users` |
| `action` | `varchar(50)` | không | | Ví dụ: `approve_document`, `cancel_order`, `change_role` |
| `target_type` | `varchar(50)` | có | | Tên đối tượng bị tác động, ví dụ `stock_document` |
| `target_id` | `int` | có | | `id` của đối tượng đó |
| `detail` | `text` | có | | Mô tả thêm, ví dụ "đổi quyền staff → admin" |
| `created_at` | `timestamptz` | không | `now()` | |

Index: `ix_logs_user_time (user_id, created_at)` để xem nhật ký theo người; `ix_logs_target (target_type, target_id)` để xem lịch sử của một phiếu hay đơn.

`target_type` + `target_id` không phải khóa ngoại thật (một cột không thể trỏ tới nhiều bảng). Đổi lại, nhật ký ghi được cho mọi loại đối tượng mà không phải thêm cột.

### `api_keys` (GĐ2)

Key cấp cho hệ thống ngoài (web bán hàng) để gọi API. Bảng đứng riêng, không có khóa ngoại.

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `id` | `serial` | | | PK |
| `name` | `varchar(100)` | không | | `UNIQUE`; key cấp cho ai, ví dụ "Web bán hàng" |
| `key_hash` | `varchar(64)` | không | | `UNIQUE`; SHA-256 của key, dạng hex (luôn 64 ký tự) |
| `is_active` | `boolean` | không | `true` | `false` = đã thu hồi; không xóa dòng |
| `created_at` | `timestamptz` | không | `now()` | |

Không lưu key gốc: lộ database cũng không lấy được key, và làm mất key thì phải tạo key mới. Dùng SHA-256 chứ không dùng scrypt như mật khẩu, vì key là chuỗi ngẫu nhiên dài nên không đoán dò được, và mỗi lần gọi API đều phải băm nên cần nhanh. `UNIQUE` trên `key_hash` tạo sẵn index để tìm key.

---

## 3. Danh mục, sản phẩm, kho, tồn kho, nhà cung cấp

### `categories`

| Cột | Kiểu | Null | Ràng buộc / ghi chú |
|---|---|---|---|
| `id` | `serial` | | PK |
| `name` | `varchar(100)` | không | `UNIQUE` |
| `description` | `text` | có | |

Còn sản phẩm thì không xóa được (BR-08): khóa ngoại `products.category_id` dùng `RESTRICT`, nên database tự chặn. Code vẫn kiểm tra trước để báo lỗi dễ hiểu.

### `products`

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `id` | `serial` | | | PK |
| `category_id` | `int` | không | | FK → `categories` |
| `code` | `varchar(30)` | không | | `UNIQUE` (BR-05) |
| `name` | `varchar(150)` | không | | |
| `unit` | `varchar(20)` | không | | Đơn vị tính: thùng, chai, hộp... |
| `price` | `numeric(12,2)` | không | `0` | `CHECK >= 0` (NFR-07) |
| `min_stock` | `int` | không | `0` | `CHECK >= 0`; báo cáo hàng sắp hết (UC-05.5) |
| `status` | `varchar(20)` | không | `'active'` | `CHECK IN ('active', 'discontinued')` (BR-06, BR-07); đổi được cả hai chiều (BR-28) |
| `created_at` | `timestamptz` | không | `now()` | |

GĐ1 **không** có cột hạn sử dụng; hạn dùng quản lý theo lô ở GĐ3 (mục 9).

### `warehouses`

| Cột | Kiểu | Null | Ràng buộc / ghi chú |
|---|---|---|---|
| `id` | `serial` | | PK |
| `code` | `varchar(20)` | không | `UNIQUE` |
| `name` | `varchar(100)` | không | |
| `address` | `varchar(255)` | có | |

GĐ1 chỉ có một kho, tạo sẵn trong migration hoặc lệnh khởi tạo. Vẫn tách bảng để GĐ3 mở rộng nhiều kho mà không đổi cấu trúc `stocks`, `stock_documents`, `stock_movements`.

### `stocks`

Tồn kho của một sản phẩm trong một kho.

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `product_id` | `int` | không | | PK, FK → `products` |
| `warehouse_id` | `int` | không | | PK, FK → `warehouses` |
| `quantity` | `int` | không | `0` | `CHECK >= 0` (BR-02) |

- Khóa chính kép `(product_id, warehouse_id)`: mỗi cặp sản phẩm – kho chỉ có một dòng tồn.
- Chỉ thay đổi khi duyệt phiếu (BR-03). Khi duyệt, khóa dòng bằng `SELECT ... FOR UPDATE` (mục 7).
- `CHECK (quantity >= 0)` là lớp bảo vệ cuối: nếu code tính sai, database báo lỗi và cả transaction bị hủy.

### `suppliers`

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `id` | `serial` | | | PK |
| `name` | `varchar(150)` | không | | |
| `tax_code` | `varchar(20)` | không | | `UNIQUE` (BR-15) |
| `phone` | `varchar(20)` | có | | |
| `email` | `varchar(120)` | có | | |
| `address` | `varchar(255)` | có | | |
| `status` | `varchar(20)` | không | `'active'` | `CHECK IN ('active', 'stopped')` (BR-16); đổi được cả hai chiều (BR-29) |

---

## 4. Đơn hàng

### `orders`

Đơn mua và đơn bán chung một bảng, phân biệt bằng `type` (mục 6 của `03_CLASS_DIAGRAM.md`).

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `id` | `serial` | | | PK |
| `code` | `varchar(20)` | không | | `UNIQUE` |
| `type` | `varchar(10)` | không | | `CHECK IN ('purchase', 'sales')` |
| `status` | `varchar(30)` | không | `'pending'` | Tập giá trị phụ thuộc `type`, xem `ck_orders_status` |
| `supplier_id` | `int` | có | | FK → `suppliers`; chỉ đơn mua |
| `recipient_name` | `varchar(100)` | có | | Chỉ đơn bán (BR-25) |
| `recipient_phone` | `varchar(20)` | có | | Chỉ đơn bán (BR-25) |
| `shipping_address` | `varchar(255)` | có | | Chỉ đơn bán (BR-25) |
| `created_by` | `int` | không | | FK → `users` |
| `approved_by` | `int` | có | | FK → `users` |
| `created_at` | `timestamptz` | không | `now()` | |
| `approved_at` | `timestamptz` | có | | |
| `note` | `text` | có | | |

| Ràng buộc bảng | Biểu thức (rút gọn) | Ý nghĩa |
|---|---|---|
| `ck_orders_status` | đơn mua: `pending`, `approved`, `partially_received`, `completed`, `cancelled`; đơn bán: `pending`, `approved`, `shipped`, `cancelled` | Mỗi loại đơn chỉ nhận trạng thái của riêng nó |
| `ck_orders_purchase_fields` | đơn mua: có `supplier_id`, để trống 3 cột người nhận | Không lẫn dữ liệu giữa hai loại |
| `ck_orders_sales_fields` | đơn bán: không có `supplier_id`, bắt buộc đủ 3 cột người nhận | BR-25 |
| `ck_orders_approved_pair` | `approved_by` và `approved_at` cùng có hoặc cùng trống | |
| `ck_orders_approved_status` | `pending` thì chưa có người duyệt; các trạng thái sau duyệt (`approved`, `partially_received`, `completed`, `shipped`) bắt buộc có | Đơn `cancelled` có thể đã duyệt hoặc chưa, nên không ràng buộc |

Index: `ix_orders_type_status (type, status)` cho danh sách đơn có lọc; `ix_orders_supplier (supplier_id)` cho BR-16 (tìm đơn chưa hoàn thành của nhà cung cấp).

Vòng đời trạng thái:

| Loại | Luồng |
|---|---|
| Đơn mua | `pending → approved → partially_received → completed`, hoặc `cancelled` |
| Đơn bán | `pending → approved → shipped`, hoặc `cancelled` |

### `order_lines`

| Cột | Kiểu | Null | Ràng buộc / ghi chú |
|---|---|---|---|
| `id` | `serial` | | PK |
| `order_id` | `int` | không | FK → `orders`, `ON DELETE CASCADE` |
| `product_id` | `int` | không | FK → `products` |
| `quantity` | `int` | không | `CHECK > 0` |
| `unit_price` | `numeric(12,2)` | không | `CHECK >= 0` (NFR-07) |

`UNIQUE (order_id, product_id)`: một sản phẩm chỉ xuất hiện một lần trong đơn, muốn thêm thì tăng số lượng. Nhờ vậy cộng dồn số lượng đã nhận theo sản phẩm (UC-01.1) không bị nhầm dòng.

---

## 5. Phiếu kho và thẻ kho

### `stock_documents`

Phiếu nhập, phiếu xuất và phiếu điều chỉnh chung một bảng, phân biệt bằng `type`.

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `id` | `serial` | | | PK |
| `code` | `varchar(20)` | không | | `UNIQUE`, ví dụ `PN-001`, `PX-005` |
| `type` | `varchar(12)` | không | | `CHECK IN ('import', 'export', 'adjustment')` |
| `status` | `varchar(12)` | không | `'pending'` | `CHECK IN ('pending', 'approved', 'cancelled')` |
| `warehouse_id` | `int` | không | | FK → `warehouses` |
| `supplier_id` | `int` | có | | FK → `suppliers`; phiếu nhập bắt buộc |
| `purchase_order_id` | `int` | có | | FK → `orders`; phiếu nhập, không bắt buộc |
| `sales_order_id` | `int` | có | | FK → `orders`; phiếu xuất bắt buộc (BR-24) |
| `created_by` | `int` | không | | FK → `users` |
| `approved_by` | `int` | có | | FK → `users` |
| `created_at` | `timestamptz` | không | `now()` | |
| `approved_at` | `timestamptz` | có | | |
| `note` | `text` | có | | |

Cột nào dùng cho loại phiếu nào:

| Loại phiếu | `supplier_id` | `purchase_order_id` | `sales_order_id` | Ràng buộc |
|---|---|---|---|---|
| `import` | **bắt buộc** | không bắt buộc | trống | `ck_docs_import_fields` |
| `export` | trống | trống | **bắt buộc** | `ck_docs_export_fields` |
| `adjustment` | trống | trống | trống | `ck_docs_adjustment_fields` |

| Ràng buộc khác | Biểu thức | Ý nghĩa |
|---|---|---|
| `ck_docs_approved` | `(status = 'approved') = (approved_by IS NOT NULL AND approved_at IS NOT NULL)` | Chỉ phiếu đã duyệt mới có người duyệt và thời điểm duyệt |
| `ck_docs_approved_pair` | `(approved_by IS NULL) = (approved_at IS NULL)` | Không có phiếu nào chỉ có một trong hai cột |
| `uq_docs_one_approved_export` | `UNIQUE (sales_order_id) WHERE type = 'export' AND status = 'approved'` | BR-24: mỗi đơn bán chỉ có một phiếu xuất được duyệt, kể cả khi hai người duyệt cùng lúc |

`uq_docs_one_approved_export` là **index một phần** (có `WHERE`). DBML chưa hỗ trợ loại index này nên phải tự thêm trong migration (mục 8).

Index: `ix_docs_type_status (type, status)` cho danh sách phiếu có lọc; `ix_docs_purchase_order`, `ix_docs_sales_order` để tìm phiếu theo đơn (BR-10: còn phiếu chờ duyệt thì không hủy đơn). PostgreSQL **không tự tạo index cho khóa ngoại**, nên phải khai báo.

**Vì sao tách `purchase_order_id` và `sales_order_id` thay vì một cột `order_id`?**

| | Một cột `order_id` | Hai cột (đang dùng) |
|---|---|---|
| Đọc dữ liệu | Phải xem `type` mới biết đơn mua hay đơn bán | Tên cột nói rõ |
| Model SQLAlchemy | Một quan hệ `order` dùng chung | Hai quan hệ `purchase_order`, `sales_order`, khớp sơ đồ lớp |
| Index BR-24 | Được | Được, và rõ nghĩa hơn |
| Chặn trỏ nhầm loại đơn | **Không** | **Không** (xem dưới) |

Cả hai cách đều trỏ tới `orders.id`, nên database **không biết** đơn được trỏ tới là đơn mua hay đơn bán; `CHECK` không đọc được bảng khác. Việc này kiểm tra trong code (mục 6). Nếu sau này muốn database tự chặn, có thể dùng khóa ngoại kép `(sales_order_id, 'sales') → orders(id, type)`, nhưng cần thêm cột sinh tự động và `UNIQUE (id, type)` trên `orders`. Với GĐ1 thì chưa cần.

### `stock_document_lines`

| Cột | Kiểu | Null | Ràng buộc / ghi chú |
|---|---|---|---|
| `id` | `serial` | | PK |
| `document_id` | `int` | không | FK → `stock_documents`, `ON DELETE CASCADE` |
| `product_id` | `int` | không | FK → `products` |
| `quantity` | `int` | không | `CHECK <> 0`; nhập/xuất: dương; điều chỉnh: dương là tăng, âm là giảm (BR-27) |
| `unit_price` | `numeric(12,2)` | có | `CHECK >= 0`; phiếu điều chỉnh có thể để trống |
| `reason` | `varchar(255)` | có | Bắt buộc với phiếu điều chỉnh (BR-27) |

`UNIQUE (document_id, product_id)`: một sản phẩm chỉ một dòng trong phiếu. Nhờ vậy mỗi dòng phiếu sinh đúng một dòng thẻ kho khi duyệt.

### `stock_movements`

Thẻ kho (UC-01.10). Mỗi dòng phiếu khi được duyệt sinh một dòng ở đây. Chỉ thêm mới, không sửa, không xóa (BR-26).

| Cột | Kiểu | Null | Mặc định | Ràng buộc / ghi chú |
|---|---|---|---|---|
| `id` | `bigserial` | | | PK |
| `product_id` | `int` | không | | FK → `products` |
| `warehouse_id` | `int` | không | | FK → `warehouses` |
| `document_id` | `int` | không | | FK → `stock_documents` |
| `type` | `varchar(12)` | không | | Chép từ `stock_documents.type` |
| `quantity` | `int` | không | | `CHECK <> 0`; mang dấu: + vào kho, − ra kho |
| `balance_after` | `int` | không | | `CHECK >= 0`; tồn sau biến động |
| `created_by` | `int` | không | | FK → `users`; người duyệt phiếu |
| `created_at` | `timestamptz` | không | `now()` | |

| Ràng buộc / index | Ý nghĩa |
|---|---|
| `ck_movements_sign` | Nhập thì `quantity > 0`, xuất thì `< 0`, điều chỉnh thì tùy dấu |
| `uq_movements_document_product (document_id, product_id, warehouse_id)` | Lỡ chạy duyệt hai lần thì lần sau bị database chặn, thẻ kho không bị ghi trùng |
| `ix_movements_product_time (product_id, warehouse_id, created_at)` | Xem thẻ kho của một sản phẩm theo thời gian |

**Vì sao chép `type` và lưu `balance_after` dù có thể tính ra?** Thẻ kho là dữ liệu lịch sử, chỉ thêm mới. Lưu sẵn thì xem thẻ kho không phải `JOIN` sang phiếu hay cộng dồn từ đầu. Hai giá trị này không bao giờ bị sửa nên không lo lệch.

---

## 6. Những quy tắc kiểm tra trong code

Những quy tắc sau cần đọc bảng khác hoặc đếm nhiều dòng, nên `CHECK` không làm được. Code phải kiểm tra, ghi mã BR trong comment và có test `TC-xx` tương ứng.

| Quy tắc | Kiểm tra ở đâu | Mã |
|---|---|---|
| `purchase_order_id` phải là đơn `type = 'purchase'`, trạng thái `approved` hoặc `partially_received` | Lập phiếu nhập và lúc duyệt | UC-01.1 |
| `sales_order_id` phải là đơn `type = 'sales'`, trạng thái `approved` | Lập phiếu xuất và lúc duyệt | BR-24, BR-10 |
| Phiếu nhập theo đơn: `supplier_id` = `orders.supplier_id` của đơn | Lập và sửa phiếu nhập | UC-01.1 |
| Phiếu nhập theo đơn: chỉ sản phẩm có trên đơn, không quá số lượng còn thiếu | Lập, sửa và lúc duyệt phiếu nhập | BR-30 |
| Phiếu xuất: dòng phiếu trùng đúng sản phẩm và số lượng trên đơn bán | Lập phiếu xuất | BR-24 |
| Dấu `quantity` của dòng phiếu đúng theo loại phiếu | Lập và sửa phiếu | BR-27 |
| `reason` bắt buộc với dòng phiếu điều chỉnh | Lập và sửa phiếu điều chỉnh | BR-27 |
| Chỉ admin lập và sửa phiếu điều chỉnh | Route + service | BR-27, NFR-02 |
| Chỉ sửa / hủy phiếu `pending` | Service phiếu | BR-01, BR-04 |
| Chỉ sửa đơn `pending` | Service đơn | BR-09 |
| Không hủy đơn đã có phiếu duyệt, hoặc còn phiếu `pending` (báo mã phiếu) | Hủy đơn | BR-10 |
| Không ngừng kinh doanh sản phẩm còn tồn | Ngừng kinh doanh | BR-07 |
| Sản phẩm đã có phiếu thì không xóa | Xóa sản phẩm (khóa ngoại `RESTRICT` cũng chặn) | BR-06 |
| Chỉ admin mở bán lại sản phẩm đã ngừng | Route + service | BR-28, NFR-02 |
| Không dừng hợp tác nhà cung cấp còn đơn chưa hoàn thành | Dừng hợp tác | BR-16 |
| Chỉ admin mở hợp tác lại với nhà cung cấp đã dừng | Route + service | BR-29, NFR-02 |
| Không mở lại tài khoản đã nghỉ việc | Mở khóa (`ck_users_resigned_locked` cũng chặn) | BR-17 |
| Admin không tự khóa, tự hạ quyền; luôn còn ít nhất một admin hoạt động | Đổi quyền, khóa, cho nghỉ việc | BR-19 |
| Không sửa / xóa `activity_logs`, `stock_movements` | Không viết route sửa/xóa | BR-21, BR-26 |

Những chỗ database **cũng** chặn (khóa ngoại `RESTRICT`, `CHECK`) là lớp bảo vệ thứ hai. Code vẫn nên kiểm tra trước để báo lỗi tiếng Việt dễ hiểu, thay vì để người dùng thấy lỗi `IntegrityError`.

---

## 7. Duyệt phiếu ở mức database

Toàn bộ chạy trong **một transaction** (BR-03, BR-26, NFR-05). Bất kỳ bước nào lỗi thì `ROLLBACK`, tồn kho không đổi. Ví dụ duyệt phiếu xuất `id = 5` theo đơn bán `id = 12`:

```sql
BEGIN;

-- 1. Khóa và kiểm tra lại phiếu: vẫn còn pending
SELECT status FROM stock_documents WHERE id = 5 FOR UPDATE;

-- 2. Phiếu theo đơn: khóa và kiểm tra lại đơn vẫn còn hiệu lực (BR-10)
SELECT type, status FROM orders WHERE id = 12 FOR UPDATE;

-- 3a. Tạo sẵn dòng tồn còn thiếu (sản phẩm lần đầu vào kho) để bước 3b có dòng mà khóa
INSERT INTO stocks (product_id, warehouse_id, quantity)
VALUES (3, 1, 0), (7, 1, 0)
ON CONFLICT (product_id, warehouse_id) DO NOTHING;

-- 3b. Khóa các dòng tồn của sản phẩm trong phiếu, ÁP DỤNG CHO MỌI LOẠI PHIẾU (NFR-05).
--    ORDER BY để hai giao dịch luôn khóa theo cùng thứ tự, tránh deadlock.
SELECT product_id, quantity FROM stocks
WHERE warehouse_id = 1 AND product_id IN (3, 7)
ORDER BY product_id
FOR UPDATE;

-- 4. Cập nhật tồn (CHECK quantity >= 0 chặn nếu không đủ hàng, BR-02)
UPDATE stocks SET quantity = quantity - 10 WHERE product_id = 3 AND warehouse_id = 1;

-- 5. Ghi thẻ kho với balance_after là tồn vừa cập nhật (BR-26)
INSERT INTO stock_movements (product_id, warehouse_id, document_id, type, quantity, balance_after, created_by)
VALUES (3, 1, 5, 'export', -10, <tồn sau bước 4>, <id người duyệt>);

-- 6. Đổi trạng thái phiếu và đơn
UPDATE stock_documents SET status = 'approved', approved_by = <id>, approved_at = now() WHERE id = 5;
UPDATE orders SET status = 'shipped' WHERE id = 12;

-- 7. Ghi nhật ký (NFR-03)
INSERT INTO activity_logs (user_id, action, target_type, target_id) VALUES (<id>, 'approve_document', 'stock_document', 5);

COMMIT;
```

| Bước | Vì sao cần |
|---|---|
| 1, 2 | Hai người cùng bấm duyệt hoặc một người hủy đơn đúng lúc người kia duyệt phiếu: `FOR UPDATE` bắt người đến sau chờ, rồi đọc lại trạng thái mới nhất |
| 3a | `FOR UPDATE` chỉ khóa được dòng đã tồn tại. Hai phiếu nhập cùng lúc một sản phẩm mới mà cùng `INSERT` thì một phiếu lỗi trùng khóa chính. `ON CONFLICT DO NOTHING` tạo dòng nếu chưa có, có rồi thì bỏ qua |
| 3b | Không khóa thì hai phiếu duyệt cùng lúc đều đọc tồn cũ, `balance_after` sai. Khóa cả với phiếu nhập vì phiếu nhập cũng ghi `balance_after` |
| 3b (`ORDER BY`) | Phiếu A khóa sản phẩm 3 rồi 7, phiếu B khóa 7 rồi 3 thì kẹt nhau (deadlock). Khóa theo cùng thứ tự thì không |
| 4 | Dòng tồn chắc chắn đã có (bước 3a) nên luôn là `UPDATE` |
| 6 | Phiếu nhập theo đơn mua thì cập nhật đơn sang `partially_received` hoặc `completed` |

Trong SQLAlchemy, bước 3a dùng `sqlalchemy.dialects.postgresql.insert(Stock).on_conflict_do_nothing()`, bước 3b viết bằng `select(Stock).where(...).order_by(Stock.product_id).with_for_update()`. Cả hàm duyệt nằm trong một `db.session`, chỉ gọi `commit()` một lần ở cuối.

---

## 8. Đối chiếu với code hiện tại

Đã có đủ 12 bảng của GĐ1 và bảng `api_keys` của GĐ2:

| Bảng | Model | Migration | So với ERD |
|---|---|---|---|
| `users` | `app/modules/auth/models.py` | `7b0110f0a113`, `cde3d7580609` | Đủ cột và 2 `CHECK`; khác một điểm về giá trị mặc định (bên dưới) |
| `activity_logs` | `app/modules/activity/models.py` | `3014520f23e1` | Khớp |
| `categories` | `app/modules/categories/models.py` | `8ec8eaed2940` | Khớp |
| `products` | `app/modules/products/models.py` | `8ec8eaed2940` | Khớp |
| `suppliers` | `app/modules/suppliers/models.py` | `dc7bf5cc649c` | Khớp |
| `warehouses`, `stocks` | `app/modules/warehouses/models.py` | `dc7bf5cc649c` | Khớp |
| `orders`, `order_lines` | `app/modules/orders/models.py` | `bd5b5cd2960f` | Khớp |
| `stock_documents`, `stock_document_lines`, `stock_movements` | `app/modules/documents/models.py` | `a36a3c5d9e4a` | Khớp |
| `api_keys` (GĐ2) | `app/modules/api/models.py` | `86efd7c87e82` | Khớp |

Điểm khác ở `users`: ERD ghi `role` mặc định `'staff'` và `is_active_account` mặc định `true`, nhưng model chỉ khai báo `default=` (phía Python), database không có giá trị mặc định. Thêm người dùng qua app thì không ảnh hưởng; viết `INSERT` bằng tay thì phải ghi rõ hai cột này. Muốn khớp hẳn thì thêm `server_default` vào model và viết migration.

Những thứ `flask db migrate` (Alembic autogenerate) **không tự sinh**, phải tự thêm vào file migration hoặc khai báo rõ trong model:

| Thứ | Cách làm |
|---|---|
| `CHECK` | Khai báo `db.CheckConstraint(..., name="ck_...")` trong `__table_args__`; Alembic chỉ sinh khi tạo bảng mới, sửa `CHECK` ở bảng đã có thì phải tự viết `op.create_check_constraint` |
| Index một phần `uq_docs_one_approved_export` | `db.Index(..., unique=True, postgresql_where=...)` trong `__table_args__`, rồi kiểm tra file migration có dòng `postgresql_where` |
| Kho mặc định của GĐ1 | `op.bulk_insert` trong migration, hoặc một lệnh `flask` khởi tạo |

Sau mỗi lần `flask db migrate`, **đọc file migration** trước khi `flask db upgrade`.

---

## 9. Mở rộng ở GĐ3 (chưa thiết kế chi tiết)

| Bảng | Vai trò | Thay đổi với bảng hiện có |
|---|---|---|
| `batches` | Lô hàng, có `expiry_date` | `stocks` thêm `batch_id` vào khóa chính; `stock_document_lines`, `stock_movements` thêm `batch_id` |
| `storage_locations` | Vị trí trong kho (khu – kệ – tầng – ô); `UNIQUE (warehouse_id, code)` (BR-23) | Tương tự `batches` |
| Phiếu kiểm kê | `stock_documents.type` thêm `'stocktake'`; dòng phiếu thêm số lượng thực tế | Sửa `CHECK` của `type`; duyệt xong sinh phiếu điều chỉnh (BR-11, BR-12) |
| Phiếu chuyển kho | `stock_documents.type` thêm `'transfer'`, thêm `to_warehouse_id` | Sửa `CHECK`; duyệt sinh 2 dòng thẻ kho (xuất kho nguồn, nhập kho đích) |

Nhờ enum dùng `varchar` + `CHECK`, thêm loại phiếu chỉ cần sửa `CHECK` trong migration, không phải đổi kiểu cột.
