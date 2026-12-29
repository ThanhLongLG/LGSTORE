/* Form đơn hàng, phiếu nhập và phiếu điều chỉnh: thêm, bỏ dòng sản phẩm và tính tiền để người dùng xem trước.
   Phiếu điều chỉnh không có đơn giá nên không tính tiền.
   Server luôn kiểm tra và tính lại, không tin số tiền tính ở đây. */
(function () {
  'use strict';

  var form = document.querySelector('[data-order-form]');
  if (!form) return;
  var fillPrice = form.hasAttribute('data-fill-price');
  var list = form.querySelector('[data-lines]');
  var template = form.querySelector('[data-line-template]');
  var totalBox = form.querySelector('[data-total]');

  // Cùng quy tắc với parse_money trong app/formatting.py: "25000" hoặc "25.000"
  function parseMoney(text) {
    text = text.trim();
    return /^([0-9]+|[0-9]{1,3}(\.[0-9]{3})+)$/.test(text) ? Number(text.replace(/\./g, '')) : null;
  }
  function formatMoney(n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ' đ';
  }

  function refresh() {
    var total = 0;
    list.querySelectorAll('[data-line]').forEach(function (line) {
      var option = line.querySelector('[data-product]').selectedOptions[0];
      line.querySelector('[data-unit-label]').textContent = (option && option.dataset.unit) || '';
      if (!totalBox) return;
      var quantity = line.querySelector('[data-quantity]').value.trim();
      var price = parseMoney(line.querySelector('[data-price-input]').value);
      var valid = /^[0-9]+$/.test(quantity) && price !== null;
      var amount = valid ? Number(quantity) * price : 0;
      line.querySelector('[data-amount]').textContent = valid ? formatMoney(amount) : '';
      total += amount;
    });
    if (totalBox) totalBox.textContent = formatMoney(total);
  }

  function addLine() {
    list.appendChild(template.content.cloneNode(true));
    // base.js chỉ đổi giao diện các ô chọn có sẵn lúc mở trang, dòng thêm sau phải tự gọi
    KhoUI.enhanceSelect(list.lastElementChild.querySelector('[data-product]'));
  }

  form.querySelector('[data-add]').addEventListener('click', function () {
    addLine();
    list.lastElementChild.querySelector('.csel__btn').focus();
    refresh();
  });

  list.addEventListener('click', function (e) {
    var button = e.target.closest('[data-remove]');
    if (!button) return;
    button.closest('[data-line]').remove();
    if (!list.querySelector('[data-line]')) addLine();
    refresh();
  });

  list.addEventListener('change', function (e) {
    if (!e.target.matches('[data-product]')) return;
    // Đơn bán điền sẵn giá bán, phiếu nhập theo đơn điền sẵn giá trên đơn, đều sửa lại được.
    // Đơn mua thì không, vì giá nhập khác giá bán
    if (fillPrice) {
      var input = e.target.closest('[data-line]').querySelector('[data-price-input]');
      input.value = e.target.selectedOptions[0].dataset.price || '';
    }
    refresh();
  });

  list.addEventListener('input', refresh);
  refresh();
})();
