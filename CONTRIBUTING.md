## Quy ước Git

Dự án dùng chuẩn **Conventional Commits** để lịch sử commit rõ ràng, dễ review và dễ truy vết.

### Cấu trúc commit message

```
<type>(<scope>): <mô tả ngắn>

<body: giải thích vì sao, nếu cần>

<footer: issue liên quan, breaking change>
```

Ví dụ:

```
feat(auth): add login endpoint with JWT
fix(user): handle empty email on registration
docs(readme): add setup instructions
```

### Các type

| Type | Dùng khi |
|---|---|
| `feat` | Thêm tính năng mới |
| `fix` | Sửa lỗi |
| `docs` | Chỉ sửa tài liệu |
| `style` | Sửa format, không đổi logic |
| `refactor` | Viết lại code, không đổi hành vi |
| `test` | Thêm hoặc sửa test |
| `chore` | Việc lặt vặt: cấu hình, cập nhật dependency |
| `ci` | Sửa file CI |
| `build` | Docker, build, requirements |
| `perf` | Cải thiện hiệu năng |

`scope` là tùy chọn, thường là tên module trong `app/modules/` (ví dụ `auth`, `user`).

### Quy tắc viết commit

- Dòng đầu tối đa khoảng 72 ký tự.
- Dùng thể mệnh lệnh: `add`, `fix`, `update` (không dùng `added`, `fixing`).
- Viết thường chữ cái đầu, không có dấu chấm cuối.
- Dòng đầu mô tả **làm gì**, phần body giải thích **vì sao**.
- Mỗi commit chỉ làm một việc.
- Không commit code đang lỗi. Kiểm tra `git status` và `git diff` trước khi commit.
- Không commit `.env`, `.venv/`, `instance/`.

### Quy ước nhánh

```
main                      # code ổn định
feature/<tên-tính-năng>   # ví dụ: feature/auth-login
fix/<tên-lỗi>             # ví dụ: fix/user-email-validation
```

Làm việc trên nhánh riêng, hoàn thành thì mở Pull Request vào `main`.

### Kiểm tra tự động (CI)

Mỗi Pull Request được GitHub Actions kiểm tra (`.github/workflows/tests.yml`). Check `test` phải xanh thì mới merge được.

| Bước bị đỏ | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| `flask db upgrade` | File migration bị lỗi | Chạy lại migration trên một database trống để tìm lỗi |
| `flask db check` | Sửa model mà chưa tạo migration | `flask db migrate -m "..."`, rồi commit file mới trong `migrations/versions/` |
| `pytest` | Có test không qua | Chạy lại đúng test đó trên máy, ví dụ `pytest -k tc13` |
