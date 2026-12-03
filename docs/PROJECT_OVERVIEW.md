## Phân tích bài toán: Hệ thống quản lý kho (Inventory)

### 1. Mục tiêu
Xây dựng hệ thống quản lý kho hàng giúp theo dõi sản phẩm, tồn kho, nhà cung cấp và các đơn nhập, xuất hàng. Hệ thống có thể kết nối với web bán hàng thông qua đơn bán (sales order).

### 2. Các chức năng chính

**2.1. Quản lý danh mục và sản phẩm (Category management)**
- Quản lý các nhóm hàng (danh mục).
- Mỗi danh mục chứa nhiều sản phẩm (Products).
- Mỗi sản phẩm có thông tin hạn sử dụng (Expiration date).

**2.2. Quản lý kho (Warehouse management)**
- Quản lý thông tin các kho hàng.
- Theo dõi số lượng (Quantity) sản phẩm đang có trong từng kho.

**2.3. Quản lý nhà cung cấp (Supplier management)**
- Lưu và quản lý thông tin các nhà cung cấp hàng hóa.

**2.4. Quản lý đơn hàng (Order)**
- Đơn mua (Purchase order): đặt hàng từ nhà cung cấp để nhập kho.
- Đơn bán (Sales order): đơn hàng của khách cần xuất kho, nhận từ web bán hàng.

**2.5. Quản lý biến động kho (Stock movement)**
- Ghi lại mọi lần nhập kho, xuất kho và điều chỉnh số lượng.
- Là nguồn dữ liệu để đối chiếu tồn kho và truy vết khi có sai lệch.

**2.6. Báo cáo (Report)**
- Tổng hợp thông tin tồn kho, nhập xuất và đơn hàng phục vụ việc theo dõi và ra quyết định.

### 3. Luồng hoạt động tổng quát
1. Tạo đơn mua gửi nhà cung cấp, hàng về thì nhập kho và ghi stock movement.
2. Số lượng trong kho được cập nhật theo từng lần nhập, xuất.
3. Khi có đơn bán (từ web bán hàng), hệ thống xuất kho và ghi stock movement.
4. Báo cáo được tổng hợp từ dữ liệu tồn kho, đơn hàng và biến động kho.


```mermaid
flowchart LR
    INV([INVENTORY])

    INV --> CAT([Category management])
    INV --> STM([Stock movement])
    INV --> WH([Warehouse management])
    INV --> SUP([Supplier management])
    INV --> ORD([Order])
    INV --> REP([Report])

    CAT --> PRD([Products])
    PRD --> EXP([Expiration date])

    WH --> QTY([Quantity])

    ORD --> SO([Sales order])
    ORD --> PO([Purchase order])
```