/* =====================================================================
   login.js — JS tối thiểu cho trang Đăng nhập (login.html).
   CHỈ xử lý giao diện:
   1. Chuyển đổi giữa 3 màn hình: Đăng nhập / Đăng ký / Quên mật khẩu
   2. Ẩn / hiện mật khẩu trên các ô mật khẩu
   3. Chuyển chế độ xem thử giao diện thông báo (Mặc định / Báo lỗi / Thành công)
   KHÔNG gọi API, KHÔNG kiểm tra tài khoản hay xử lý nghiệp vụ.
   ===================================================================== */
(function () {
  'use strict';

  var VALID_VIEWS = { login: true, register: true, forgot: true };

  document.addEventListener('DOMContentLoaded', function () {
    var card = document.querySelector('[data-auth-card]');
    var tabsWrap = document.querySelector('[data-auth-tabs]');
    var panels = document.querySelectorAll('[data-auth-panel]');
    var gotoTriggers = document.querySelectorAll('[data-auth-goto]');
    var pwToggles = document.querySelectorAll('[data-pw-toggle]');
    var previewBtns = document.querySelectorAll('[data-preview-btn]');
    var forms = document.querySelectorAll('[data-auth-form]');

    /* ---------- 1. Chuyển đổi giữa 3 form ---------- */
    function showView(view, moveFocus) {
      if (!VALID_VIEWS[view]) view = 'login';

      panels.forEach(function (panel) {
        var isMatch = panel.getAttribute('data-auth-panel') === view;
        panel.hidden = !isMatch;
        panel.classList.remove('is-entering');
        if (isMatch) {
          void panel.offsetWidth; // kích hoạt lại hiệu ứng xuất hiện nhẹ
          panel.classList.add('is-entering');
        }
      });

      if (tabsWrap) {
        if (view === 'forgot') {
          tabsWrap.hidden = true;
        } else {
          tabsWrap.hidden = false;
          tabsWrap.setAttribute('data-active', view === 'register' ? '1' : '0');
          tabsWrap.querySelectorAll('[data-auth-goto]').forEach(function (btn) {
            var active = btn.getAttribute('data-auth-goto') === view;
            btn.setAttribute('aria-pressed', String(active));
          });
        }
      }

      if (moveFocus) {
        var activePanel = document.querySelector('[data-auth-panel="' + view + '"]');
        var firstInput = activePanel && activePanel.querySelector('input');
        if (firstInput) firstInput.focus();
      }
    }

    gotoTriggers.forEach(function (el) {
      el.addEventListener('click', function (e) {
        e.preventDefault();
        var target = el.getAttribute('data-auth-goto');
        if (history.replaceState) {
          history.replaceState(null, '', '#' + target);
        }
        showView(target, true);
      });
    });

    // Mở đúng màn nếu URL có sẵn hash (#register hoặc #forgot)
    var initialHash = (window.location.hash || '').replace(/^#/, '');
    if (VALID_VIEWS[initialHash] && initialHash !== 'login') {
      showView(initialHash, false);
    }

    /* ---------- 2. Ẩn / hiện mật khẩu ---------- */
    pwToggles.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var inputId = btn.getAttribute('aria-controls');
        var input = inputId ? document.getElementById(inputId) : null;
        if (!input) return;

        var willShow = input.type === 'password';
        input.type = willShow ? 'text' : 'password';
        btn.setAttribute('aria-pressed', String(willShow));
        btn.setAttribute('aria-label', willShow ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
      });
    });

    /* ---------- 3. Chế độ xem thử trạng thái thông báo UI ---------- */
    previewBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var state = btn.getAttribute('data-preview-btn') || 'default';
        if (card) card.setAttribute('data-preview', state);
        previewBtns.forEach(function (b) {
          b.setAttribute('aria-pressed', String(b === btn));
        });
      });
    });

    /* Chặn gửi form thật vì phạm vi chỉ dựng giao diện tĩnh */
    forms.forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
      });
    });
  });
})();
