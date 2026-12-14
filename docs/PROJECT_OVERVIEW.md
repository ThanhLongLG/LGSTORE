## Phân tích bài toán: Hệ thống quản lý kho (Inventory)

### 1. Mục tiêu
Xây dựng hệ thống quản lý kho hàng giúp theo dõi sản phẩm, tồn kho, nhà cung cấp và các đơn nhập, xuất hàng. Hệ thống có thể kết nối với web bán hàng thông qua đơn bán (sales order).

### 2. Các chức năng chính

**2.1. Quản lý danh mục và sản phẩm (Category management)**
- Quản lý các nhóm hàng (danh mục).
- Mỗi danh mục chứa nhiều sản phẩm (Products).
- Hạn sử dụng quản lý theo lô hàng (GĐ3).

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
2. Số lượng được cập nhật khi phiếu nhập, xuất, điều chỉnh được duyệt.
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
    PRD --> EXP(["Expiration date (GĐ3, theo lô)"])

    WH --> QTY([Quantity])

    ORD --> SO([Sales order])
    ORD --> PO([Purchase order])
```


### 4. Phạm vi dự án
 
Dự án này **chỉ làm phần kho**. Web bán hàng là một hệ thống riêng; kho sẽ cung cấp API để web kết nối vào ở giai đoạn 2.

#### 4.1. Trong phạm vi, chia theo giai đoạn
 
| Giai đoạn | Nội dung | Kết quả đạt được |
|---|---|---|
| **1. Bản lõi (MVP)**(sản phẩm khả dụng tối thiểu) | Danh mục, sản phẩm, một kho, nhà cung cấp, đơn mua và nhập kho, đơn bán (tạo tay) và xuất kho, phiếu điều chỉnh, duyệt phiếu và đơn, stock movement và lịch sử biến động kho, báo cáo cơ bản (xem, lọc), quản lý nhân viên và tài khoản, đăng nhập (2 vai trò: admin, nhân viên) | Một người dùng nhập, xuất, xem tồn kho đúng, trọn vòng |
| **2. Kết nối web bán hàng** | API xem tồn theo `sku`, API nhận đơn bán, API key bảo vệ, giữ chỗ hàng, webhook báo trạng thái | Web bán hàng gọi được vào kho, đơn từ web tự vào kho |
| **3. Mở rộng (chỉ khi cần)** | Nhiều kho và vị trí kệ, quản lý theo lô và hạn dùng từng lô, kiểm kê, chuyển kho, trả hàng, phân quyền chi tiết, in và xuất file báo cáo, cấu hình hệ thống | Kho dùng được cho quy mô lớn hơn |
 
#### 4.2. Ngoài phạm vi
- Thanh toán, kế toán, hóa đơn điện tử.
- Tích hợp hãng vận chuyển (GHN, GHTK...).
- Quản lý khách hàng đầy đủ (điểm thành viên, lịch sử mua): thuộc về web bán hàng. Kho chỉ lưu tên, số điện thoại, địa chỉ giao ngay trên đơn bán.
- Quét mã vạch, ứng dụng điện thoại riêng.
- Tính giá vốn theo FIFO hoặc bình quân gia quyền.
- Đa tiền tệ, đa ngôn ngữ.
- Xây dựng chính web bán hàng.

### 5. Công nghệ sử dụng
 
| Thành phần | Lựa chọn | Lý do |
|---|---|---|
| Backend | Python, Flask | Đã chọn; nhẹ, dễ học |
| Cơ sở dữ liệu | PostgreSQL | Bền khi chạy thật; có transaction và khóa dòng (`SELECT ... FOR UPDATE`) giúp tồn kho không bị âm và thẻ kho không sai khi nhiều phiếu được duyệt cùng lúc |
| ORM và migration | Flask-SQLAlchemy, Flask-Migrate | Định nghĩa bảng bằng Python, nâng cấp cấu trúc bảng an toàn |
| Đăng nhập | Flask-Login | Quản lý phiên đăng nhập của nhân viên |
| Form và bảo mật form | Flask-WTF | Có CSRF token và kiểm tra dữ liệu cho mọi form POST |
| Cấu hình | python-dotenv (file `.env`) | Tách `SECRET_KEY`, chuỗi kết nối DB ra khỏi mã nguồn |
| Giao diện | Jinja2 (kế thừa template), HTML, CSS, JavaScript thuần | Đã có sẵn; render phía server, không cần bước build. Có thể thêm HTMX hoặc Alpine.js khi cần tương tác nhiều |
| API (giai đoạn 2) | Flask Blueprint `api`, trả JSON, bảo vệ bằng API key (lưu dạng hash), Flask-Limiter, ký webhook bằng HMAC | Tách khỏi các trang giao diện; giới hạn số lần gọi và giúp web bán hàng xác thực webhook |
| Chạy thật (deploy) | Gunicorn (Linux) hoặc Waitress (Windows) | `flask run` chỉ dùng khi phát triển |
| Môi trường DB (tùy chọn) | Docker cho PostgreSQL | Cả nhóm dùng cùng phiên bản DB, cài bằng một lệnh |
| Kiểm thử | pytest, Postman | Kiểm thử logic tồn kho và thử API |
| Chất lượng mã | Ruff (lint và format) | Giữ code đồng nhất khi làm nhóm |
| Quản lý mã nguồn | Git, GitHub | Lưu lịch sử, làm việc theo nhánh |

**Lưu ý kỹ thuật:**
- Giá tiền dùng kiểu `Numeric(12, 2)`, không dùng `Float`, để tránh sai số.
- Khi phiếu nhập, xuất, điều chỉnh được duyệt, cập nhật số lượng và ghi stock movement trong **cùng một transaction**.
- Mật khẩu và API key chỉ lưu dạng hash.

### 6. Chi phí dự kiến
 
Chi phí của dự án này gồm hai phần: **công sức** (chiếm gần hết) và **hạ tầng** (rất nhỏ). Các con số dưới đây là ước tính để lập kế hoạch.
 
Tỷ giá tạm tính: 26.000đ/USD.