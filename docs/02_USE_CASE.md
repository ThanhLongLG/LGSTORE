# Sơ đồ Use Case – Hệ thống quản lý kho

## 0. Quy ước mã định danh

| Tiền tố | Ý nghĩa | Ví dụ |
|---|---|---|
| `UC-xx` | Use case nhóm (sơ đồ tổng quát) | UC-01 Quản lý nhập xuất kho |
| `UC-xx.y` | Use case chi tiết (sơ đồ phân rã) | UC-01.1 Lập phiếu nhập kho |
| `BR-xx` | Quy tắc nghiệp vụ | BR-01 Chỉ sửa phiếu khi chưa duyệt |
| `NFR-xx` | Yêu cầu phi chức năng | NFR-01 Mật khẩu được băm |
| `TC-xx` | Test case | TC-01 Sửa phiếu đã duyệt bị từ chối |
| `GĐ1/2` | Giai đoạn trong phạm vi | GĐ1 = bản đầu tiên, GĐ2 = mở rộng |

Mã phải nhất quán giữa tài liệu, code và test để truy vết được: **UC → BR → bảng/hàm → TC**.
Trong code, ghi mã trong comment, ví dụ: `# BR-01: Chỉ sửa phiếu khi chưa duyệt`.

---

## 1. Tác nhân (Actors)

| Actor | Mô tả |
|---|---|
| **User** | Tác nhân trừu tượng (cha), chứa các chức năng dùng chung của mọi người dùng hệ thống. |
| **Staff** (Nhân viên kho) | Kế thừa User. Thực hiện các nghiệp vụ kho hằng ngày. |
| **Manager** (Quản lý kho) | Kế thừa User. Có toàn bộ quyền của User, thêm các chức năng quản lý và quản trị hệ thống. |

Tài khoản không tự đăng ký: Manager tạo tài khoản cho nhân viên. Tài khoản Manager đầu tiên được tạo sẵn khi khởi tạo hệ thống.

---

## 2. Sơ đồ use case tổng quát

![Sơ đồ use case tổng quát](assets/usecase-tong-quat.png)

| Mã | Use case | Actor | Mô tả ngắn |
|---|---|---|---|
| UC-01 | Quản lý nhập xuất kho | User | Lập, xem, sửa phiếu nhập/xuất; duyệt, hủy phiếu; chuyển kho. |
| UC-02 | Quản lý sản phẩm | User | Xem, tìm kiếm sản phẩm; thêm, sửa, xóa sản phẩm và danh mục. |
| UC-03 | Quản lý đơn hàng | User | Tạo, theo dõi, duyệt đơn đặt hàng gửi nhà cung cấp. |
| UC-04 | Kiểm kê kho | User | Lập phiếu kiểm kê, nhập số lượng thực tế, điều chỉnh tồn kho. |
| UC-05 | Thống kê báo cáo | Manager | Xem, lọc, in, xuất file các báo cáo (chỉ đọc dữ liệu). |
| UC-06 | Quản lý nhà cung cấp | Manager | Thêm, sửa, tìm kiếm nhà cung cấp; dừng hợp tác; xem lịch sử giao dịch. |
| UC-07 | Quản lý nhân viên | Manager | Thêm, sửa, tìm kiếm nhân viên; cho nghỉ việc. |
| UC-08 | Quản lý hệ thống | Manager | Tài khoản, phân quyền, mật khẩu, cấu hình, nhật ký hoạt động. |
| UC-09 | Quản lý kho | Manager | Danh sách kho và vị trí lưu trữ trong kho. |

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC_TongQuat
left to right direction
skinparam packageStyle rectangle

actor "Staff" as Staff
actor "User" as User
actor "Manager" as Manager

Staff --|> User
Manager --|> User

rectangle "Hệ thống quản lý kho" {
  usecase "Quản lý nhập xuất kho" as UC01
  usecase "Quản lý sản phẩm" as UC02
  usecase "Quản lý đơn hàng" as UC03
  usecase "Kiểm kê kho" as UC04
  usecase "Thống kê báo cáo" as UC05
  usecase "Quản lý nhà cung cấp" as UC06
  usecase "Quản lý nhân viên" as UC07
  usecase "Quản lý hệ thống" as UC08
  usecase "Quản lý kho" as UC09
}

User -- UC01
User -- UC02
User -- UC03
User -- UC04

Manager -- UC05
Manager -- UC06
Manager -- UC07
Manager -- UC08
Manager -- UC09
@enduml
```

</details>

---

## 3. UC-01 Quản lý nhập xuất kho

![UC-01 Quản lý nhập xuất kho](assets/usecase-nhap-xuat-kho.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc |
|---|---|---|---|---|
| UC-01.1 | Lập phiếu nhập kho | User | `<<include>>` UC-01.2 | |
| UC-01.2 | Chọn nhà cung cấp | – | | |
| UC-01.3 | Lập phiếu xuất kho | User | | BR-02 |
| UC-01.4 | Xem phiếu | User | | |
| UC-01.5 | In phiếu | – | `<<extend>>` UC-01.4 | |
| UC-01.6 | Sửa phiếu | User | | BR-01 |
| UC-01.7 | Duyệt phiếu | Manager | | BR-03 |
| UC-01.8 | Hủy phiếu | Manager | | BR-04 |
| UC-01.9 | Chuyển kho | Manager | `<<include>>` UC-01.3 | BR-02 |

Lập phiếu xuất kho được gọi trực tiếp (xuất theo đơn, trả nhà cung cấp, xuất hủy) hoặc gián tiếp qua Chuyển kho.

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC01_NhapXuatKho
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
  BR-01: Chỉ sửa khi phiếu
  chưa được duyệt
end note
@enduml
```

</details>

---

## 4. UC-02 Quản lý sản phẩm

![UC-02 Quản lý sản phẩm](assets/usecase-san-pham.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc |
|---|---|---|---|---|
| UC-02.1 | Xem danh sách sản phẩm | User | | |
| UC-02.2 | Tìm kiếm sản phẩm | User | | |
| UC-02.3 | Xem chi tiết sản phẩm | User | | |
| UC-02.4 | Thêm sản phẩm | Manager | | BR-05 |
| UC-02.5 | Sửa sản phẩm | Manager | `<<include>>` UC-02.2 | BR-05 |
| UC-02.6 | Xóa sản phẩm | Manager | `<<include>>` UC-02.2 | BR-06, BR-07 |
| UC-02.7 | Quản lý danh mục sản phẩm | Manager | | BR-08 |

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC02_SanPham
left to right direction
skinparam packageStyle rectangle

actor "Staff" as Staff
actor "User" as User
actor "Manager" as Manager

Staff --|> User
Manager --|> User

rectangle "Quản lý sản phẩm" {
  usecase "Xem danh sách sản phẩm" as XemDS
  usecase "Tìm kiếm sản phẩm" as TimKiem
  usecase "Xem chi tiết sản phẩm" as XemCT
  usecase "Thêm sản phẩm" as Them
  usecase "Sửa sản phẩm" as Sua
  usecase "Xóa sản phẩm" as Xoa
  usecase "Quản lý danh mục sản phẩm" as QLDM
}

User -- XemDS
User -- TimKiem
User -- XemCT

Manager -- Them
Manager -- Sua
Manager -- Xoa
Manager -- QLDM

Sua .> TimKiem : <<include>>
Xoa .> TimKiem : <<include>>

note right of Xoa
  BR-06: Sản phẩm đã có phiếu
  chỉ chuyển "Ngừng kinh doanh"
end note
@enduml
```

</details>

---

## 5. UC-03 Quản lý đơn hàng

Đơn hàng là **đơn đặt hàng gửi nhà cung cấp**. Khi hàng về, nhân viên lập phiếu nhập kho (UC-01.1) dựa trên đơn.

Trạng thái: `Chờ duyệt → Đã duyệt → Đã nhận một phần → Hoàn thành`, hoặc `→ Đã hủy`.

![UC-03 Quản lý đơn hàng](assets/usecase-don-hang.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc |
|---|---|---|---|---|
| UC-03.1 | Tạo đơn đặt hàng | User | `<<include>>` UC-03.2 | |
| UC-03.2 | Chọn nhà cung cấp | – | | |
| UC-03.3 | Xem danh sách đơn hàng | User | | |
| UC-03.4 | Tìm kiếm đơn hàng | – | `<<extend>>` UC-03.3 | |
| UC-03.5 | In đơn hàng | – | `<<extend>>` UC-03.3 | |
| UC-03.6 | Sửa đơn hàng | User | | BR-09 |
| UC-03.7 | Duyệt đơn hàng | Manager | | |
| UC-03.8 | Hủy đơn hàng | Manager | | BR-10 |

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC03_DonHang
left to right direction
skinparam packageStyle rectangle

actor "Staff" as Staff
actor "User" as User
actor "Manager" as Manager

Staff --|> User
Manager --|> User

rectangle "Quản lý đơn hàng" {
  usecase "Tạo đơn đặt hàng" as TaoDon
  usecase "Chọn nhà cung cấp" as ChonNCC
  usecase "Xem danh sách đơn hàng" as XemDS
  usecase "Tìm kiếm đơn hàng" as TimKiem
  usecase "In đơn hàng" as InDon
  usecase "Sửa đơn hàng" as SuaDon
  usecase "Duyệt đơn hàng" as DuyetDon
  usecase "Hủy đơn hàng" as HuyDon
}

User -- TaoDon
User -- XemDS
User -- SuaDon

Manager -- DuyetDon
Manager -- HuyDon

TaoDon .> ChonNCC : <<include>>
TimKiem .> XemDS : <<extend>>
InDon .> XemDS : <<extend>>

note right of SuaDon
  BR-09: Chỉ sửa khi
  đơn đang chờ duyệt
end note
@enduml
```

</details>

---

## 6. UC-04 Kiểm kê kho

![UC-04 Kiểm kê kho](assets/usecase-kiem-ke.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc |
|---|---|---|---|---|
| UC-04.1 | Lập phiếu kiểm kê | User | `<<include>>` UC-04.2 | BR-14 |
| UC-04.2 | Chọn kho | – | | |
| UC-04.3 | Nhập số lượng thực tế | User | | BR-11, BR-12 |
| UC-04.4 | Xem phiếu kiểm kê | User | | |
| UC-04.5 | In phiếu kiểm kê | – | `<<extend>>` UC-04.4 | |
| UC-04.6 | Duyệt phiếu kiểm kê | Manager | `<<include>>` UC-04.7 | BR-03 |
| UC-04.7 | Điều chỉnh tồn kho | – (hệ thống tự thực hiện) | | |
| UC-04.8 | Hủy phiếu kiểm kê | Manager | | BR-04 |

"Nhập số lượng thực tế" là bước nhân viên ghi kết quả đếm hàng thật vào phiếu; hệ thống tự tính chênh lệch.

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC04_KiemKe
left to right direction
skinparam packageStyle rectangle

actor "Staff" as Staff
actor "User" as User
actor "Manager" as Manager

Staff --|> User
Manager --|> User

rectangle "Kiểm kê kho" {
  usecase "Lập phiếu kiểm kê" as LapPhieu
  usecase "Chọn kho" as ChonKho
  usecase "Nhập số lượng thực tế" as NhapSL
  usecase "Xem phiếu kiểm kê" as XemPhieu
  usecase "In phiếu kiểm kê" as InPhieu
  usecase "Duyệt phiếu kiểm kê" as Duyet
  usecase "Điều chỉnh tồn kho" as DieuChinh
  usecase "Hủy phiếu kiểm kê" as Huy
}

User -- LapPhieu
User -- NhapSL
User -- XemPhieu

Manager -- Duyet
Manager -- Huy

LapPhieu .> ChonKho : <<include>>
Duyet .> DieuChinh : <<include>>
InPhieu .> XemPhieu : <<extend>>

note right of NhapSL
  BR-12: Chỉ dùng khi
  phiếu chưa được duyệt
end note
@enduml
```

</details>

---

## 7. UC-05 Thống kê báo cáo

![UC-05 Thống kê báo cáo](assets/usecase-bao-cao.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc |
|---|---|---|---|---|
| UC-05.1 | Xem báo cáo | Manager | Use case cha | BR-13 |
| UC-05.2 | Báo cáo tồn kho | – | Kế thừa UC-05.1 | |
| UC-05.3 | Báo cáo nhập xuất | – | Kế thừa UC-05.1 | |
| UC-05.4 | Báo cáo kiểm kê | – | Kế thừa UC-05.1 | |
| UC-05.5 | Báo cáo hàng sắp hết | – | Kế thừa UC-05.1 | |
| UC-05.6 | Báo cáo đơn hàng | – | Kế thừa UC-05.1 | |
| UC-05.7 | Lọc báo cáo | – | `<<extend>>` UC-05.1 | |
| UC-05.8 | In báo cáo | – | `<<extend>>` UC-05.1 | |
| UC-05.9 | Xuất file báo cáo | – | `<<extend>>` UC-05.1 | |

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC05_BaoCao
left to right direction
skinparam packageStyle rectangle

actor "Manager" as Manager

rectangle "Thống kê báo cáo" {
  usecase "Xem báo cáo" as XemBC
  usecase "Báo cáo tồn kho" as BCTon
  usecase "Báo cáo nhập xuất" as BCNX
  usecase "Báo cáo kiểm kê" as BCKK
  usecase "Báo cáo hàng sắp hết" as BCSapHet
  usecase "Báo cáo đơn hàng" as BCDon
  usecase "Lọc báo cáo" as Loc
  usecase "In báo cáo" as InBC
  usecase "Xuất file báo cáo" as XuatFile
}

Manager -- XemBC

BCTon --|> XemBC
BCNX --|> XemBC
BCKK --|> XemBC
BCSapHet --|> XemBC
BCDon --|> XemBC

Loc .> XemBC : <<extend>>
InBC .> XemBC : <<extend>>
XuatFile .> XemBC : <<extend>>

note bottom of XemBC
  BR-13: Chỉ tính số liệu
  từ phiếu đã duyệt
end note
@enduml
```

</details>

---

## 8. UC-06 Quản lý nhà cung cấp

![UC-06 Quản lý nhà cung cấp](assets/usecase-nha-cung-cap.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc |
|---|---|---|---|---|
| UC-06.1 | Xem danh sách nhà cung cấp | Manager | | |
| UC-06.2 | Tìm kiếm nhà cung cấp | – | `<<extend>>` UC-06.1 | |
| UC-06.3 | Xem lịch sử giao dịch | – | `<<extend>>` UC-06.1 | |
| UC-06.4 | Thêm nhà cung cấp | Manager | | BR-15 |
| UC-06.5 | Sửa nhà cung cấp | Manager | | BR-15 |
| UC-06.6 | Dừng hợp tác | Manager | | BR-16 |

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC06_NhaCungCap
left to right direction
skinparam packageStyle rectangle

actor "Manager" as Manager

rectangle "Quản lý nhà cung cấp" {
  usecase "Xem danh sách nhà cung cấp" as XemDS
  usecase "Tìm kiếm nhà cung cấp" as TimKiem
  usecase "Xem lịch sử giao dịch" as LichSu
  usecase "Thêm nhà cung cấp" as Them
  usecase "Sửa nhà cung cấp" as Sua
  usecase "Dừng hợp tác" as Dung
}

Manager -- XemDS
Manager -- Them
Manager -- Sua
Manager -- Dung

TimKiem .> XemDS : <<extend>>
LichSu .> XemDS : <<extend>>

note right of Dung
  BR-16: Không cho dừng khi còn
  đơn hàng chưa hoàn thành
end note
@enduml
```

</details>

---

## 9. UC-07 Quản lý nhân viên

![UC-07 Quản lý nhân viên](assets/usecase-nhan-vien.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc |
|---|---|---|---|---|
| UC-07.1 | Xem danh sách nhân viên | Manager | | |
| UC-07.2 | Tìm kiếm nhân viên | – | `<<extend>>` UC-07.1 | |
| UC-07.3 | Thêm nhân viên | Manager | | |
| UC-07.4 | Sửa thông tin nhân viên | Manager | | |
| UC-07.5 | Cho nghỉ việc | Manager | | BR-17 |

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC07_NhanVien
left to right direction
skinparam packageStyle rectangle

actor "Manager" as Manager

rectangle "Quản lý nhân viên" {
  usecase "Xem danh sách nhân viên" as XemDS
  usecase "Tìm kiếm nhân viên" as TimKiem
  usecase "Thêm nhân viên" as Them
  usecase "Sửa thông tin nhân viên" as Sua
  usecase "Cho nghỉ việc" as NghiViec
}

Manager -- XemDS
Manager -- Them
Manager -- Sua
Manager -- NghiViec

TimKiem .> XemDS : <<extend>>

note right of NghiViec
  BR-17: Tự động khóa
  tài khoản của nhân viên
end note
@enduml
```

</details>

---

## 10. UC-08 Quản lý hệ thống

![UC-08 Quản lý hệ thống](assets/usecase-he-thong.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc |
|---|---|---|---|---|
| UC-08.1 | Xem danh sách tài khoản | Manager | | |
| UC-08.2 | Tìm kiếm tài khoản | – | `<<extend>>` UC-08.1 | |
| UC-08.3 | Tạo tài khoản | Manager | `<<include>>` UC-08.4 | |
| UC-08.4 | Phân quyền tài khoản | Manager | | BR-19 |
| UC-08.5 | Khóa hoặc mở tài khoản | Manager | | BR-18, BR-19 |
| UC-08.6 | Đặt lại mật khẩu | Manager | | BR-20 |
| UC-08.7 | Cấu hình hệ thống | Manager | | |
| UC-08.8 | Xem nhật ký hoạt động | Manager | | BR-21 |

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC08_HeThong
left to right direction
skinparam packageStyle rectangle

actor "Manager" as Manager

rectangle "Quản lý hệ thống" {
  usecase "Đặt lại mật khẩu" as DatLaiMK
  usecase "Xem danh sách tài khoản" as XemDS
  usecase "Tìm kiếm tài khoản" as TimKiem
  usecase "Tạo tài khoản" as TaoTK
  usecase "Phân quyền tài khoản" as PhanQuyen
  usecase "Khóa hoặc mở tài khoản" as KhoaTK
  usecase "Cấu hình hệ thống" as CauHinh
  usecase "Xem nhật ký hoạt động" as NhatKy
}

Manager -- DatLaiMK
Manager -- XemDS
Manager -- TaoTK
Manager -- PhanQuyen
Manager -- KhoaTK
Manager -- CauHinh
Manager -- NhatKy

TimKiem .> XemDS : <<extend>>
TaoTK .> PhanQuyen : <<include>>
@enduml
```

</details>

---

## 11. UC-09 Quản lý kho

![UC-09 Quản lý kho](assets/usecase-kho.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-09.1 | Xem danh sách kho | Manager | | | GĐ1 |
| UC-09.2 | Thêm kho | Manager | | | GĐ1 |
| UC-09.3 | Sửa thông tin kho | Manager | | | GĐ1 |
| UC-09.4 | Ngừng sử dụng kho | Manager | | BR-22 | GĐ1 |
| UC-09.5 | CRUD vị trí lưu trữ | Manager | | BR-22, BR-23 | GĐ2 |

Vị trí lưu trữ là địa chỉ của từng món hàng trong kho (khu vực – kệ – tầng – ô, ví dụ `A-01-03-05`). UC-09.5 gồm: xem, thêm, sửa, ngừng sử dụng vị trí.

<details>
<summary>Xem mã PlantUML</summary>

```plantuml
@startuml UC09_Kho
left to right direction
skinparam packageStyle rectangle

actor "Manager" as Manager

rectangle "Quản lý kho" {
  usecase "Xem danh sách kho" as XemDS
  usecase "Thêm kho" as Them
  usecase "Sửa thông tin kho" as Sua
  usecase "Ngừng sử dụng kho" as Ngung
  usecase "CRUD vị trí lưu trữ" as ViTri
}

Manager -- XemDS
Manager -- Them
Manager -- Sua
Manager -- Ngung
Manager -- ViTri

note right of Ngung
  BR-22: Còn tồn hàng
  không được ngừng
end note

note right of ViTri
  Vị trí lưu trữ là địa chỉ
  của từng món hàng trong kho
end note
@enduml
```

</details>

---

## 12. Quy tắc nghiệp vụ (Business Rules)

| Mã | Quy tắc | Áp dụng |
|---|---|---|
| BR-01 | Chỉ được sửa phiếu nhập/xuất khi phiếu chưa được duyệt. | UC-01.6 |
| BR-02 | Không được xuất quá số lượng tồn kho. | UC-01.3, UC-01.9 |
| BR-03 | Tồn kho chỉ thay đổi khi phiếu được duyệt; phiếu đã duyệt không được sửa. | UC-01.7, UC-04.6 |
| BR-04 | Chỉ hủy được phiếu chưa duyệt; phiếu đã duyệt mà sai thì lập phiếu điều chỉnh. | UC-01.8, UC-04.8 |
| BR-05 | Mã sản phẩm là duy nhất. | UC-02.4, UC-02.5 |
| BR-06 | Sản phẩm đã có phiếu nhập/xuất không xóa hẳn, chỉ chuyển "Ngừng kinh doanh". | UC-02.6 |
| BR-07 | Sản phẩm còn tồn kho không được ngừng kinh doanh. | UC-02.6 |
| BR-08 | Danh mục còn sản phẩm không được xóa. | UC-02.7 |
| BR-09 | Chỉ được sửa đơn hàng khi đơn đang "Chờ duyệt". | UC-03.6 |
| BR-10 | Đơn hàng đã có phiếu nhập không được hủy. | UC-03.8 |
| BR-11 | Chênh lệch kiểm kê = Số lượng thực tế − Tồn hệ thống, do hệ thống tự tính. | UC-04.3 |
| BR-12 | Chỉ nhập số lượng thực tế khi phiếu kiểm kê chưa được duyệt. | UC-04.3 |
| BR-13 | Báo cáo chỉ tính số liệu từ phiếu đã duyệt. | UC-05.1 |
| BR-14 | Trong thời gian kiểm kê, tạm khóa nhập xuất của kho đang kiểm kê. | UC-04.1 |
| BR-15 | Mã số thuế nhà cung cấp là duy nhất. | UC-06.4, UC-06.5 |
| BR-16 | Nhà cung cấp còn đơn hàng chưa hoàn thành không được dừng hợp tác. | UC-06.6 |
| BR-17 | Cho nghỉ việc thì tự động khóa tài khoản của nhân viên đó. | UC-07.5 |
| BR-18 | Không xóa tài khoản, chỉ khóa. | UC-08.5 |
| BR-19 | Manager không tự khóa hoặc tự hạ quyền chính mình; luôn còn ít nhất một Manager hoạt động. | UC-08.4, UC-08.5 |
| BR-20 | Sau khi đặt lại mật khẩu, người dùng phải đổi mật khẩu ở lần đăng nhập kế tiếp. | UC-08.6 |
| BR-21 | Nhật ký hoạt động chỉ được xem, không sửa hoặc xóa. | UC-08.8 |
| BR-22 | Kho/vị trí còn tồn hàng không được ngừng sử dụng. | UC-09.4, UC-09.5 |
| BR-23 | Mã vị trí là duy nhất trong cùng một kho. | UC-09.5 |

---

## 13. Yêu cầu phi chức năng (NFR)

| Mã | Yêu cầu |
|---|---|
| NFR-01 | Mật khẩu được băm trước khi lưu (không lưu dạng thô). |
| NFR-02 | Kiểm tra quyền ở phía server cho mọi thao tác, không chỉ ẩn nút trên giao diện. |
| NFR-03 | Các thao tác duyệt, hủy, điều chỉnh tồn kho được ghi vào nhật ký hoạt động. |
| NFR-04 | Giao diện dùng được trên máy tính và máy tính bảng. |