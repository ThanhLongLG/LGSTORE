/* =====================================================================
   base.js — dùng chung mọi trang.
   1. Đổi giao diện sáng/tối (nạp đồng bộ trong <head> để tránh nháy màu)
   2. Đóng/mở sidebar trên màn hẹp + giữ focus trong ngăn kéo
   3. Chọn dòng đối chiếu trong bảng dữ liệu
   ===================================================================== */
(function () {
  'use strict';

  var KEY = 'ims-theme';
  var root = document.documentElement;
  var darkMQ = window.matchMedia('(prefers-color-scheme: dark)');

  /* ---------- 1. THEME ---------- */
  function getStored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function setStored(value) {
    try { localStorage.setItem(KEY, value); } catch (e) { /* private mode */ }
  }
  function apply(theme) {
    root.setAttribute('data-theme', theme);
  }

  apply(getStored() || (darkMQ.matches ? 'dark' : 'light'));
  root.classList.add('js');

  function syncToggles() {
    var isDark = root.getAttribute('data-theme') === 'dark';
    document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
      btn.setAttribute('aria-pressed', String(isDark));
      btn.setAttribute('aria-label', isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối');
    });
  }

  var reduceMQ = window.matchMedia('(prefers-reduced-motion: reduce)');
  var activeVT = null;
  var snapTimer = 0;

  function commitTheme(theme) {
    apply(theme);
    syncToggles();
    // Báo cho cảnh kho 3D (nếu có) cập nhật bảng màu & vẽ lại ngay trong cùng frame snapshot
    window.dispatchEvent(new CustomEvent('kho:theme', { detail: { theme: theme } }));
  }

  function releaseSnap(delay) {
    clearTimeout(snapTimer);
    snapTimer = setTimeout(function () {
      root.classList.remove('theme-snap');
    }, delay || 24);
  }

  function setTheme(theme, persist) {
    if (persist) setStored(theme);
    if (root.getAttribute('data-theme') === theme) {
      syncToggles();
      return;
    }

    // Nếu đang có View Transition dở dang (bấm liên tiếp nhanh), kết thúc gọn trước khi mở lượt mới
    if (activeVT && activeVT.skipTransition) {
      try { activeVT.skipTransition(); } catch (e) { /* ignore */ }
      activeVT = null;
    }

    // Hỗ trợ View Transition API & người dùng không bật giảm chuyển động -> hoà mờ GPU ~180ms
    if (document.startViewTransition && !reduceMQ.matches && !document.hidden) {
      root.classList.add('theme-snap');
      var committed = false;
      var guard = 0;
      try {
        var vt = document.startViewTransition(function () {
          if (committed) return;
          committed = true;
          clearTimeout(guard);
          commitTheme(theme);
          // Đảm bảo mở khoá transition sau tối đa 260ms kể cả khi compositor trễ
          releaseSnap(260);
        });
        activeVT = vt;
        // Phòng hộ môi trường WebView / màn hình nền không cấp frame compositor trong 90ms
        guard = setTimeout(function () {
          if (committed) return;
          committed = true;
          if (activeVT === vt) activeVT = null;
          try { vt.skipTransition(); } catch (e) { /* ignore */ }
          commitTheme(theme);
          releaseSnap(24);
        }, 90);
        vt.finished.then(function () {
          clearTimeout(guard);
          if (!committed) { committed = true; commitTheme(theme); }
          if (activeVT === vt) activeVT = null;
          releaseSnap(16);
        }, function () {
          clearTimeout(guard);
          if (!committed) { committed = true; commitTheme(theme); }
          if (activeVT === vt) activeVT = null;
          releaseSnap(16);
        });
        return;
      } catch (e) {
        clearTimeout(guard);
      }
    }

    // Fallback tức thì, khóa transition lẻ để không bị bệt xám hay nháy lệch nhịp
    root.classList.add('theme-snap');
    commitTheme(theme);
    void root.offsetHeight;
    releaseSnap(24);
  }

  var onSystemChange = function (e) { if (!getStored()) setTheme(e.matches ? 'dark' : 'light', false); };
  if (darkMQ.addEventListener) darkMQ.addEventListener('change', onSystemChange);
  else if (darkMQ.addListener) darkMQ.addListener(onSystemChange);

  /* ---------- 2. SIDEBAR (ngăn kéo trên màn hẹp) ---------- */
  function initSidebar() {
    var body = document.body;
    var sidebar = document.getElementById('app-sidebar');
    var scrim = document.querySelector('.sidebar-scrim');
    var openBtns = document.querySelectorAll('[data-sidebar-open]');
    var closeEls = document.querySelectorAll('[data-sidebar-close]');
    var mobileMQ = window.matchMedia('(max-width: 767.98px)');
    var lastFocus = null;
    if (!sidebar) return;

    function isOpen() { return body.classList.contains('sidebar-open'); }

    function open() {
      if (!mobileMQ.matches || isOpen()) return;
      lastFocus = document.activeElement;
      body.classList.add('sidebar-open');
      if (scrim) {
        scrim.hidden = false;
        requestAnimationFrame(function () { scrim.classList.add('is-visible'); });
      }
      openBtns.forEach(function (b) { b.setAttribute('aria-expanded', 'true'); });
      var first = sidebar.querySelector('.nav__link.is-active') || sidebar.querySelector('a, button');
      setTimeout(function () { if (first) first.focus(); }, 60);
    }

    function close(restoreFocus) {
      if (!isOpen()) return;
      body.classList.remove('sidebar-open');
      if (scrim) {
        scrim.classList.remove('is-visible');
        setTimeout(function () { if (!isOpen()) scrim.hidden = true; }, 220);
      }
      openBtns.forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
      if (restoreFocus !== false && lastFocus && lastFocus.focus) lastFocus.focus();
    }

    openBtns.forEach(function (b) { b.addEventListener('click', open); });
    closeEls.forEach(function (el) { el.addEventListener('click', function () { close(); }); });

    document.addEventListener('keydown', function (e) {
      if (!isOpen()) return;
      if (e.key === 'Escape') { close(); return; }
      if (e.key !== 'Tab') return;
      var items = sidebar.querySelectorAll('a[href], button:not([disabled])');
      if (!items.length) return;
      var first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    });

    var onMQ = function (e) { if (!e.matches) close(false); };
    if (mobileMQ.addEventListener) mobileMQ.addEventListener('change', onMQ);
    else if (mobileMQ.addListener) mobileMQ.addListener(onMQ);
  }

  /* ---------- 3. BẢNG DỮ LIỆU: chọn dòng để đối chiếu ---------- */
  function initTableSelect() {
    document.querySelectorAll('.table tbody').forEach(function (tbody) {
      tbody.addEventListener('click', function (e) {
        if (e.target.closest('a, button, input, label')) return;
        var row = e.target.closest('tr');
        if (!row) return;
        var active = row.classList.contains('is-selected');
        tbody.querySelectorAll('tr.is-selected').forEach(function (r) {
          r.classList.remove('is-selected');
          r.removeAttribute('aria-selected');
        });
        if (!active) {
          row.classList.add('is-selected');
          row.setAttribute('aria-selected', 'true');
        }
      });
    });
  }

  /* ---------- 4. TOPBAR: tách biên nhẹ khi cuộn trang ---------- */
  function initTopbarScroll() {
    var topbar = document.querySelector('.topbar');
    if (!topbar) return;
    function sync() {
      topbar.classList.toggle('is-scrolled', window.scrollY > 8);
    }
    sync();
    window.addEventListener('scroll', sync, { passive: true });
  }

  document.addEventListener('DOMContentLoaded', function () {
    syncToggles();
    document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        setTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark', true);
      });
    });
    initSidebar();
    initTableSelect();
    initTopbarScroll();
  });
})();
