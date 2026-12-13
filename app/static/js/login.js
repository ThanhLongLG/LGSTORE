/* login.js · Biểu mẫu đăng nhập: chuyển màn, hiện mật khẩu, kiểm tra ô nhập. */
(function () {
  'use strict';
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var panels = $$('[data-auth-panel]');

  /* ---------- 1. Chuyển giữa Đăng nhập / Đăng ký / Quên mật khẩu ---------- */
  function showView(view, focus) {
    var found = panels.filter(function (p) { return p.dataset.authPanel === view; })[0] || panels[0];
    panels.forEach(function (p) { p.hidden = p !== found; p.classList.toggle('is-entering', focus && p === found); });
    if (focus) found.querySelector('input').focus();
  }
  $$('[data-auth-goto]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      e.preventDefault();
      history.replaceState(null, '', '#' + a.dataset.authGoto);
      showView(a.dataset.authGoto, true);
    });
  });
  showView(location.hash.slice(1), false);

  /* ---------- 2. Ẩn / hiện mật khẩu ---------- */
  $$('[data-pw-toggle]').forEach(function (b) {
    b.addEventListener('click', function () {
      var input = document.getElementById(b.getAttribute('aria-controls')), show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      b.setAttribute('aria-pressed', String(show));
      b.setAttribute('aria-label', show ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
    });
  });

  /* ---------- 3. Độ mạnh mật khẩu ---------- */
  var pw = document.getElementById('reg-password');
  pw.addEventListener('input', function () {
    var v = pw.value, s = 0;
    if (v) s = 1;
    if (v.length >= 8) s = 2;
    if (s === 2 && /\d/.test(v) && /[a-z]/i.test(v)) s = 3;
    if (s === 3 && (v.length >= 12 || (/[A-Z]/.test(v) && /[^a-z0-9]/i.test(v)))) s = 4;
    document.querySelector('[data-pw-meter]').dataset.pwMeter = s;
    document.querySelector('[data-pw-label]').textContent = ['', 'Quá ngắn', 'Cần cả chữ và số', 'Đạt', 'Mạnh'][s];
  });

  /* ---------- 4. Kiểm tra ô nhập ---------- */
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  var rules = {
    required: function (i) { return i.value.trim() ? '' : i.name === 'password' ? 'Nhập mật khẩu của bạn.' : 'Nhập họ và tên của bạn.'; },
    identity: function (i) {
      var v = i.value.trim();
      if (!v) return 'Nhập mã nhân viên hoặc email.';
      return v.indexOf('@') > -1 && !EMAIL.test(v) ? 'Email chưa đúng, ví dụ: an.nguyen@khoctrl.vn.' : '';
    },
    email: function (i) { return EMAIL.test(i.value.trim()) ? '' : 'Nhập email dạng an.nguyen@khoctrl.vn.'; },
    password: function (i) { return i.value.length >= 8 && /\d/.test(i.value) && /[a-z]/i.test(i.value) ? '' : 'Mật khẩu cần ít nhất 8 ký tự, có cả chữ và số.'; },
    confirm: function (i) { return i.value && i.value === pw.value ? '' : 'Hai mật khẩu chưa giống nhau.'; },
    terms: function (i) { return i.checked ? '' : 'Bạn cần đồng ý trước khi đăng ký.'; }
  };
  function check(field) {
    var input = field.querySelector('input'), msg = rules[field.dataset.field](input);
    field.classList.toggle('is-error', !!msg);
    field.classList.toggle('is-ok', !msg);
    field.querySelector('.field__msg').textContent = msg;
    input.setAttribute('aria-invalid', String(!!msg));
    return !msg;
  }
  $$('[data-field]').forEach(function (f) {
    var input = f.querySelector('input');
    input.addEventListener('blur', function () { if (input.type !== 'checkbox' && input.value) check(f); });
    input.addEventListener('input', function () {
      if (f.classList.contains('is-error')) check(f);
      window.dispatchEvent(new CustomEvent('kho:type'));   // cảnh 3D gợn sóng theo phím gõ
    });
  });

  /* ---------- 5. Gửi biểu mẫu ----------
     Đăng nhập: kiểm tra ô nhập, chạy tia quét rồi gửi form thật lên server
     (server trả về trang chủ nếu đúng, hoặc lại trang này kèm thông báo lỗi).
     Đăng ký / Quên mật khẩu: backend chưa có nên chỉ hiện thông báo, không gửi. */
  var still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  $$('[data-auth-form]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var bad = $$('[data-field]', form).filter(function (f) { return !check(f); });
      if (bad.length) { bad[0].querySelector('input').focus(); return; }

      if (form.dataset.authForm === 'login') {
        var btn = form.querySelector('[type="submit"]');
        var gate = document.querySelector('.gate');
        btn.disabled = true;
        window.dispatchEvent(new CustomEvent('kho:scan'));
        if (!still) {
          gate.classList.remove('is-scanning');
          void gate.offsetWidth;
          gate.classList.add('is-scanning');
        }
        // form.submit() bỏ qua sự kiện submit nên không lặp lại hàm này
        setTimeout(function () { form.submit(); }, still ? 0 : 350);
        return;
      }
      var status = form.querySelector('[data-form-status]');
      status.textContent = form.dataset.authForm === 'register'
        ? 'Chức năng đăng ký chưa mở. Liên hệ quản trị kho để được cấp tài khoản.'
        : 'Chức năng đặt lại mật khẩu chưa mở. Liên hệ quản trị kho để được hỗ trợ.';
      status.hidden = false;
    });
  });
  // Quay lại bằng nút Back: trả trang về trạng thái đầu
  window.addEventListener('pageshow', function (e) { if (e.persisted) location.reload(); });
})();
