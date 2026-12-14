# Tài liệu dự án KHO.CTRL — Hệ thống quản lý kho

## Thứ tự đọc

| # | Tài liệu | Trả lời câu hỏi |
|---|---|---|
| 0 | [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) | Làm gì, phạm vi đến đâu, dùng công nghệ gì, tốn bao nhiêu |
| 1 | [01_REQUIREMENTS.md](01_REQUIREMENTS.md) | Ai dùng, hệ thống phải làm được gì (mô tả chi tiết từng chức năng) |
| 2 | [02_USE_CASE.md](02_USE_CASE.md) | Người dùng tương tác với hệ thống thế nào; quy tắc nghiệp vụ (BR) và yêu cầu phi chức năng (NFR) |
| 3 | [03_CLASS_DIAGRAM.md](03_CLASS_DIAGRAM.md) | Các đối tượng nghiệp vụ và quan hệ |
| 4 | [04_DATABASE_ERD.md](04_DATABASE_ERD.md) | Bảng, cột, khóa, ràng buộc trong PostgreSQL |
| 5 | [05_SEQUENCE.md](05_SEQUENCE.md) | Các bước xử lý của từng luồng quan trọng |
| 6 | [06_STATE_ACTIVITY.md](06_STATE_ACTIVITY.md) | Vòng đời trạng thái đơn hàng, luồng hoạt động |
| 7 | [07_ARCHITECTURE.md](07_ARCHITECTURE.md) | Cấu trúc code, module, triển khai |
| 8 | [08_ROUTES_API.md](08_ROUTES_API.md) | Danh sách URL trang web và API |
| 9 | [09_DESIGN_SYSTEM.md](09_DESIGN_SYSTEM.md) | Màu, chữ, khoảng cách, component giao diện |
| 10 | [10_UI_SITEMAP.md](10_UI_SITEMAP.md) | Các màn hình, điều hướng, wireframe |
| 11 | [11_TEST_PLAN.md](11_TEST_PLAN.md) | Kiểm thử những gì, bằng cách nào |
| 12 | [12_ROADMAP.md](12_ROADMAP.md) | Làm việc gì trước, mất bao lâu |

## Quy ước mã định danh

| Tiền tố | Ý nghĩa | Ví dụ |
|---|---|---|
| `UC-xx` | Use case nhóm | UC-01 Quản lý nhập xuất kho |
| `UC-xx.y` | Use case chi tiết | UC-01.11 Lập phiếu điều chỉnh |
| `BR-xx` | Quy tắc nghiệp vụ | BR-02 Không xuất quá tồn kho |
| `NFR-xx` | Yêu cầu phi chức năng | NFR-01 Mật khẩu được băm |
| `TC-xx` | Test case | TC-01 Sửa phiếu đã duyệt bị từ chối |
| `GĐ1/2/3` | Giai đoạn trong phạm vi | GĐ2 = kết nối web bán hàng |

Danh sách mã UC, BR, NFR đầy đủ nằm ở [02_USE_CASE.md](02_USE_CASE.md). Mã phải nhất quán giữa tài liệu, code và test để truy vết được: **UC → BR → bảng/hàm → TC**.

## Sơ đồ

- **Use case** (`02_USE_CASE.md`): vẽ bằng StarUML, ảnh xuất ra `assets/usecase-*.png`. Khối "Xem mã PlantUML" là bản text tương đương để xem nhanh và so sánh thay đổi; sửa sơ đồ thì cập nhật cả ảnh lẫn mã PlantUML.
- **Các sơ đồ khác**: viết bằng [Mermaid](https://mermaid.js.org/) trong khối ` ```mermaid `. GitHub hiển thị trực tiếp; trên máy dùng VS Code (extension *Markdown Preview Mermaid Support*) hoặc dán vào https://mermaid.live để xem và sửa.
