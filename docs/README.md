# Tài liệu dự án KHO.CTRL — Hệ thống quản lý kho

## Thứ tự đọc

| # | Tài liệu | Trả lời câu hỏi |
|---|---|---|
| 0 | [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) | Làm gì, phạm vi đến đâu, dùng công nghệ gì, tốn bao nhiêu |
| 1 | [01_REQUIREMENTS.md](01_REQUIREMENTS.md) | Ai dùng, hệ thống phải làm được gì, quy tắc nghiệp vụ |
| 2 | [02_USE_CASE.md](02_USE_CASE.md) | Người dùng tương tác với hệ thống thế nào |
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
| `FR-xx` | Yêu cầu chức năng | FR-21 Tạo đơn mua |
| `NFR-xx` | Yêu cầu phi chức năng | NFR-03 Mật khẩu được băm |
| `BR-xx` | Quy tắc nghiệp vụ | BR-01 Không xuất quá tồn |
| `UC-xx` | Use case | UC-05 Nhận hàng, nhập kho |
| `TC-xx` | Test case | TC-01 Xuất quá tồn bị từ chối |
| `GĐ1/2/3` | Giai đoạn trong phạm vi | GĐ2 = kết nối web bán hàng |

Mã phải nhất quán giữa các file để truy vết được: FR → UC → lớp/bảng → test.

## Sơ đồ
Tất cả sơ đồ viết bằng [Mermaid](https://mermaid.js.org/) trong khối ` ```mermaid `. GitHub hiển thị trực tiếp; trên máy dùng VS Code (extension *Markdown Preview Mermaid Support*) hoặc dán vào https://mermaid.live để xem và sửa.
