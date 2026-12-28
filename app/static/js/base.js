/* =====================================================================
   base.js — dùng chung mọi trang KHO.CTRL.
   1. Đổi giao diện sáng/tối + khôi phục trạng thái thu gọn sidebar đồng bộ trong <head>
   2. Đóng/mở sidebar trên màn hẹp & thu gọn rail trên Desktop (phím [)
   3. Viên thuốc trượt mượt cho mọi thanh Segmented Control (.seg)
   4. Đồng hồ vận hành trực tiếp + Trung tâm thông báo khẩn
   5. Command Palette toàn cục (Ctrl+K / ⌘K / /) hỗ trợ tìm tiếng Việt không dấu
   6. Hệ Toast vận đơn & tiện ích sao chép mã nhanh (window.KhoUI)
   7. Ô chọn tùy biến thay <select> gốc (thuộc tính data-csel)
   8. Nút in trang (thuộc tính data-print), dùng kèm css/print.css
   ===================================================================== */
(function () {
  'use strict';

  var KEY = 'ims-theme';
  var SIDEBAR_KEY = 'ims-sidebar-collapsed';
  var root = document.documentElement;
  var darkMQ = window.matchMedia('(prefers-color-scheme: dark)');

  function getStored(k) {
    try { return localStorage.getItem(k); } catch (e) { return null; }
  }
  function setStored(k, value) {
    try { localStorage.setItem(k, value); } catch (e) { /* private mode */ }
  }

  /* ---------- 1. THEME & SIDEBAR STATE (đồng bộ trước first paint) ---------- */
  function apply(theme) {
    root.setAttribute('data-theme', theme);
  }

  apply(getStored(KEY) || (darkMQ.matches ? 'dark' : 'light'));
  if (getStored(SIDEBAR_KEY) === '1') {
    root.classList.add('sidebar-collapsed');
  }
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
    window.dispatchEvent(new CustomEvent('kho:theme', { detail: { theme: theme } }));
  }

  function releaseSnap(delay) {
    clearTimeout(snapTimer);
    snapTimer = setTimeout(function () {
      root.classList.remove('theme-snap');
    }, delay || 24);
  }

  function setTheme(theme, persist) {
    if (persist) setStored(KEY, theme);
    if (root.getAttribute('data-theme') === theme) {
      syncToggles();
      return;
    }

    if (activeVT && activeVT.skipTransition) {
      try { activeVT.skipTransition(); } catch (e) { /* ignore */ }
      activeVT = null;
    }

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
          releaseSnap(260);
        });
        activeVT = vt;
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

    root.classList.add('theme-snap');
    commitTheme(theme);
    void root.offsetHeight;
    releaseSnap(24);
  }

  function toggleTheme() {
    setTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark', true);
  }

  var onSystemChange = function (e) { if (!getStored(KEY)) setTheme(e.matches ? 'dark' : 'light', false); };
  if (darkMQ.addEventListener) darkMQ.addEventListener('change', onSystemChange);
  else if (darkMQ.addListener) darkMQ.addListener(onSystemChange);

  /* ---------- 2. TIỆN ÍCH DÙNG CHUNG (window.KhoUI) ---------- */
  function normalizeVN(str) {
    return String(str || '')
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/đ/g, 'd')
      .trim();
  }

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function toast(message, tone) {
    var stack = document.getElementById('toast-stack');
    if (!stack || !message) return;
    var item = document.createElement('div');
    item.className = 'toast' + (tone ? ' toast--' + tone : '');
    item.setAttribute('role', 'status');
    item.textContent = message;
    stack.appendChild(item);

    setTimeout(function () {
      item.classList.add('is-leaving');
      setTimeout(function () {
        if (item.parentNode) item.parentNode.removeChild(item);
      }, 170);
    }, 2700);
  }

  function copyText(text, label) {
    var val = String(text || '').trim();
    if (!val) return Promise.resolve(false);
    var msg = label ? 'Đã chép ' + label + ': ' + val : 'Đã chép: ' + val;

    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(val).then(function () {
        toast(msg, 'ok');
        return true;
      }, function () {
        return fallbackCopy(val, msg);
      });
    }
    return Promise.resolve(fallbackCopy(val, msg));
  }

  function fallbackCopy(val, msg) {
    try {
      var ta = document.createElement('textarea');
      ta.value = val;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      toast(msg, 'ok');
      return true;
    } catch (e) {
      return false;
    }
  }

  function isEditableTarget(el) {
    if (!el) return false;
    var tag = el.tagName;
    return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable;
  }

  /* ---------- 3. SIDEBAR (Mobile Drawer + Desktop Collapse Rail) ---------- */
  function toggleDesktopSidebar() {
    var collapsed = root.classList.toggle('sidebar-collapsed');
    setStored(SIDEBAR_KEY, collapsed ? '1' : '0');
    document.querySelectorAll('[data-sidebar-collapse]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(collapsed));
    });
    window.dispatchEvent(new Event('resize'));
  }

  function initSidebar() {
    var body = document.body;
    var sidebar = document.getElementById('app-sidebar');
    var scrim = document.querySelector('.sidebar-scrim');
    var openBtns = document.querySelectorAll('[data-sidebar-open]');
    var closeEls = document.querySelectorAll('[data-sidebar-close]');
    var collapseBtns = document.querySelectorAll('[data-sidebar-collapse]');
    var mobileMQ = window.matchMedia('(max-width: 767.98px)');
    var desktopMQ = window.matchMedia('(min-width: 1024px)');
    var lastFocus = null;
    if (!sidebar) return;

    var initCollapsed = root.classList.contains('sidebar-collapsed');
    collapseBtns.forEach(function (b) {
      b.setAttribute('aria-pressed', String(initCollapsed));
      b.addEventListener('click', toggleDesktopSidebar);
    });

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
      if (e.key === '[' && !e.ctrlKey && !e.metaKey && !e.altKey && desktopMQ.matches && !isEditableTarget(e.target)) {
        e.preventDefault();
        toggleDesktopSidebar();
        return;
      }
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

  /* ---------- 4. VIÊN THUỐC TRƯỢT MƯỢT CHO SEGMENTED CONTROLS ---------- */
  function updateSegPill(seg) {
    var active = seg.querySelector('.seg__btn[aria-pressed="true"], .seg__btn[aria-selected="true"]');
    if (!active || !active.offsetWidth) {
      seg.classList.remove('has-pill');
      return;
    }
    seg.style.setProperty('--seg-x', active.offsetLeft + 'px');
    seg.style.setProperty('--seg-w', active.offsetWidth + 'px');
    seg.classList.add('has-pill');
  }

  function syncSegPills() {
    document.querySelectorAll('.seg').forEach(updateSegPill);
  }

  function initSegPills() {
    document.querySelectorAll('.seg').forEach(function (seg) {
      updateSegPill(seg);
      new MutationObserver(function () { updateSegPill(seg); }).observe(seg, {
        subtree: true,
        attributes: true,
        attributeFilter: ['aria-pressed', 'aria-selected']
      });
      if ('ResizeObserver' in window) {
        new ResizeObserver(function () { updateSegPill(seg); }).observe(seg);
      }
    });
  }

  /* ---------- 5. ĐỒNG HỒ VẬN HÀNH & THÔNG BÁO TOPBAR ---------- */
  function initClock() {
    var box = document.querySelector('[data-clock-text]');
    if (!box) return;
    var days = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
    function pad(n) { return n < 10 ? '0' + n : String(n); }
    function tick() {
      var d = new Date();
      box.textContent = days[d.getDay()] + ' · ' + pad(d.getDate()) + '.' + pad(d.getMonth() + 1) + '.' + d.getFullYear() + ' · ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
    }
    tick();
    setInterval(tick, 20000);
  }

  function initNotifications() {
    var wrap = document.querySelector('[data-notif-wrap]');
    if (!wrap) return;
    var btn = wrap.querySelector('[data-notif-toggle]');
    var pop = wrap.querySelector('.notif-pop');
    var dot = wrap.querySelector('[data-notif-dot]');
    var markBtn = wrap.querySelector('[data-notif-mark-read]');
    if (!btn || !pop) return;

    function close() {
      if (pop.hidden) return;
      pop.hidden = true;
      btn.setAttribute('aria-expanded', 'false');
    }

    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var nextOpen = pop.hidden;
      pop.hidden = !nextOpen;
      btn.setAttribute('aria-expanded', String(nextOpen));
    });

    if (markBtn) {
      markBtn.addEventListener('click', function () {
        if (dot) dot.hidden = true;
        close();
        toast('Đã đánh dấu toàn bộ cảnh báo ca trực là đã xem.', 'ok');
      });
    }

    wrap.querySelectorAll('[data-notif-goto]').forEach(function (link) {
      link.addEventListener('click', function (e) {
        var target = document.getElementById('todo-h');
        if (target) {
          e.preventDefault();
          close();
          window.dispatchEvent(new CustomEvent('kho:goto-alert', { detail: { tab: link.dataset.notifGoto } }));
        }
      });
    });

    wrap.querySelectorAll('[data-notif-zone]').forEach(function (link) {
      link.addEventListener('click', function (e) {
        var target = document.getElementById('racks-h');
        if (target) {
          e.preventDefault();
          close();
          window.dispatchEvent(new CustomEvent('kho:filter-zone', { detail: { zone: link.dataset.notifZone, scroll: true } }));
        }
      });
    });

    document.addEventListener('click', function (e) {
      if (!pop.hidden && !wrap.contains(e.target)) close();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !pop.hidden) {
        close();
        btn.focus();
      }
    });
  }

  /* ---------- 6. COMMAND PALETTE TOÀN CỤC (Ctrl+K / ⌘K / /) ---------- */
  var extraCmdProviders = [];

  function initCommandPalette() {
    var modal = document.getElementById('cmdk');
    if (!modal) return;
    var input = document.getElementById('cmdk-input');
    var listEl = document.getElementById('cmdk-list');
    var openBtns = document.querySelectorAll('[data-cmdk-open]');
    var closeBtns = modal.querySelectorAll('[data-cmdk-close]');
    var lastFocus = null;
    var items = [];
    var filtered = [];
    var activeIdx = 0;

    function buildItems() {
      var out = [];

      out.push({
        group: 'Thao tác nhanh',
        icon: root.getAttribute('data-theme') === 'dark' ? 'sun' : 'moon',
        title: root.getAttribute('data-theme') === 'dark' ? 'Chuyển sang giao diện Sáng' : 'Chuyển sang giao diện Tối',
        sub: 'Đồng bộ toàn bộ thẻ, biểu đồ và sơ đồ kho',
        tag: 'Theme',
        keywords: 'theme dark light sang toi giao dien mau',
        run: function () { toggleTheme(); }
      });

      if (window.matchMedia('(min-width: 1024px)').matches && document.getElementById('app-sidebar')) {
        var isCol = root.classList.contains('sidebar-collapsed');
        out.push({
          group: 'Thao tác nhanh',
          icon: 'sidebar',
          title: isCol ? 'Mở rộng thanh điều hướng trái' : 'Thu gọn thanh điều hướng trái',
          sub: 'Tối ưu chiều ngang bảng dữ liệu và biểu đồ',
          tag: 'Phím [',
          keywords: 'sidebar thanh ben thu gon mo rong',
          run: function () { toggleDesktopSidebar(); }
        });
      }

      extraCmdProviders.forEach(function (fn) {
        try {
          var more = fn() || [];
          more.forEach(function (it) { out.push(it); });
        } catch (e) { /* ignore provider error */ }
      });

      document.querySelectorAll('.sidebar .nav__link').forEach(function (a) {
        var labelEl = a.querySelector('.nav__text');
        var codeEl = a.querySelector('.nav__code');
        var useEl = a.querySelector('use');
        var label = labelEl ? labelEl.textContent.trim() : a.textContent.trim();
        var code = codeEl ? codeEl.textContent.trim() : '';
        var iconId = useEl ? (useEl.getAttribute('href') || '#i-grid').replace('#i-', '') : 'grid';
        var href = a.getAttribute('href') || '/';
        out.push({
          group: 'Điều hướng phân hệ',
          icon: iconId,
          title: label,
          sub: 'Mở trang phân hệ ' + href,
          tag: code ? '§' + code : href,
          keywords: label + ' ' + href + ' ' + code,
          run: function () { window.location.href = href; }
        });
      });

      return out;
    }

    function renderList() {
      var q = normalizeVN(input.value);
      filtered = items.filter(function (it) {
        if (!q) return true;
        var hay = normalizeVN(it.title + ' ' + (it.sub || '') + ' ' + (it.tag || '') + ' ' + (it.keywords || ''));
        return q.split(/\s+/).every(function (tok) { return hay.indexOf(tok) > -1; });
      });

      // Trang nào có ô tìm ?q= (data-nav-search ở sidebar) thì cho tìm thẳng từ khóa trong trang đó
      if (q) {
        var raw = input.value.trim();
        document.querySelectorAll('.sidebar .nav__link[data-nav-search]').forEach(function (a) {
          var label = a.querySelector('.nav__text').textContent.trim();
          filtered.push({
            group: 'Tìm trong dữ liệu',
            icon: 'search',
            title: 'Tìm “' + raw + '” trong ' + label,
            run: function () { window.location.href = a.getAttribute('href') + '?q=' + encodeURIComponent(raw); }
          });
        });
      }

      if (activeIdx >= filtered.length) activeIdx = 0;

      if (!filtered.length) {
        listEl.innerHTML = '<p class="cmdk__empty">Không tìm thấy SKU, mã phiếu hoặc thao tác khớp từ khóa.</p>';
        return;
      }

      var html = '';
      var currentGroup = '';
      filtered.forEach(function (it, idx) {
        if (it.group !== currentGroup) {
          currentGroup = it.group;
          html += '<p class="cmdk__group">' + escapeHtml(currentGroup) + '</p>';
        }
        html +=
          '<button class="cmdk__item' + (idx === activeIdx ? ' is-active' : '') + '" type="button" role="option" aria-selected="' + (idx === activeIdx) + '" data-cmdk-idx="' + idx + '">' +
            '<span class="cmdk__item-icon"><svg class="icon icon--sm" aria-hidden="true"><use href="#i-' + escapeHtml(it.icon || 'grid') + '"/></svg></span>' +
            '<span class="cmdk__item-main">' +
              '<span class="cmdk__item-title">' + escapeHtml(it.title) + '</span>' +
              (it.sub ? '<span class="cmdk__item-sub">' + escapeHtml(it.sub) + '</span>' : '') +
            '</span>' +
            (it.tag ? '<span class="cmdk__item-tag">' + escapeHtml(it.tag) + '</span>' : '') +
          '</button>';
      });
      listEl.innerHTML = html;

      var activeBtn = listEl.querySelector('.cmdk__item.is-active');
      if (activeBtn && activeBtn.scrollIntoView) {
        activeBtn.scrollIntoView({ block: 'nearest' });
      }
    }

    function open(prefill) {
      if (!modal.hidden) return;
      lastFocus = document.activeElement;
      items = buildItems();
      activeIdx = 0;
      input.value = typeof prefill === 'string' ? prefill : '';
      modal.hidden = false;
      renderList();
      requestAnimationFrame(function () { input.focus(); });
    }

    function close(restore) {
      if (modal.hidden) return;
      modal.hidden = true;
      if (restore !== false && lastFocus && lastFocus.focus) lastFocus.focus();
    }

    function runIndex(idx) {
      var picked = filtered[idx];
      if (!picked) return;
      close(false);
      picked.run();
    }

    openBtns.forEach(function (b) { b.addEventListener('click', function () { open(''); }); });
    closeBtns.forEach(function (b) { b.addEventListener('click', function () { close(true); }); });

    modal.addEventListener('click', function (e) {
      if (e.target === modal) { close(true); return; }
      var btn = e.target.closest('[data-cmdk-idx]');
      if (btn) runIndex(+btn.dataset.cmdkIdx);
    });

    input.addEventListener('input', function () {
      activeIdx = 0;
      renderList();
    });

    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        if (filtered.length) { activeIdx = (activeIdx + 1) % filtered.length; renderList(); }
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (filtered.length) { activeIdx = (activeIdx - 1 + filtered.length) % filtered.length; renderList(); }
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (filtered.length) runIndex(activeIdx);
      } else if (e.key === 'Escape') {
        e.preventDefault();
        close(true);
      }
    });

    document.addEventListener('keydown', function (e) {
      var isCmdK = (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k';
      var isSlash = e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !isEditableTarget(e.target);
      if (isCmdK || isSlash) {
        e.preventDefault();
        if (modal.hidden) open('');
        else close(true);
      }
    });

    window.KhoUI.openCommandPalette = open;
  }

  /* ---------- 7. BẢNG DỮ LIỆU & TOPBAR SCROLL ---------- */
  function initTableSelect() {
    document.querySelectorAll('.table tbody').forEach(function (tbody) {
      if (tbody.closest('[data-moves]')) return; // trang Tổng quan xử lý chọn dòng kèm mở Drawer chi tiết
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

  function initTopbarScroll() {
    var topbar = document.querySelector('.topbar');
    if (!topbar) return;
    function sync() {
      topbar.classList.toggle('is-scrolled', window.scrollY > 8);
    }
    sync();
    window.addEventListener('scroll', sync, { passive: true });
  }

  /* ---------- 8. LIQUID GLASS: khúc xạ ánh sáng theo chuột & gợn nước khi nhấn ---------- */
  function initLiquidGlass() {
    if (reduceMQ.matches) return;

    // Ánh sáng mặt kính trượt êm theo vị trí con trỏ trên thẻ (.card, .kpi, .rack, .tile)
    if (window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
      var activeSurface = null;
      var raf = 0, lx = 0, ly = 0;

      document.addEventListener('pointermove', function (e) {
        var card = e.target.closest && e.target.closest('.kpi, .rack, .tile, .card, .gate');
        if (!card) return;
        activeSurface = card;
        lx = e.clientX;
        ly = e.clientY;
        if (!raf) {
          raf = requestAnimationFrame(function () {
            raf = 0;
            if (!activeSurface) return;
            var rect = activeSurface.getBoundingClientRect();
            activeSurface.style.setProperty('--gx', (lx - rect.left).toFixed(0) + 'px');
            activeSurface.style.setProperty('--gy', (ly - rect.top).toFixed(0) + 'px');
          });
        }
      }, { passive: true });
    }

    // Gợn sóng nước mảnh khi click trên các nút viên thuốc (.btn)
    document.addEventListener('pointerdown', function (e) {
      var btn = e.target.closest && e.target.closest('.btn');
      if (!btn) return;
      var rect = btn.getBoundingClientRect();
      var size = Math.max(rect.width, rect.height) * 1.15;
      var wave = document.createElement('span');
      wave.className = 'liquid-ripple';
      wave.style.width = wave.style.height = size.toFixed(0) + 'px';
      wave.style.left = (e.clientX - rect.left).toFixed(1) + 'px';
      wave.style.top = (e.clientY - rect.top).toFixed(1) + 'px';
      var host = btn.querySelector('.login-submit__sheen') || btn;
      host.appendChild(wave);
      setTimeout(function () {
        if (wave.parentNode) wave.parentNode.removeChild(wave);
      }, 480);
    }, { passive: true });
  }

  /* ---------- 9. Ô CHỌN TÙY BIẾN ---------- */
  /* Ô chọn tùy biến thay cho <select> gốc: danh sách xổ xuống của <select> do hệ điều hành vẽ
     nên không có hiệu ứng, không theo giao diện và có thể tràn khỏi drawer.
     <select> gốc vẫn được giữ (ẩn) để form.xxx.value và sự kiện 'change' chạy như cũ. */
  var cselSeq = 0;
  function enhanceSelect(sel) {
    if (!sel || sel.dataset.enhanced) return;
    sel.dataset.enhanced = '1';
    var uid = 'csel-' + (++cselSeq);
    var opts = Array.prototype.slice.call(sel.options);
    var isMono = sel.classList.contains('mono');
    var label = sel.id ? document.querySelector('label[for="' + sel.id + '"]') : null;

    var ariaLabel = label ? null : sel.getAttribute('aria-label');

    var wrap = document.createElement('div');
    wrap.className = 'csel';
    var iconSvg = function (id, cls) {
      return '<svg class="icon icon--sm ' + cls + '" aria-hidden="true"><use href="#' + id + '"/></svg>';
    };
    wrap.innerHTML =
      '<button class="csel__btn' + (isMono ? ' mono' : '') + '" type="button" id="' + uid + '-btn"' +
        ' aria-haspopup="listbox" aria-expanded="false" aria-controls="' + uid + '-list">' +
        '<span class="csel__lead" data-csel-lead></span>' +
        '<span class="csel__value" data-csel-value></span>' +
        iconSvg('i-down', 'csel__chev') +
      '</button>' +
      '<ul class="csel__list" id="' + uid + '-list" role="listbox" tabindex="-1" hidden>' +
        opts.map(function (o, i) {
          return '<li class="csel__opt' + (isMono ? ' mono' : '') + '" id="' + uid + '-opt-' + i + '" role="option" data-idx="' + i + '" aria-selected="false">' +
            (o.dataset.icon ? iconSvg(o.dataset.icon, 'csel__opt-icon') : '') +
            '<span class="csel__opt-text">' + escapeHtml(o.textContent) + '</span>' +
            iconSvg('i-check', 'csel__check') +
          '</li>';
        }).join('') +
      '</ul>';

    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(sel);
    sel.hidden = true;
    sel.tabIndex = -1;
    sel.setAttribute('aria-hidden', 'true');

    var btn = wrap.querySelector('.csel__btn');
    var list = wrap.querySelector('.csel__list');
    var valueEl = wrap.querySelector('[data-csel-value]');
    var leadEl = wrap.querySelector('[data-csel-lead]');
    var items = Array.prototype.slice.call(list.children);
    var active = -1;
    var closeTimer = null;

    if (label) {
      if (!label.id) label.id = uid + '-label';
      label.htmlFor = btn.id;
      list.setAttribute('aria-labelledby', label.id);
      btn.setAttribute('aria-labelledby', label.id + ' ' + btn.id);
    } else if (ariaLabel) {
      list.setAttribute('aria-label', ariaLabel);
    }

    function render() {
      var idx = sel.selectedIndex;
      var o = opts[idx];
      valueEl.textContent = o ? o.textContent : '';
      // Không có <label> thì trình đọc màn hình đọc aria-label của <select> kèm mục đang chọn
      if (ariaLabel) btn.setAttribute('aria-label', ariaLabel + ': ' + valueEl.textContent);
      leadEl.innerHTML = o && o.dataset.icon ? iconSvg(o.dataset.icon, '') : '';
      leadEl.hidden = !(o && o.dataset.icon);
      items.forEach(function (li, i) { li.setAttribute('aria-selected', String(i === idx)); });
    }

    function setActive(i) {
      if (!items.length) return;
      active = (i + items.length) % items.length;
      items.forEach(function (li, j) { li.classList.toggle('is-active', j === active); });
      btn.setAttribute('aria-activedescendant', items[active].id);
      var li = items[active];
      if (li.offsetTop < list.scrollTop) list.scrollTop = li.offsetTop - 6;
      else if (li.offsetTop + li.offsetHeight > list.scrollTop + list.clientHeight) {
        list.scrollTop = li.offsetTop + li.offsetHeight - list.clientHeight + 6;
      }
    }

    function isOpen() { return btn.getAttribute('aria-expanded') === 'true'; }

    function open() {
      if (isOpen()) return;
      clearTimeout(closeTimer);
      list.hidden = false;
      // Lật danh sách lên trên nếu bên dưới (trong vùng cuộn của drawer) không đủ chỗ
      var scroller = wrap.closest('.drawer__body') || document.documentElement;
      var sr = scroller.getBoundingClientRect();
      var br = btn.getBoundingClientRect();
      var need = list.offsetHeight + 8;
      var below = Math.min(sr.bottom, window.innerHeight) - br.bottom;
      var above = br.top - Math.max(sr.top, 0);
      wrap.classList.toggle('csel--up', below < need && above > below);
      btn.setAttribute('aria-expanded', 'true');
      wrap.classList.add('is-open');
      void list.offsetWidth;
      list.classList.add('is-open');
      setActive(Math.max(sel.selectedIndex, 0));
      document.addEventListener('pointerdown', onOutside, true);
    }

    function close() {
      if (!isOpen()) return;
      btn.setAttribute('aria-expanded', 'false');
      btn.removeAttribute('aria-activedescendant');
      wrap.classList.remove('is-open');
      list.classList.remove('is-open');
      document.removeEventListener('pointerdown', onOutside, true);
      closeTimer = setTimeout(function () { if (!isOpen()) list.hidden = true; }, reduceMQ.matches ? 0 : 160);
    }

    function choose(i) {
      if (i < 0 || i >= opts.length) return;
      var changed = sel.selectedIndex !== i;
      sel.selectedIndex = i;
      render();
      close();
      btn.focus();
      if (changed) sel.dispatchEvent(new Event('change', { bubbles: true }));
    }

    function onOutside(e) {
      if (!document.body.contains(wrap)) {
        document.removeEventListener('pointerdown', onOutside, true);
        return;
      }
      if (!wrap.contains(e.target)) close();
    }

    btn.addEventListener('click', function () { isOpen() ? close() : open(); });

    btn.addEventListener('keydown', function (e) {
      var k = e.key;
      if (!isOpen()) {
        if (k === 'ArrowDown' || k === 'ArrowUp' || k === 'Enter' || k === ' ') {
          e.preventDefault();
          open();
        }
        return;
      }
      if (k === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
      else if (k === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
      else if (k === 'Home') { e.preventDefault(); setActive(0); }
      else if (k === 'End') { e.preventDefault(); setActive(items.length - 1); }
      else if (k === 'Enter' || k === ' ') { e.preventDefault(); choose(active); }
      else if (k === 'Escape') {
        // Chỉ đóng danh sách, không đóng cả drawer
        e.preventDefault();
        e.stopPropagation();
        close();
      } else if (k === 'Tab') close();
      else if (k.length === 1) {
        var q = normalizeVN(k);
        for (var n = 1; n <= items.length; n++) {
          var j = (active + n) % items.length;
          if (normalizeVN(opts[j].textContent).charAt(0) === q) { setActive(j); break; }
        }
      }
    });

    items.forEach(function (li, i) {
      li.addEventListener('pointermove', function () { if (active !== i) setActive(i); });
      li.addEventListener('click', function () { choose(i); });
    });

    sel.addEventListener('change', render);
    render();
  }

  window.KhoUI = {
    toast: toast,
    copyText: copyText,
    normalizeVN: normalizeVN,
    escapeHtml: escapeHtml,
    enhanceSelect: enhanceSelect,
    syncSegPills: syncSegPills,
    registerCommands: function (providerFn) {
      if (typeof providerFn === 'function') extraCmdProviders.push(providerFn);
    }
  };

  document.addEventListener('DOMContentLoaded', function () {
    syncToggles();
    document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
      btn.addEventListener('click', toggleTheme);
    });
    initSidebar();
    initSegPills();
    initClock();
    initNotifications();
    initCommandPalette();
    initTableSelect();
    initTopbarScroll();
    initLiquidGlass();
    // Thẻ <select data-csel> có sẵn trong trang; phần tạo sau bằng JS thì tự gọi KhoUI.enhanceSelect
    document.querySelectorAll('select[data-csel]').forEach(enhanceSelect);
    document.querySelectorAll('[data-print]').forEach(function (btn) {
      btn.addEventListener('click', function () { window.print(); });
    });
  });
})();
