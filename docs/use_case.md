# Sơ đồ Use Case – Hệ thống quản lý kho

## 1. Tác nhân (Actors)

| Actor | Mô tả |
|---|---|
| **User** | Tác nhân trừu tượng (cha), chứa các chức năng dùng chung của mọi người dùng hệ thống. |
| **Staff** (Nhân viên kho) | Kế thừa User. Thực hiện các nghiệp vụ kho hằng ngày. |
| **Manager** (Quản lý kho) | Kế thừa User. Có toàn bộ quyền của User và thêm các chức năng quản lý. |

---

## 2. Sơ đồ use case tổng quát

![Sơ đồ use case tổng quát](assets/usecase-tong-quat.png)

### 2.1. Phân quyền

| Actor | Use case |
|---|---|
| User (Staff, Manager) | Quản lý nhập xuất kho, Quản lý sản phẩm, Quản lý đơn hàng, Kiểm kê kho |
| Manager | Thống kê báo cáo, Quản lý nhà cung cấp, Quản lý nhân viên, Quản lý hệ thống, Quản lý kho |

### 2.2. Mô tả use case

| Use case | Mô tả ngắn |
|---|---|
| Quản lý nhập xuất kho | Lập, xem, sửa phiếu nhập/xuất; duyệt, hủy phiếu; chuyển kho. |
| Quản lý sản phẩm | Thêm, sửa, xóa, tìm kiếm sản phẩm. |
| Quản lý đơn hàng | Tạo, theo dõi, cập nhật trạng thái đơn hàng. |
| Kiểm kê kho | Lập phiếu kiểm kê, nhập số lượng thực tế, điều chỉnh tồn kho khi chênh lệch. |
| Thống kê báo cáo | Xem báo cáo nhập xuất, tồn kho (chỉ đọc dữ liệu). |
| Quản lý nhà cung cấp | Thêm, sửa, xóa, tìm kiếm nhà cung cấp. |
| Quản lý nhân viên | Thêm, sửa, xóa, tìm kiếm thông tin nhân viên. |
| Quản lý hệ thống | Quản lý tài khoản, phân quyền, cấu hình hệ thống. |
| Quản lý kho | Quản lý danh mục kho, khu vực, vị trí chứa hàng. |

### 2.3. PlantUML

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UseCase_TongQuat
left to right direction
skinparam packageStyle rectangle

actor "Staff" as Staff
actor "User" as User
actor "Manager" as Manager

Staff --|> User
Manager --|> User

rectangle "Hệ thống quản lý kho" {
  usecase "Quản lý nhập xuất kho" as UC1
  usecase "Quản lý sản phẩm" as UC2
  usecase "Quản lý đơn hàng" as UC3
  usecase "Kiểm kê kho" as UC4
  usecase "Thống kê báo cáo" as UC5
  usecase "Quản lý nhà cung cấp" as UC6
  usecase "Quản lý nhân viên" as UC7
  usecase "Quản lý hệ thống" as UC8
  usecase "Quản lý kho" as UC9
}

User -- UC1
User -- UC2
User -- UC3
User -- UC4

Manager -- UC5
Manager -- UC6
Manager -- UC7
Manager -- UC8
Manager -- UC9
@enduml
```

</details>

---

## 3. Sơ đồ phân rã: Quản lý nhập xuất kho

![Sơ đồ phân rã Quản lý nhập xuất kho](assets/usecase-nhap-xuat-kho.png)

### 3.1. Phân quyền

| Actor | Use case |
|---|---|
| User (Staff, Manager) | Lập phiếu nhập kho, Lập phiếu xuất kho, Xem phiếu, Sửa phiếu |
| Manager | Duyệt phiếu, Hủy phiếu, Chuyển kho |

### 3.2. Quan hệ giữa các use case

| Quan hệ | Ý nghĩa |
|---|---|
| Lập phiếu nhập kho `<<include>>` Chọn nhà cung cấp | Khi lập phiếu nhập luôn phải chọn nhà cung cấp. |
| Chuyển kho `<<include>>` Lập phiếu xuất kho | Chuyển kho luôn tạo phiếu xuất từ kho nguồn. |
| In phiếu `<<extend>>` Xem phiếu | Khi xem phiếu, người dùng có thể chọn in (không bắt buộc). |

### 3.3. Quy tắc nghiệp vụ

- **Sửa phiếu:** chỉ được sửa khi phiếu **chưa được duyệt**.
- **Phiếu đã duyệt:** không được sửa. Nếu sai, Manager hủy phiếu rồi lập phiếu mới hoặc phiếu điều chỉnh.
- **Lập phiếu xuất kho** được gọi trực tiếp (xuất theo đơn hàng, trả nhà cung cấp, xuất hủy) hoặc gián tiếp qua **Chuyển kho**.

### 3.4. PlantUML

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UseCase_QuanLyNhapXuatKho
left to right direction
skinparam packageStyle rectangle

actor "Staff" as Staff
actor "User" as User
actor "Manager" as Manager

Staff --|> User
Manager --|> User

rectangle "Quản lý nhập xuất kho" {
  usecase "Sửa phiếu" as SuaPhieu
  usecase "Lập phiếu nhập kho" as LapNhap
  usecase "Chọn nhà cung cấp" as ChonNCC
  usecase "Xem phiếu" as XemPhieu
  usecase "In phiếu" as InPhieu
  usecase "Lập phiếu xuất kho" as LapXuat
  usecase "Chuyển kho" as ChuyenKho
  usecase "Hủy phiếu" as HuyPhieu
  usecase "Duyệt phiếu" as DuyetPhieu
}

User -- SuaPhieu
User -- LapNhap
User -- XemPhieu
User -- LapXuat

Manager -- ChuyenKho
Manager -- HuyPhieu
Manager -- DuyetPhieu

LapNhap .> ChonNCC : <<include>>
ChuyenKho .> LapXuat : <<include>>
InPhieu .> XemPhieu : <<extend>>

note right of SuaPhieu
  Chỉ sửa khi phiếu
  chưa được duyệt
end note
@enduml
```

</details>