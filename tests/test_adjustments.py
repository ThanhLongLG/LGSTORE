"""Phiếu điều chỉnh: UC-01.11, BR-02, BR-27."""
import re

import pytest

from app.extensions import db
from app.modules.documents.models import StockDocument, StockMovement
from app.modules.products.models import Product
from app.modules.warehouses.models import Stock

NEW_URL = "/documents/new/adjustment"


@pytest.fixture
def ids(make_user, make_category, make_product, make_warehouse, make_stock):
    """Kho đang có 12 nước suối, trà đá chưa từng nhập. Trả về id của từng thứ."""
    drinks = make_category("Đồ uống")
    water, tea = make_product("NUOC01", drinks, name="Nước suối"), make_product("TRA01", drinks, name="Trà đá")
    warehouse = make_warehouse()
    make_stock(water, warehouse, 12)
    return {"user": make_user("lan"), "water": water, "tea": tea, "warehouse": warehouse}


@pytest.fixture
def make_adjustment(app, ids, make_document):
    """Trả về một hàm tạo phiếu điều chỉnh: giảm 2 nước suối vì vỡ."""
    def _make_adjustment(code="DC-0001", **fields):
        document_id = make_document(code, ids["user"], ids["warehouse"], {ids["water"]: (-2, None)}, **fields)
        with app.app_context():
            db.session.get(StockDocument, document_id).lines[0].reason = "Vỡ chai"
            db.session.commit()
        return document_id
    return _make_adjustment


@pytest.fixture
def get_adjustments(app):
    """Trả về một hàm đọc mọi phiếu điều chỉnh thành dict dễ so sánh."""
    def _get_adjustments():
        with app.app_context():
            return [
                {
                    "code": d.code, "status": d.status, "note": d.note, "creator": d.creator.username,
                    "lines": {line.product_id: (line.quantity, line.reason, line.unit_price) for line in d.lines},
                }
                for d in db.session.scalars(
                    db.select(StockDocument).where(StockDocument.type == "adjustment").order_by(StockDocument.id))
            ]
    return _get_adjustments


def adjustment_form(ids, **changes):
    """Form một dòng: giảm 2 nước suối."""
    return {"note": "", "product_id": [ids["water"]], "quantity": ["-2"], "reason": ["Vỡ chai"]} | changes


# ---- Phân quyền ----

def test_tc151_staff_can_only_view_adjustments(staff_client, ids, make_adjustment, get_adjustments):
    """BR-27. Trang GET /documents/new/adjustment được kiểm tra qua ADMIN_PAGES trong test_auth.py."""
    document_id = make_adjustment()
    before = get_adjustments()
    edit_url = f"/documents/{document_id}/edit"

    for url in ["/documents", f"/documents/{document_id}"]:
        page = staff_client.get(url).text
        assert "DC-0001" in page
        assert NEW_URL not in page and edit_url not in page
    assert staff_client.get(edit_url).status_code == 403
    for url in [NEW_URL, edit_url]:
        assert staff_client.post(url, data=adjustment_form(ids, quantity=["-9"])).status_code == 403
    assert get_adjustments() == before


# ---- Lập phiếu ----

def test_tc152_form_shows_current_stock(admin_client, ids):
    assert NEW_URL in admin_client.get("/documents").text

    page = admin_client.get(NEW_URL).text

    assert "Nước suối (NUOC01) – tồn 12" in page
    assert "Trà đá (TRA01) – tồn 0" in page


def test_tc153_create_adjustment(admin_client, app, ids, get_adjustments):
    """BR-27: dương là tăng, âm là giảm. BR-03: lập phiếu chưa đổi tồn. Dấu trừ chép từ Word cũng nhận."""
    response = admin_client.post(NEW_URL, data={
        "note": " Kiểm lại   kệ A ", "product_id": [ids["water"], ids["tea"], ""],
        "quantity": ["− 2", "+4", ""], "reason": ["Vỡ chai", " Nhập  thiếu ", ""],
    })

    [adjustment] = get_adjustments()
    assert re.fullmatch(r"DC-\d{4,}", adjustment.pop("code"))
    assert adjustment == {
        "status": "pending", "note": "Kiểm lại kệ A", "creator": "admin",
        "lines": {ids["water"]: (-2, "Vỡ chai", None), ids["tea"]: (4, "Nhập thiếu", None)},
    }
    assert "flash--success" in admin_client.get(response.location).text
    assert "DC-" in admin_client.get("/activity-logs?action=create_document").text
    with app.app_context():
        assert [s.quantity for s in db.session.scalars(db.select(Stock))] == [12]


@pytest.mark.parametrize("changes, message", [
    ({"product_id": [""]}, "Hãy chọn sản phẩm"),
    ({"product_id": ["999999"]}, "Hãy chọn sản phẩm"),
    ({"quantity": ["0"]}, "số nguyên khác 0"),
    ({"quantity": ["-0"]}, "số nguyên khác 0"),
    ({"quantity": [""]}, "số nguyên khác 0"),
    ({"quantity": ["1.5"]}, "số nguyên khác 0"),
    ({"quantity": ["--5"]}, "số nguyên khác 0"),
    ({"quantity": ["9999999999"]}, "số nguyên khác 0"),
    ({"reason": ["  "]}, "Hãy nhập lý do"),
    ({"reason": ["x" * 256]}, "Lý do tối đa 255 ký tự"),
    ({"product_id": [], "quantity": [], "reason": []}, "Phải có ít nhất một sản phẩm"),
    ({"note": "x" * 501}, "Tối đa 500 ký tự"),
])
def test_tc154_invalid_input_is_rejected(admin_client, ids, get_adjustments, changes, message):
    response = admin_client.post(NEW_URL, data=adjustment_form(ids, **changes))

    assert response.status_code == 400
    assert response.text.count('class="field__msg') == 1       # chỉ báo lỗi đúng chỗ nhập sai
    assert message in response.text
    assert get_adjustments() == []


def test_tc155_duplicate_and_discontinued_products_are_rejected(admin_client, app, ids, get_adjustments):
    """Dòng đúng vẫn giữ nguyên chữ đã nhập để không phải gõ lại."""
    with app.app_context():
        db.session.get(Product, ids["tea"]).status = "discontinued"
        db.session.commit()

    response = admin_client.post(NEW_URL, data={
        "product_id": [ids["water"], ids["water"], ids["tea"]], "quantity": ["-2", "3", "1"],
        "reason": ["Vỡ chai", "Đếm lại", "Tìm thấy"],
    })

    assert response.status_code == 400
    assert "Nước suối đã có ở dòng trên" in response.text and "Trà đá đã ngừng kinh doanh" in response.text
    assert 'value="-2"' in response.text and 'value="Vỡ chai"' in response.text
    assert get_adjustments() == []


# ---- Sửa phiếu ----

def test_tc157_edit_updates_and_adds_lines(admin_client, ids, make_adjustment, get_adjustments):
    """Nước suối đổi số lượng và lý do, thêm trà đá."""
    url = f"/documents/{make_adjustment()}/edit"
    page = admin_client.get(url).text
    assert "Sửa phiếu điều chỉnh DC-0001" in page and 'value="-2"' in page and 'value="Vỡ chai"' in page
    [before] = get_adjustments()

    page = admin_client.post(url, follow_redirects=True, data={
        "note": "Kiểm lại", "product_id": [ids["water"], ids["tea"]], "quantity": ["-3", "4"],
        "reason": ["Vỡ thùng", "Nhập thiếu"],
    }).text

    assert "flash--success" in page
    assert get_adjustments() == [before | {
        "note": "Kiểm lại", "lines": {ids["water"]: (-3, "Vỡ thùng", None), ids["tea"]: (4, "Nhập thiếu", None)},
    }]
    log = admin_client.get("/activity-logs?action=update_document").text
    for text in ["ghi chú: trống → Kiểm lại", "Nước suối: -2 (Vỡ chai) → -3 (Vỡ thùng)",
                 "Trà đá: không có → +4 (Nhập thiếu)"]:
        assert text in log


def test_tc158_edit_removes_missing_lines(admin_client, ids, make_adjustment, get_adjustments):
    """Chọn nhầm sản phẩm: đổi nước suối thành trà đá thì dòng nước suối phải mất."""
    url = f"/documents/{make_adjustment()}/edit"

    admin_client.post(url, data=adjustment_form(ids, product_id=[ids["tea"]], quantity=["1"], reason=["Tìm thấy"]))

    assert get_adjustments()[0]["lines"] == {ids["tea"]: (1, "Tìm thấy", None)}


def test_tc159_unchanged_or_invalid_edit_saves_nothing(admin_client, ids, make_adjustment, get_adjustments):
    url = f"/documents/{make_adjustment()}/edit"
    before = get_adjustments()

    assert "Không có gì thay đổi" in admin_client.post(url, data=adjustment_form(ids), follow_redirects=True).text
    assert admin_client.post(url, data=adjustment_form(ids, reason=[""])).status_code == 400

    assert get_adjustments() == before
    assert "DC-0001" not in admin_client.get("/activity-logs").text


@pytest.mark.parametrize("status", ["approved", "cancelled"])
def test_tc160_only_pending_adjustments_can_be_edited(admin_client, ids, make_adjustment, get_adjustments, status):
    """BR-01"""
    url = f"/documents/{make_adjustment(status=status)}/edit"
    before = get_adjustments()

    for response in [admin_client.get(url, follow_redirects=True),
                     admin_client.post(url, data=adjustment_form(ids, quantity=["-9"]), follow_redirects=True)]:
        assert "không còn chờ duyệt" in response.text
    assert get_adjustments() == before


# ---- Duyệt phiếu ----

@pytest.fixture
def get_stock(app):
    """Trả về một hàm đọc (tồn kho, thẻ kho) từ database."""
    def _get_stock():
        with app.app_context():
            return (
                {s.product_id: s.quantity for s in db.session.scalars(db.select(Stock))},
                [(m.product_id, m.type, m.quantity, m.balance_after)
                 for m in db.session.scalars(db.select(StockMovement).order_by(StockMovement.product_id))],
            )
    return _get_stock


def test_tc161_approve_adjustment_changes_stock(admin_client, ids, get_adjustments, get_stock):
    """BR-03, BR-26. Nước suối giảm vừa hết kho vẫn được, trà đá chưa từng nhập thì bắt đầu từ 0."""
    water, tea = ids["water"], ids["tea"]
    created = admin_client.post(NEW_URL, data={
        "product_id": [water, tea], "quantity": ["-12", "4"], "reason": ["Hết hạn", "Nhập thiếu"],
    })
    assert get_stock() == ({water: 12}, [])

    page = admin_client.post(f"{created.location}/approve", follow_redirects=True).text

    assert "flash--success" in page
    assert [adjustment["status"] for adjustment in get_adjustments()] == ["approved"]
    assert get_stock() == ({water: 0, tea: 4}, [(water, "adjustment", -12, 0), (tea, "adjustment", 4, 4)])


def test_tc162_adjustment_cannot_make_stock_negative(admin_client, ids, get_adjustments, get_stock):
    """BR-02: một dòng giảm quá tồn thì cả phiếu không được duyệt."""
    created = admin_client.post(NEW_URL, data={
        "product_id": [ids["tea"], ids["water"]], "quantity": ["4", "-13"], "reason": ["Nhập thiếu", "Vỡ chai"],
    })

    page = admin_client.post(f"{created.location}/approve", follow_redirects=True).text

    assert "Nước suối chỉ còn 12 hộp" in page
    assert [adjustment["status"] for adjustment in get_adjustments()] == ["pending"]
    assert get_stock() == ({ids["water"]: 12}, [])


# ---- Xem phiếu ----

def test_tc156_detail_shows_signed_quantity_and_reason(staff_client, make_adjustment):
    page = staff_client.get(f"/documents/{make_adjustment()}").text

    assert "Phiếu điều chỉnh DC-0001" in page
    assert "-2 hộp" in page and "Vỡ chai" in page
    assert "Tổng tiền" not in page          # phiếu điều chỉnh không có đơn giá
