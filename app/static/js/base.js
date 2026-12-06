/* =====================================================================
   base.js — dùng chung mọi trang.
   Chỉ làm 2 việc: (1) đổi theme sáng/tối, (2) đóng/mở sidebar.
   Nạp đồng bộ trong <head> để áp theme trước khi trang được vẽ.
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

  // Áp ngay lập tức: ưu tiên lựa chọn đã lưu, mặc định theo hệ điều hành.
  apply(getStored() || (darkMQ.matches ? 'dark' : 'light'));
  root.classList.add('js');

  function syncToggles() {
    var isDark = root.getAttribute('data-theme') === 'dark';
    document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
      btn.setAttribute('aria-pressed', String(isDark));
      btn.setAttribute('aria-label', isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối');
    });
  }

  var switchTimer = 0;
  function setTheme(theme, persist) {
    root.classList.add('theme-switching');
    apply(theme);
    if (persist) setStored(theme);
    syncToggles();
    clearTimeout(switchTimer);
    switchTimer = setTimeout(function () { root.classList.remove('theme-switching'); }, 450);
  }

  // Theo dõi thay đổi của hệ điều hành khi người dùng chưa tự chọn.
  var onSystemChange = function (e) { if (!getStored()) setTheme(e.matches ? 'dark' : 'light', false); };
  if (darkMQ.addEventListener) darkMQ.addEventListener('change', onSystemChange);
  else if (darkMQ.addListener) darkMQ.addListener(onSystemChange);

  /* ---------- 2. SIDEBAR (drawer trên điện thoại) ---------- */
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
        setTimeout(function () { if (!isOpen()) scrim.hidden = true; }, 300);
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
      // Giữ focus bên trong drawer khi đang mở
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

  document.addEventListener('DOMContentLoaded', function () {
    syncToggles();
    document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        setTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark', true);
      });
    });
    initSidebar();
  });
})();
