# Sơ đồ lớp (Class Diagram) – Hệ thống quản lý kho

Phạm vi: **GĐ1** (xem `02_USE_CASE.md`). Các lớp của GĐ3 chỉ liệt kê ở mục 7, chưa vẽ.

Sơ đồ lớp mô tả **đối tượng nghiệp vụ**: mỗi lớp có dữ liệu gì, làm được gì, liên quan với lớp nào. Đây chưa phải bảng database; cách chuyển sang bảng nằm ở mục 6 và chi tiết ở `04_DATABASE_ERD.md`.

Quy ước:
- Tên lớp, thuộc tính, phương thức viết tiếng Anh (trùng với tên trong code); mô tả viết tiếng Việt.
- `+` công khai, `-` riêng tư, `#` chỉ lớp con dùng. Thuộc tính có `?` là được phép rỗng.
- Phương thức thực thi quy tắc nghiệp vụ ghi kèm mã BR ở bảng mô tả.

---

## 1. Sơ đồ tổng quan

Chỉ thể hiện các lớp và quan hệ, chưa có thuộc tính.

```mermaid
classDiagram
    direction LR

    User "1" --> "0..*" ActivityLog : ghi
    Category "1" --> "0..*" Product : chứa
    Product "1" --> "0..*" Stock : có tồn
    Warehouse "1" --> "0..*" Stock : chứa

    Supplier "1" --> "0..*" PurchaseOrder : nhận
    Order <|-- PurchaseOrder
    Order <|-- SalesOrder
    Order "1" *-- "1..*" OrderLine

    StockDocument <|-- ImportDocument
    StockDocument <|-- ExportDocument
    StockDocument <|-- AdjustmentDocument
    StockDocument "1" *-- "1..*" DocumentLine

    PurchaseOrder "0..1" <-- "0..*" ImportDocument : theo đơn
    SalesOrder "1" <-- "0..*" ExportDocument : theo đơn
    Supplier "1" <-- "0..*" ImportDocument : nhà cung cấp
    Warehouse "1" <-- "0..*" StockDocument : thuộc kho
    StockDocument "1" --> "0..*" StockMovement : sinh ra khi duyệt

    OrderLine "0..*" --> "1" Product
    DocumentLine "0..*" --> "1" Product
    StockMovement "0..*" --> "1" Product
    StockMovement "0..*" --> "1" Warehouse
```

Liên kết tới `User` (`created_by`, `approved_by` của đơn, phiếu và stock movement) không vẽ để sơ đồ gọn; xem thuộc tính ở các mục 4, 5.

| Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| `<\|--` | Kế thừa | Phiếu nhập **là một** phiếu kho |
| `*--` | Hợp thành: phần không tồn tại nếu thiếu tổng thể | Xóa phiếu thì dòng phiếu mất theo |
| `-->` | Liên kết | Sản phẩm thuộc một danh mục |
| `"1"`, `"0..*"` | Số lượng (bội số) | Một danh mục có 0 hoặc nhiều sản phẩm |

---

## 2. Người dùng và nhật ký

```mermaid
classDiagram
    direction LR

    class Role {
        <<enumeration>>
        ADMIN
        STAFF
    }

    class User {
        +int id
        +str username
        +str email
        +str full_name
        +str phone
        +Role role
        -str password_hash
        +bool is_active_account
        +bool must_change_password
        +datetime resigned_at?
        +datetime created_at
        +set_password(raw)
        +check_password(raw) bool
        +change_role(role, by)
        +lock(by)
        +unlock(by)
        +resign(by)
        +reset_password(raw, by)
    }

    class ActivityLog {
        +int id
        +User user
        +str action
        +str target_type
        +int target_id
        +str detail
        +datetime created_at
    }

    User --> Role
    User "1" --> "0..*" ActivityLog : ghi
```

| Lớp / phương thức | Mô tả | Quy tắc | UC |
|---|---|---|---|
| `User` | Vừa là hồ sơ nhân viên vừa là tài khoản đăng nhập (một bảng `users`). Manager trong tài liệu = `Role.ADMIN`. | | UC-07, UC-08 |
| `Role` | Giá trị lưu trong database là chữ thường: `"admin"`, `"staff"` (trùng với cột `role` hiện có). `ADMIN` / `STAFF` chỉ là tên hằng trong code. | | UC-08.3 |
| `set_password` / `check_password` | Trộn `PASSWORD_PEPPER` (HMAC-SHA256) rồi băm scrypt. Không gọi thẳng `generate_password_hash`. | NFR-01 | |
| `change_role` | Đổi vai trò. Không tự hạ quyền mình; luôn còn ít nhất một admin hoạt động. | BR-19 | UC-08.3 |
| `lock` / `unlock` | Khóa hoặc mở tài khoản (`is_active_account`). Không tự khóa mình. Không mở lại tài khoản đã nghỉ việc (`resigned_at` có giá trị). | BR-17, BR-18, BR-19 | UC-08.4 |
| `resign` | Cho nghỉ việc: ghi `resigned_at` và khóa tài khoản. Không xóa dữ liệu. | BR-17, BR-19 | UC-07.5 |
| `reset_password` | Admin đặt mật khẩu mới và bật `must_change_password`. | BR-20 | UC-08.5 |
| `ActivityLog` | Nhật ký thao tác: duyệt, hủy, điều chỉnh, đổi quyền... Chỉ thêm mới, không sửa, không xóa. | BR-21, NFR-03 | UC-08.7 |

---

## 3. Danh mục, sản phẩm, kho, nhà cung cấp

```mermaid
classDiagram
    direction LR

    class ProductStatus {
        <<enumeration>>
        ACTIVE
        DISCONTINUED
    }

    class SupplierStatus {
        <<enumeration>>
        ACTIVE
        STOPPED
    }

    class Category {
        +int id
        +str name
        +str description
        +can_delete() bool
    }

    class Product {
        +int id
        +str code
        +str name
        +Category category
        +str unit
        +Decimal price
        +int min_stock
        +ProductStatus status
        +discontinue()
        +reactivate()
        +total_quantity() int
        +is_low_stock() bool
    }

    class Warehouse {
        +int id
        +str code
        +str name
        +str address
    }

    class Stock {
        +Product product
        +Warehouse warehouse
        +int quantity
        +increase(qty)
        +decrease(qty)
    }

    class Supplier {
        +int id
        +str name
        +str tax_code
        +str phone
        +str email
        +str address
        +SupplierStatus status
        +stop_cooperation()
        +resume_cooperation()
    }

    Category "1" --> "0..*" Product : chứa
    Product "1" --> "0..*" Stock : có tồn
    Warehouse "1" --> "0..*" Stock : chứa
    Product --> ProductStatus
    Supplier --> SupplierStatus
```

| Lớp / phương thức | Mô tả | Quy tắc | UC |
|---|---|---|---|
| `Category.can_delete` | Chỉ xóa được danh mục không còn sản phẩm. | BR-08 | UC-02.7 |
| `Product.code` | Mã sản phẩm duy nhất. | BR-05 | UC-02.4, UC-02.5 |
| `Product.price` | Kiểu `Decimal`, không dùng `float`. | NFR-07 | |
| `Product.min_stock` | Tồn tối thiểu, dùng cho báo cáo hàng sắp hết. | | UC-05.5 |
| `Product.discontinue` | Không xóa sản phẩm đã có phiếu, chỉ chuyển `DISCONTINUED`; còn tồn kho thì không được ngừng. | BR-06, BR-07 | UC-02.6 |
| `Product.reactivate` | Mở bán lại sản phẩm đã ngừng: chuyển về `ACTIVE`, giữ nguyên mã và lịch sử. | BR-28 | UC-02.6 |
| `Warehouse` | GĐ1 chỉ có một kho, tạo sẵn khi khởi tạo hệ thống. Vẫn tách lớp riêng để GĐ3 mở rộng nhiều kho. | | UC-09.1, UC-09.3 |
| `Stock` | Tồn kho của một sản phẩm trong một kho. `quantity` luôn ≥ 0. | BR-02 | |
| `Stock.increase` / `decrease` | Chỉ được gọi khi duyệt phiếu, không gọi trực tiếp từ giao diện. `decrease` báo lỗi nếu làm tồn âm. | BR-02, BR-03 | |
| `Supplier.tax_code` | Mã số thuế duy nhất. | BR-15 | UC-06.4, UC-06.5 |
| `Supplier.stop_cooperation` | Không cho dừng khi còn đơn mua chưa hoàn thành. | BR-16 | UC-06.6 |
| `Supplier.resume_cooperation` | Mở hợp tác lại với nhà cung cấp đã dừng: chuyển về `ACTIVE`. | BR-29 | UC-06.6 |

---

## 4. Đơn hàng

```mermaid
classDiagram
    direction LR

    class PurchaseOrderStatus {
        <<enumeration>>
        PENDING
        APPROVED
        PARTIALLY_RECEIVED
        COMPLETED
        CANCELLED
    }

    class SalesOrderStatus {
        <<enumeration>>
        PENDING
        APPROVED
        SHIPPED
        CANCELLED
    }

    class Order {
        <<abstract>>
        +int id
        +str code
        +User created_by
        +User approved_by?
        +datetime created_at
        +datetime approved_at?
        +str note
        +edit()
        +approve(by)
        +cancel(by)
    }

    class PurchaseOrder {
        +Supplier supplier
        +PurchaseOrderStatus status
        +received_quantity(product) int
        +update_receiving_status()
    }

    class SalesOrder {
        +str recipient_name
        +str recipient_phone
        +str shipping_address
        +SalesOrderStatus status
        +mark_shipped()
    }

    class OrderLine {
        +Product product
        +int quantity
        +Decimal unit_price
    }

    Order <|-- PurchaseOrder
    Order <|-- SalesOrder
    Order "1" *-- "1..*" OrderLine
    OrderLine "0..*" --> "1" Product
    PurchaseOrder "0..*" --> "1" Supplier
    PurchaseOrder --> PurchaseOrderStatus
    SalesOrder --> SalesOrderStatus
```

| Lớp / phương thức | Mô tả | Quy tắc | UC |
|---|---|---|---|
| `Order` | Lớp trừu tượng chứa phần chung của đơn mua và đơn bán. Thuộc tính `status` nằm ở lớp con vì mỗi loại đơn có tập trạng thái riêng (`PurchaseOrderStatus`, `SalesOrderStatus`); `edit` / `approve` / `cancel` dùng chung 3 giá trị `PENDING`, `APPROVED`, `CANCELLED` mà cả hai enum đều có. | | UC-03 |
| `Order.edit` | Chỉ sửa khi đơn đang `PENDING`. | BR-09 | UC-03.7 |
| `Order.approve` | Manager duyệt đơn: `PENDING → APPROVED`. | | UC-03.8 |
| `Order.cancel` | Đơn mua đã có phiếu nhập, đơn bán đã xuất kho thì không được hủy. Còn phiếu `PENDING` theo đơn thì cũng không được hủy, và báo rõ mã phiếu (ví dụ "còn phiếu PX-005 chờ duyệt"). | BR-10 | UC-03.9 |
| `PurchaseOrder.update_receiving_status` | Gọi khi một phiếu nhập theo đơn được duyệt: nhận đủ thì `COMPLETED`, chưa đủ thì `PARTIALLY_RECEIVED`. | | UC-01.1 |
| `SalesOrder` | Chỉ lưu tên, SĐT, địa chỉ giao của người nhận; không có lớp khách hàng. GĐ1 tạo tay, GĐ2 nhận từ web qua API. | BR-25 | UC-03.3 |
| `SalesOrder.mark_shipped` | Gọi khi phiếu xuất theo đơn được duyệt: `APPROVED → SHIPPED`. Phiếu xuất luôn xuất đủ số lượng trên đơn nên không có trạng thái "xuất một phần". | BR-24 | UC-01.3 |
| `OrderLine.unit_price` | Kiểu `Decimal`. | NFR-07 | |

---

## 5. Phiếu kho và biến động kho

```mermaid
classDiagram
    direction LR

    class DocumentStatus {
        <<enumeration>>
        PENDING
        APPROVED
        CANCELLED
    }

    class MovementType {
        <<enumeration>>
        IMPORT
        EXPORT
        ADJUSTMENT
    }

    class StockDocument {
        <<abstract>>
        +int id
        +str code
        +Warehouse warehouse
        +DocumentStatus status
        +User created_by
        +User approved_by?
        +datetime created_at
        +datetime approved_at?
        +str note
        +edit()
        +approve(by)
        +cancel(by)
        #apply_to_stock()*
    }

    class ImportDocument {
        +Supplier supplier
        +PurchaseOrder purchase_order?
    }

    class ExportDocument {
        +SalesOrder sales_order
    }

    class AdjustmentDocument {
    }

    class DocumentLine {
        +Product product
        +int quantity
        +Decimal unit_price?
        +str reason?
    }

    class StockMovement {
        +int id
        +Product product
        +Warehouse warehouse
        +StockDocument document
        +MovementType type
        +int quantity
        +int balance_after
        +User created_by
        +datetime created_at
    }

    StockDocument <|-- ImportDocument
    StockDocument <|-- ExportDocument
    StockDocument <|-- AdjustmentDocument
    StockDocument "1" *-- "1..*" DocumentLine
    DocumentLine "0..*" --> "1" Product
    StockDocument "1" --> "0..*" StockMovement : sinh ra khi duyệt
    StockDocument "0..*" --> "1" Warehouse : thuộc kho
    ImportDocument "0..*" --> "0..1" PurchaseOrder : theo đơn
    ImportDocument "0..*" --> "1" Supplier : nhà cung cấp
    ExportDocument "0..*" --> "1" SalesOrder : theo đơn
    StockMovement "0..*" --> "1" Product
    StockDocument --> DocumentStatus
    StockMovement --> MovementType
```

| Lớp / phương thức | Mô tả | Quy tắc | UC |
|---|---|---|---|
| `StockDocument` | Lớp trừu tượng cho mọi loại phiếu. Luồng chung: tạo (`PENDING`) → sửa → duyệt (`APPROVED`) hoặc hủy (`CANCELLED`). | | UC-01 |
| `edit` | Chỉ sửa khi `PENDING`. Phiếu điều chỉnh chỉ Manager được sửa. | BR-01, BR-27 | UC-01.6 |
| `approve` | Trong **một transaction**, theo thứ tự: (1) phiếu theo đơn thì kiểm tra lại đơn vẫn còn hiệu lực (chưa hủy; với phiếu xuất: đơn chưa có phiếu xuất nào được duyệt). Đây là chốt chặn cuối khi hai người thao tác cùng lúc. (2) Khóa các dòng `Stock` của sản phẩm trong phiếu (`SELECT ... FOR UPDATE`), áp dụng cho **mọi loại phiếu**. (3) Gọi `apply_to_stock()`. (4) Ghi `StockMovement` cho từng dòng, kèm `balance_after`. (5) Ghi `ActivityLog`. Tồn kho chỉ thay đổi ở bước này. | BR-03, BR-10, BR-24, BR-26, NFR-03, NFR-05 | UC-01.7 |
| `cancel` | Chỉ hủy phiếu `PENDING`. Phiếu đã duyệt mà sai thì lập phiếu điều chỉnh. | BR-04 | UC-01.8 |
| `apply_to_stock()*` | Phương thức trừu tượng (dấu `*`): mỗi loại phiếu tự cài đặt cách cộng/trừ tồn. | | |
| `ImportDocument` | `apply_to_stock`: cộng tồn. Có đơn mua thì gọi `PurchaseOrder.update_receiving_status()`. Có đơn mua thì `supplier` lấy theo đơn, không được chọn nhà cung cấp khác; không có đơn mua thì chọn nhà cung cấp trực tiếp. | | UC-01.1, UC-01.2 |
| `ExportDocument` | `apply_to_stock`: trừ tồn (dòng tồn kho đã được khóa ở `approve`); không đủ tồn thì báo lỗi và hủy cả transaction. Bắt buộc theo đơn bán đã duyệt và xuất đủ số lượng trên đơn; mỗi đơn chỉ có một phiếu xuất được duyệt. Bội số `0..*` ở liên kết với `SalesOrder` vẫn đúng vì tính cả các phiếu đã hủy. Duyệt xong gọi `SalesOrder.mark_shipped()`. | BR-02, BR-24 | UC-01.3 |
| `AdjustmentDocument` | Chỉ Manager lập và sửa. `apply_to_stock`: cộng hoặc trừ theo dấu của `quantity`; dòng giảm không được làm tồn âm. | BR-02, BR-27 | UC-01.11 |
| `DocumentLine.quantity` | Phiếu nhập, xuất: số dương. Phiếu điều chỉnh: khác 0, dương là tăng, âm là giảm. | BR-27 | |
| `DocumentLine.reason` | Bắt buộc với dòng của phiếu điều chỉnh; để trống với phiếu nhập, xuất. | BR-27 | |
| `StockMovement` | Một dòng thẻ kho. `quantity` mang dấu (+ nhập, − xuất); `balance_after` là tồn sau biến động, giúp xem thẻ kho không cần cộng dồn. Chỉ thêm mới, không sửa, không xóa. | BR-26 | UC-01.10 |

---

## 6. Từ sơ đồ lớp sang database

| Trong sơ đồ lớp | Trong database (`04_DATABASE_ERD.md`) | Lý do |
|---|---|---|
| `Order` ← `PurchaseOrder`, `SalesOrder` | Một bảng `orders` có cột `type` (`purchase` / `sales`); cột riêng của từng loại để `NULL` khi không dùng | Hai loại đơn giống nhau phần lớn; một bảng thì truy vấn danh sách đơn đơn giản hơn |
| `StockDocument` ← 3 lớp con | Một bảng `stock_documents` có cột `type` (`import` / `export` / `adjustment`) | Tương tự; luồng duyệt và hủy dùng chung |
| Cột riêng của từng loại phiếu | `CHECK` theo `type`: phiếu xuất bắt buộc `sales_order_id`; phiếu nhập bắt buộc `supplier_id`; phiếu điều chỉnh để trống cả `sales_order_id`, `supplier_id`, `purchase_order_id` | Gộp một bảng thì cột riêng phải cho phép `NULL`, nên cần `CHECK` để database vẫn chặn dữ liệu thiếu (ví dụ `CHECK (type <> 'export' OR sales_order_id IS NOT NULL)`) |
| "Mỗi đơn bán chỉ có một phiếu xuất được duyệt" | Unique index một phần: `UNIQUE (sales_order_id) WHERE type = 'export' AND status = 'approved'` | BR-24 được chặn ở database, kể cả khi hai người duyệt cùng lúc |
| `DocumentLine`, `OrderLine` | Bảng `stock_document_lines`, `order_lines` | Quan hệ hợp thành → khóa ngoại kèm `ON DELETE CASCADE` |
| Kiểu `enumeration` | Cột `VARCHAR` kèm `CHECK (... IN (...))` hoặc kiểu `ENUM` của PostgreSQL | Chặn giá trị sai ngay từ database |
| `Stock` | Bảng `stocks`, khóa chính gồm (`product_id`, `warehouse_id`), `CHECK (quantity >= 0)` | BR-02 được bảo vệ cả ở code lẫn database |
| `Decimal` | `Numeric(12, 2)` | NFR-07 |
| Thuộc tính có `?` | Cột cho phép `NULL` | |

---

## 7. Mở rộng ở GĐ3 (chưa vẽ)

| Lớp | Vai trò | Gắn vào lớp hiện có |
|---|---|---|
| `Batch` | Lô hàng, có **hạn sử dụng** (`expiry_date`) | `DocumentLine`, `Stock` theo lô |
| `StorageLocation` | Vị trí lưu trữ trong kho (khu – kệ – tầng – ô) | `Warehouse` |
| `StocktakeDocument` | Phiếu kiểm kê; duyệt xong tự sinh `AdjustmentDocument` | Lớp con của `StockDocument` |
| `TransferDocument` | Phiếu chuyển kho (xuất kho nguồn, nhập kho đích) | Lớp con của `StockDocument` |

Nhờ `StockDocument` là lớp trừu tượng, thêm loại phiếu mới chỉ cần thêm lớp con và cài đặt `apply_to_stock()`, không phải sửa luồng duyệt và hủy.