# Sơ đồ Use Case – Hệ thống quản lý kho

## 0. Quy ước mã định danh

| Tiền tố | Ý nghĩa | Ví dụ |
|---|---|---|
| `UC-xx` | Use case nhóm (sơ đồ tổng quát) | UC-01 Quản lý nhập xuất kho |
| `UC-xx.y` | Use case chi tiết (sơ đồ phân rã) | UC-01.1 Lập phiếu nhập kho |
| `BR-xx` | Quy tắc nghiệp vụ | BR-01 Chỉ sửa phiếu khi chưa duyệt |
| `NFR-xx` | Yêu cầu phi chức năng | NFR-01 Mật khẩu được băm |
| `TC-xx` | Test case | TC-01 Sửa phiếu đã duyệt bị từ chối |
| `GĐ1/2/3` | Giai đoạn, theo `PROJECT_OVERVIEW.md` | GĐ1 = bản lõi (MVP), GĐ2 = kết nối web bán hàng, GĐ3 = mở rộng |

Mã phải nhất quán giữa tài liệu, code và test để truy vết được: **UC → BR → bảng/hàm → TC**.
Trong code, ghi mã trong comment, ví dụ: `# BR-01: Chỉ sửa phiếu khi chưa duyệt`.

---

## 1. Tác nhân (Actors)

| Actor | Vai trò trong code (`role`) | Mô tả |
|---|---|---|
| **User** | – | Tác nhân trừu tượng (cha), chứa các chức năng dùng chung. |
| **Staff** (Nhân viên kho) | `staff` | Kế thừa User. Thực hiện các nghiệp vụ kho hằng ngày. |
| **Manager** (Quản lý kho) | `admin` | Kế thừa User. Có toàn bộ quyền của User, thêm các chức năng quản lý và quản trị hệ thống. |

- Tài khoản không tự đăng ký: admin thêm nhân viên là tạo luôn tài khoản (UC-07.3).
- Không có quên mật khẩu qua email: admin đặt lại mật khẩu (UC-08.5).
- GĐ1 không có bảng nhân viên riêng: mỗi nhân viên là một dòng trong bảng `users`.
- Tài khoản admin đầu tiên tạo bằng lệnh `flask auth create-admin`.

---

## 2. Sơ đồ use case tổng quát

![Sơ đồ use case tổng quát](assets/usecase-tong-quat.png)

| Mã | Use case | Actor | Mô tả ngắn | GĐ |
|---|---|---|---|---|
| UC-01 | Quản lý nhập xuất kho | User | Lập, xem, sửa, duyệt, hủy phiếu nhập/xuất/điều chỉnh; xem lịch sử biến động kho. | GĐ1 (chuyển kho: GĐ3) |
| UC-02 | Quản lý sản phẩm | User | Xem, tìm kiếm sản phẩm; thêm, sửa, xóa sản phẩm và danh mục. | GĐ1 |
| UC-03 | Quản lý đơn hàng | User | Đơn mua (gửi nhà cung cấp) và đơn bán (tạo tay); duyệt, hủy đơn. | GĐ1 (đơn bán từ web: GĐ2) |
| UC-04 | Kiểm kê kho | User | Lập phiếu kiểm kê, nhập số lượng thực tế, điều chỉnh tồn kho. | GĐ3 |
| UC-05 | Thống kê báo cáo | Manager | Xem, lọc báo cáo (chỉ đọc dữ liệu). | GĐ1 (in, xuất file, báo cáo kiểm kê: GĐ3) |
| UC-06 | Quản lý nhà cung cấp | Manager | Thêm, sửa, tìm kiếm; dừng hợp tác; xem lịch sử giao dịch. | GĐ1 |
| UC-07 | Quản lý nhân viên | Manager | Hồ sơ nhân viên: thêm (tạo luôn tài khoản), sửa thông tin, tìm kiếm, cho nghỉ việc. | GĐ1 |
| UC-08 | Quản lý hệ thống | Manager | Đăng nhập và quyền: phân quyền, khóa/mở tài khoản, đặt lại mật khẩu; nhật ký hoạt động. | GĐ1 (cấu hình: GĐ3) |
| UC-09 | Quản lý kho | Manager | Thông tin kho; nhiều kho và vị trí lưu trữ. | GĐ1 (một kho), GĐ3 (nhiều kho, vị trí) |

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

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-01.1 | Lập phiếu nhập kho | User | `<<include>>` UC-01.2 | BR-30 | GĐ1 |
| UC-01.2 | Chọn nhà cung cấp | – | | | GĐ1 |
| UC-01.3 | Lập phiếu xuất kho | User | | BR-02, BR-24 | GĐ1 |
| UC-01.4 | Xem phiếu | User | | | GĐ1 |
| UC-01.5 | In phiếu | – | `<<extend>>` UC-01.4 | | GĐ1 |
| UC-01.6 | Sửa phiếu | User | | BR-01, BR-27, BR-30 | GĐ1 |
| UC-01.7 | Duyệt phiếu | Manager | | BR-03, BR-10, BR-26, BR-30 | GĐ1 |
| UC-01.8 | Hủy phiếu | Manager | | BR-04 | GĐ1 |
| UC-01.9 | Chuyển kho | Manager | `<<include>>` UC-01.3 | BR-02 | GĐ3 |
| UC-01.10 | Xem lịch sử biến động kho | User | | BR-26 | GĐ1 |
| UC-01.11 | Lập phiếu điều chỉnh | Manager | | BR-02, BR-27 | GĐ1 |

- GĐ1 có 3 loại phiếu: **nhập**, **xuất** (theo đơn bán) và **điều chỉnh**. Tất cả đi chung luồng sửa → duyệt → hủy (UC-01.6 đến UC-01.8). Xuất trả nhà cung cấp và xuất hủy thuộc GĐ3 (trả hàng).
- Phiếu nhập chọn đơn mua đã duyệt (nếu có); khi đó nhà cung cấp lấy theo đơn và số lượng nhập được cộng dồn vào đơn để tính trạng thái "Đã nhận một phần" / "Hoàn thành". Không theo đơn mua thì chọn nhà cung cấp trực tiếp (UC-01.2).
- Phiếu điều chỉnh dùng để sửa sai sau khi phiếu đã duyệt (BR-04), hoặc ghi nhận hàng hỏng, mất. Mỗi dòng ghi số lượng tăng (+) hoặc giảm (−) kèm lý do. Chỉ Manager được lập và sửa (BR-27). Từ GĐ3, khi duyệt phiếu kiểm kê (UC-04.6), hệ thống tự điều chỉnh tồn (UC-04.7) bằng một phiếu điều chỉnh.
- Xem lịch sử biến động kho (thẻ kho): xem mọi lần nhập, xuất, điều chỉnh của từng sản phẩm. Khác với nhật ký hoạt động (UC-08.7) là nhật ký thao tác của người dùng.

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
  usecase "Xem lịch sử biến động kho" as LichSu
  usecase "Chuyển kho" as ChuyenKho
  usecase "Hủy phiếu" as HuyPhieu
  usecase "Duyệt phiếu" as DuyetPhieu
  usecase "Lập phiếu điều chỉnh" as LapDC
}

User -- SuaPhieu
User -- LapNhap
User -- XemPhieu
User -- LapXuat
User -- LichSu

Manager -- ChuyenKho
Manager -- HuyPhieu
Manager -- DuyetPhieu
Manager -- LapDC

LapNhap .> ChonNCC : <<include>>
ChuyenKho .> LapXuat : <<include>>
InPhieu .> XemPhieu : <<extend>>

note right of SuaPhieu
  BR-01: Chỉ sửa khi phiếu
  chưa được duyệt
end note

note right of LapDC
  BR-27: Chỉ Manager lập và sửa;
  mỗi dòng bắt buộc ghi lý do
end note
@enduml
```

</details>

---

## 4. UC-02 Quản lý sản phẩm

![UC-02 Quản lý sản phẩm](assets/usecase-san-pham.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-02.1 | Xem danh sách sản phẩm | User | | | GĐ1 |
| UC-02.2 | Tìm kiếm sản phẩm | User | | | GĐ1 |
| UC-02.3 | Xem chi tiết sản phẩm | User | | | GĐ1 |
| UC-02.4 | Thêm sản phẩm | Manager | | BR-05 | GĐ1 |
| UC-02.5 | Sửa sản phẩm | Manager | `<<include>>` UC-02.2 | BR-05 | GĐ1 |
| UC-02.6 | Xóa sản phẩm | Manager | `<<include>>` UC-02.2 | BR-06, BR-07, BR-28 | GĐ1 |
| UC-02.7 | Quản lý danh mục sản phẩm | Manager | | BR-08 | GĐ1 |

"Ngừng kinh doanh" là tạm dừng, không phải xóa: Manager mở bán lại được khi cửa hàng nhập lại hàng cũ hoặc lỡ bấm nhầm (BR-28).

GĐ1 không lưu hạn sử dụng. Hạn sử dụng gắn với từng lô hàng nên được quản lý theo lô ở GĐ3.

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

Có hai loại đơn:

| Loại | Mục đích | Trạng thái |
|---|---|---|
| **Đơn mua** | Đặt hàng từ nhà cung cấp. Hàng về thì lập phiếu nhập kho (UC-01.1) theo đơn. | `Chờ duyệt → Đã duyệt → Đã nhận một phần → Hoàn thành`, hoặc `Đã hủy` |
| **Đơn bán** | Đơn của khách cần xuất kho. GĐ1 tạo tay; GĐ2 nhận tự động từ web bán hàng qua API. Duyệt xong thì lập phiếu xuất kho (UC-01.3) theo đơn. | `Chờ duyệt → Đã duyệt → Đã xuất kho`, hoặc `Đã hủy` |

![UC-03 Quản lý đơn hàng](assets/usecase-don-hang.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-03.1 | Tạo đơn mua | User | `<<include>>` UC-03.2 | | GĐ1 |
| UC-03.2 | Chọn nhà cung cấp | – | | | GĐ1 |
| UC-03.3 | Tạo đơn bán | User | | BR-25 | GĐ1 |
| UC-03.4 | Xem danh sách đơn hàng | User | | | GĐ1 |
| UC-03.5 | Tìm kiếm đơn hàng | – | `<<extend>>` UC-03.4 | | GĐ1 |
| UC-03.6 | In đơn hàng | – | `<<extend>>` UC-03.4 | | GĐ1 |
| UC-03.7 | Sửa đơn hàng | User | | BR-09 | GĐ1 |
| UC-03.8 | Duyệt đơn hàng | Manager | | | GĐ1 |
| UC-03.9 | Hủy đơn hàng | Manager | | BR-10 | GĐ1 |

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
  usecase "Tạo đơn mua" as TaoMua
  usecase "Chọn nhà cung cấp" as ChonNCC
  usecase "Tạo đơn bán" as TaoBan
  usecase "Xem danh sách đơn hàng" as XemDS
  usecase "Tìm kiếm đơn hàng" as TimKiem
  usecase "In đơn hàng" as InDon
  usecase "Sửa đơn hàng" as SuaDon
  usecase "Duyệt đơn hàng" as DuyetDon
  usecase "Hủy đơn hàng" as HuyDon
}

User -- TaoMua
User -- TaoBan
User -- XemDS
User -- SuaDon

Manager -- DuyetDon
Manager -- HuyDon

TaoMua .> ChonNCC : <<include>>
TimKiem .> XemDS : <<extend>>
InDon .> XemDS : <<extend>>

note right of SuaDon
  BR-09: Chỉ sửa khi
  đơn đang chờ duyệt
end note

note right of TaoBan
  BR-25: Chỉ lưu tên, SĐT,
  địa chỉ giao trên đơn
end note
@enduml
```

</details>

---

## 6. UC-04 Kiểm kê kho (GĐ3)

![UC-04 Kiểm kê kho](assets/usecase-kiem-ke.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-04.1 | Lập phiếu kiểm kê | User | `<<include>>` UC-04.2 | BR-14 | GĐ3 |
| UC-04.2 | Chọn kho | – | | | GĐ3 |
| UC-04.3 | Nhập số lượng thực tế | User | | BR-11, BR-12 | GĐ3 |
| UC-04.4 | Xem phiếu kiểm kê | User | | | GĐ3 |
| UC-04.5 | In phiếu kiểm kê | – | `<<extend>>` UC-04.4 | | GĐ3 |
| UC-04.6 | Duyệt phiếu kiểm kê | Manager | `<<include>>` UC-04.7 | BR-03, BR-26 | GĐ3 |
| UC-04.7 | Điều chỉnh tồn kho | – (hệ thống tự thực hiện) | | | GĐ3 |
| UC-04.8 | Hủy phiếu kiểm kê | Manager | | BR-04 | GĐ3 |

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

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-05.1 | Xem báo cáo | Manager | Use case cha | BR-13 | GĐ1 |
| UC-05.2 | Báo cáo tồn kho | – | Kế thừa UC-05.1 | | GĐ1 |
| UC-05.3 | Báo cáo nhập xuất | – | Kế thừa UC-05.1 | | GĐ1 |
| UC-05.4 | Báo cáo kiểm kê | – | Kế thừa UC-05.1 | | GĐ3 |
| UC-05.5 | Báo cáo hàng sắp hết | – | Kế thừa UC-05.1 | | GĐ1 |
| UC-05.6 | Báo cáo đơn hàng | – | Kế thừa UC-05.1 | | GĐ1 |
| UC-05.7 | Lọc báo cáo | – | `<<extend>>` UC-05.1 | | GĐ1 |
| UC-05.8 | In báo cáo | – | `<<extend>>` UC-05.1 | | GĐ3 |
| UC-05.9 | Xuất file báo cáo | – | `<<extend>>` UC-05.1 | | GĐ3 |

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

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-06.1 | Xem danh sách nhà cung cấp | Manager | | | GĐ1 |
| UC-06.2 | Tìm kiếm nhà cung cấp | – | `<<extend>>` UC-06.1 | | GĐ1 |
| UC-06.3 | Xem lịch sử giao dịch | – | `<<extend>>` UC-06.1 | | GĐ1 |
| UC-06.4 | Thêm nhà cung cấp | Manager | | BR-15 | GĐ1 |
| UC-06.5 | Sửa nhà cung cấp | Manager | | BR-15 | GĐ1 |
| UC-06.6 | Dừng hợp tác | Manager | | BR-16, BR-29 | GĐ1 |

"Dừng hợp tác" là tạm dừng, không phải xóa: Manager mở hợp tác lại được (BR-29). Mã số thuế không được trùng (BR-15), nên không thể tạo mới chính công ty đó.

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

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-07.1 | Xem danh sách nhân viên | Manager | | | GĐ1 |
| UC-07.2 | Tìm kiếm nhân viên | – | `<<extend>>` UC-07.1 | | GĐ1 |
| UC-07.3 | Thêm nhân viên | Manager | `<<include>>` UC-08.3 | BR-20 | GĐ1 |
| UC-07.4 | Sửa thông tin nhân viên | Manager | | | GĐ1 |
| UC-07.5 | Cho nghỉ việc | Manager | | BR-17, BR-19 | GĐ1 |

UC-07 lo **hồ sơ nhân viên**; UC-08 lo **đăng nhập và quyền**. Hai nhóm cùng thao tác trên bảng `users`:
- Thêm nhân viên tạo luôn tài khoản: nhập username, email, họ tên, mật khẩu ban đầu và chọn vai trò (UC-08.3).
- Cho nghỉ việc: ghi ngày nghỉ (`resigned_at`) và đặt `is_active_account = False`. Khác với khóa tạm thời (UC-08.4): tài khoản bị khóa mở lại được, tài khoản đã nghỉ việc thì không (BR-17).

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
  usecase "Phân quyền tài khoản" as PhanQuyen
}

Manager -- XemDS
Manager -- Them
Manager -- Sua
Manager -- NghiViec

TimKiem .> XemDS : <<extend>>
Them .> PhanQuyen : <<include>>

note right of Them
  Thêm nhân viên
  tạo luôn tài khoản
end note

note right of NghiViec
  BR-17: Ghi resigned_at, khóa
  tài khoản; không mở lại được
end note
@enduml
```

</details>

---

## 10. UC-08 Quản lý hệ thống

![UC-08 Quản lý hệ thống](assets/usecase-he-thong.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-08.1 | Xem danh sách tài khoản | Manager | | | GĐ1 |
| UC-08.2 | Tìm kiếm tài khoản | – | `<<extend>>` UC-08.1 | | GĐ1 |
| UC-08.3 | Phân quyền tài khoản | Manager | | BR-19 | GĐ1 |
| UC-08.4 | Khóa hoặc mở tài khoản | Manager | | BR-17, BR-18, BR-19 | GĐ1 |
| UC-08.5 | Đặt lại mật khẩu | Manager | | BR-20 | GĐ1 |
| UC-08.6 | Cấu hình hệ thống | Manager | | | GĐ3 |
| UC-08.7 | Xem nhật ký hoạt động | Manager | | BR-21 | GĐ1 |

UC-08 không có "Tạo tài khoản": tài khoản được tạo khi thêm nhân viên (UC-07.3). GĐ1 chỉ có 2 vai trò cố định (`admin`, `staff`); phân quyền chi tiết thuộc GĐ3.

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
  usecase "Phân quyền tài khoản" as PhanQuyen
  usecase "Khóa hoặc mở tài khoản" as KhoaTK
  usecase "Cấu hình hệ thống" as CauHinh
  usecase "Xem nhật ký hoạt động" as NhatKy
}

Manager -- DatLaiMK
Manager -- XemDS
Manager -- PhanQuyen
Manager -- KhoaTK
Manager -- CauHinh
Manager -- NhatKy

TimKiem .> XemDS : <<extend>>

note right of KhoaTK
  BR-19: Không tự khóa mình;
  luôn còn ít nhất một admin
end note
@enduml
```

</details>

---

## 11. UC-09 Quản lý kho

![UC-09 Quản lý kho](assets/usecase-kho.png)

| Mã | Use case | Actor | Quan hệ | Quy tắc | GĐ |
|---|---|---|---|---|---|
| UC-09.1 | Xem danh sách kho | Manager | | | GĐ1 |
| UC-09.2 | Thêm kho | Manager | | | GĐ3 |
| UC-09.3 | Sửa thông tin kho | Manager | | | GĐ1 |
| UC-09.4 | Ngừng sử dụng kho | Manager | | BR-22 | GĐ3 |
| UC-09.5 | CRUD vị trí lưu trữ | Manager | | BR-22, BR-23 | GĐ3 |

GĐ1 chỉ có **một kho** (tạo sẵn khi khởi tạo hệ thống), nên chỉ xem và sửa thông tin kho. Vị trí lưu trữ là địa chỉ của từng món hàng trong kho (khu vực – kệ – tầng – ô, ví dụ `A-01-03-05`); UC-09.5 gồm xem, thêm, sửa, ngừng sử dụng vị trí.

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

| Mã | Quy tắc | Áp dụng | GĐ |
|---|---|---|---|
| BR-01 | Chỉ được sửa phiếu (nhập, xuất, điều chỉnh) khi phiếu chưa được duyệt. | UC-01.6 | GĐ1 |
| BR-02 | Không được xuất quá số lượng tồn kho; phiếu điều chỉnh giảm cũng không làm tồn âm. | UC-01.3, UC-01.9, UC-01.11 | GĐ1 |
| BR-03 | Tồn kho chỉ thay đổi khi phiếu được duyệt; phiếu đã duyệt không được sửa. | UC-01.7, UC-04.6 | GĐ1 |
| BR-04 | Chỉ hủy được phiếu chưa duyệt; phiếu đã duyệt mà sai thì lập phiếu điều chỉnh (UC-01.11). | UC-01.8, UC-04.8 | GĐ1 |
| BR-05 | Mã sản phẩm là duy nhất. | UC-02.4, UC-02.5 | GĐ1 |
| BR-06 | Sản phẩm đã có phiếu nhập/xuất không xóa hẳn, chỉ chuyển "Ngừng kinh doanh". | UC-02.6 | GĐ1 |
| BR-07 | Sản phẩm còn tồn kho không được ngừng kinh doanh. | UC-02.6 | GĐ1 |
| BR-08 | Danh mục còn sản phẩm không được xóa. | UC-02.7 | GĐ1 |
| BR-09 | Chỉ được sửa đơn hàng khi đơn đang "Chờ duyệt". | UC-03.7 | GĐ1 |
| BR-10 | Đơn mua đã có phiếu nhập, đơn bán đã xuất kho thì không được hủy. Còn phiếu chờ duyệt theo đơn thì cũng không được hủy, và báo rõ mã phiếu (ví dụ "còn phiếu PX-005 chờ duyệt"). Khi duyệt phiếu theo đơn, hệ thống kiểm tra lại trong cùng transaction rằng đơn vẫn còn hiệu lực. | UC-03.9, UC-01.7 | GĐ1 |
| BR-11 | Chênh lệch kiểm kê = Số lượng thực tế − Tồn hệ thống, do hệ thống tự tính. | UC-04.3 | GĐ3 |
| BR-12 | Chỉ nhập số lượng thực tế khi phiếu kiểm kê chưa được duyệt. | UC-04.3 | GĐ3 |
| BR-13 | Báo cáo chỉ tính số liệu từ phiếu đã duyệt. | UC-05.1 | GĐ1 |
| BR-14 | Trong thời gian kiểm kê, tạm khóa nhập xuất của kho đang kiểm kê. | UC-04.1 | GĐ3 |
| BR-15 | Mã số thuế nhà cung cấp là duy nhất. | UC-06.4, UC-06.5 | GĐ1 |
| BR-16 | Nhà cung cấp còn đơn hàng chưa hoàn thành không được dừng hợp tác. | UC-06.6 | GĐ1 |
| BR-17 | Cho nghỉ việc = ghi `resigned_at` và đặt `is_active_account = False`; không xóa dữ liệu. Tài khoản đã nghỉ việc không được mở lại. | UC-07.5, UC-08.4 | GĐ1 |
| BR-18 | Không xóa tài khoản, chỉ khóa (`is_active_account = False`). | UC-07.5, UC-08.4 | GĐ1 |
| BR-19 | Admin không tự khóa, tự cho nghỉ việc hoặc tự hạ quyền chính mình; luôn còn ít nhất một admin hoạt động. | UC-07.5, UC-08.3, UC-08.4 | GĐ1 |
| BR-20 | Mật khẩu do admin đặt (khi thêm nhân viên hoặc đặt lại mật khẩu) thì người dùng phải đổi ở lần đăng nhập kế tiếp. | UC-07.3, UC-08.5 | GĐ1 |
| BR-21 | Nhật ký hoạt động chỉ được xem, không sửa hoặc xóa. | UC-08.7 | GĐ1 |
| BR-22 | Kho/vị trí còn tồn hàng không được ngừng sử dụng. | UC-09.4, UC-09.5 | GĐ3 |
| BR-23 | Mã vị trí là duy nhất trong cùng một kho. | UC-09.5 | GĐ3 |
| BR-24 | Phiếu xuất bán lập theo đơn bán đã duyệt và xuất đủ số lượng trên đơn; mỗi đơn chỉ có một phiếu xuất được duyệt. Phiếu xuất chuyển kho (GĐ3) lập từ UC-01.9. | UC-01.3 | GĐ1 |
| BR-25 | Đơn bán chỉ lưu tên, số điện thoại, địa chỉ giao của người nhận; không quản lý khách hàng. | UC-03.3 | GĐ1 |
| BR-26 | Khi phiếu được duyệt, hệ thống ghi stock movement; lịch sử biến động chỉ được xem, không sửa hoặc xóa. | UC-01.7, UC-01.10, UC-04.6 | GĐ1 |
| BR-27 | Chỉ Manager được lập và sửa phiếu điều chỉnh. Mỗi dòng bắt buộc ghi lý do; số lượng khác 0 (dương là tăng, âm là giảm). | UC-01.6, UC-01.11 | GĐ1 |
| BR-28 | Sản phẩm "Ngừng kinh doanh" được Manager mở bán lại; giữ nguyên mã và lịch sử, không tạo sản phẩm mới. | UC-02.6 | GĐ1 |
| BR-29 | Nhà cung cấp đã dừng hợp tác được Manager mở hợp tác lại; giữ nguyên thông tin và lịch sử. | UC-06.6 | GĐ1 |
| BR-30 | Phiếu nhập theo đơn mua chỉ gồm sản phẩm có trên đơn, và không nhập quá số lượng còn thiếu. Hàng giao dư hoặc ngoài đơn thì lập phiếu nhập riêng, không theo đơn. | UC-01.1, UC-01.6, UC-01.7 | GĐ1 |

---

## 13. Yêu cầu phi chức năng (NFR)

| Mã | Yêu cầu |
|---|---|
| NFR-01 | Mật khẩu được trộn `PASSWORD_PEPPER` rồi băm (scrypt); không lưu dạng thô. |
| NFR-02 | Kiểm tra quyền ở phía server cho mọi thao tác, không chỉ ẩn nút trên giao diện. |
| NFR-03 | Các thao tác duyệt, hủy, điều chỉnh tồn kho được ghi vào nhật ký hoạt động. |
| NFR-04 | Giao diện dùng được trên máy tính và máy tính bảng. |
| NFR-05 | Cập nhật tồn kho và ghi stock movement trong cùng một transaction; khóa dòng tồn kho (`SELECT ... FOR UPDATE`) khi duyệt mọi loại phiếu, để tồn không bị âm và `balance_after` không bị sai khi hai phiếu được duyệt cùng lúc. |
| NFR-06 | Mọi form POST có CSRF token. |
| NFR-07 | Giá tiền dùng kiểu `Numeric(12, 2)`, không dùng `Float`. |
| NFR-08 | Mọi trang có header bảo mật (chặn nhúng khung, chặn script lạ); cookie đăng nhập không gửi kèm form POST từ trang web khác. |