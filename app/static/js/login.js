/* login.js · Biểu mẫu đăng nhập: hiện mật khẩu, kiểm tra ô nhập, gửi form lên server. */
(function () {
  'use strict';
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  /* ---------- 1. Ẩn / hiện mật khẩu ---------- */
  $$('[data-pw-toggle]').forEach(function (b) {
    b.addEventListener('click', function () {
      var input = document.getElementById(b.getAttribute('aria-controls')), show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      b.setAttribute('aria-pressed', String(show));
      b.setAttribute('aria-label', show ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
    });
  });

  /* ---------- 2. Kiểm tra ô nhập ---------- */
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  var rules = {
    required: function (i) { return i.value.trim() ? '' : 'Nhập mật khẩu của bạn.'; },
    identity: function (i) {
      var v = i.value.trim();
      if (!v) return 'Nhập mã nhân viên hoặc email.';
      return v.indexOf('@') > -1 && !EMAIL.test(v) ? 'Email chưa đúng, ví dụ: an.nguyen@khoctrl.vn.' : '';
    }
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
    input.addEventListener('blur', function () { if (input.value) check(f); });
    input.addEventListener('input', function () {
      if (f.classList.contains('is-error')) check(f);
      window.dispatchEvent(new CustomEvent('kho:type'));   // cảnh 3D gợn sóng theo phím gõ
    });
  });

  /* ---------- 3. Gửi biểu mẫu ----------
     Kiểm tra ô nhập, chạy tia quét rồi gửi form thật lên server
     (đúng thì server chuyển về trang chủ, sai thì trả lại trang này kèm lỗi).
     Không hiện "Đã xác thực" ở đây vì chỉ server mới biết mật khẩu đúng hay sai. */
  var still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var form = document.querySelector('[data-auth-form="login"]');
  if (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var bad = $$('[data-field]', form).filter(function (f) { return !check(f); });
      if (bad.length) { bad[0].querySelector('input').focus(); return; }

      var btn = form.querySelector('[type="submit"]');
      var gate = document.querySelector('.gate');
      btn.disabled = true;
      window.dispatchEvent(new CustomEvent('kho:scan'));
      if (!still) {
        gate.classList.remove('is-scanning');
        void gate.offsetWidth;
        gate.classList.add('is-scanning');
        btn.classList.add('is-scanning-btn');
        var lbl = btn.querySelector('.login-submit__label');
        if (lbl) lbl.textContent = 'Đang kiểm tra…';
      }
      // form.submit() bỏ qua sự kiện submit nên không lặp lại hàm này
      setTimeout(function () { form.submit(); }, still ? 0 : 420);
    });
  }

  /* ---------- 4. Hiệu ứng nghiêng kính 3D + phản quang gương theo chuột trên .gate ---------- */
  var gateCard = document.querySelector('.gate');
  if (gateCard && !still && matchMedia('(hover: hover) and (pointer: fine)').matches) {
    var tiltRaf = 0, mx = 0, my = 0;
    gateCard.addEventListener('pointerenter', function () {
      gateCard.classList.add('is-hovering');
    });
    gateCard.addEventListener('pointermove', function (e) {
      mx = e.clientX;
      my = e.clientY;
      if (tiltRaf) return;
      tiltRaf = requestAnimationFrame(function () {
        tiltRaf = 0;
        var r = gateCard.getBoundingClientRect();
        var nx = Math.max(-1, Math.min(1, ((mx - r.left) / r.width) * 2 - 1));
        var ny = Math.max(-1, Math.min(1, ((my - r.top) / r.height) * 2 - 1));
        gateCard.style.setProperty('--gx', (mx - r.left).toFixed(0) + 'px');
        gateCard.style.setProperty('--gy', (my - r.top).toFixed(0) + 'px');
        gateCard.style.setProperty('--rx', (-ny * 2.2).toFixed(2) + 'deg');
        gateCard.style.setProperty('--ry', (nx * 2.8).toFixed(2) + 'deg');
      });
    }, { passive: true });
    gateCard.addEventListener('pointerleave', function () {
      gateCard.classList.remove('is-hovering');
      gateCard.style.setProperty('--rx', '0deg');
      gateCard.style.setProperty('--ry', '0deg');
    });
  }

  // Quay lại bằng nút Back: trả trang về trạng thái đầu
  window.addEventListener('pageshow', function (e) { if (e.persisted) location.reload(); });
})();
