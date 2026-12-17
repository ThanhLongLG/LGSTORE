/* =====================================================================
   index.js · Trang tổng quan KHO.CTRL
   1. Drill-down thẻ KPI, điều hướng cảnh báo & đồng bộ sự kiện toàn cục
   2. Sơ đồ kệ tương tác + Tooltip công suất trực tiếp theo từng khu
   3. Bảng giao dịch: lọc đa chiều (Khu + Loại + Từ khóa không dấu),
      chip bộ lọc, sắp xếp cột, mật độ dòng Gọn/Thoáng & xuất CSV chuẩn UTF-8
   4. Ngăn kéo trượt Waybill Inspector (Xem chi tiết phiếu, xử lý cảnh báo,
      ghi phiếu biến động nhanh thêm trực tiếp vào bảng)
   5. Biểu đồ SVG đa chế độ (Đường vùng Spline / Cột đôi) + bật/tắt chuỗi
   6. Đăng ký dữ liệu kho động vào Command Palette (Ctrl+K)
   ===================================================================== */
(function () {
  'use strict';

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var fmt = new Intl.NumberFormat('vi-VN');
  var reduceMQ = window.matchMedia('(prefers-reduced-motion: reduce)');
  var ui = window.KhoUI || {
    toast: function () {},
    copyText: function () {},
    normalizeVN: function (s) { return String(s || '').toLowerCase(); },
    escapeHtml: function (s) { return String(s || ''); }
  };

  var dashEl = $('.dash');
  var whCode = (dashEl && dashEl.dataset.whCode) || 'WH-01';

  function flashCard(card) {
    if (!card || reduceMQ.matches) return;
    card.classList.remove('is-flash');
    void card.offsetWidth;
    card.classList.add('is-flash');
  }

  function scrollToCard(card) {
    if (!card) return;
    card.scrollIntoView({ behavior: reduceMQ.matches ? 'auto' : 'smooth', block: 'nearest' });
    flashCard(card);
  }

  /* ---------- 2. BẢNG GIAO DỊCH, SƠ ĐỒ KỆ, BỘ LỌC & XUẤT CSV (§04 + §05) ---------- */
  var movesSec = $('[data-moves]');
  var tbody = $('[data-moves-tbody]', movesSec);
  var tableEl = $('[data-moves-table]', movesSec);
  var racksWrap = $('.racks');
  var racksStage = $('[data-racks-stage]');
  var rackTip = $('[data-rack-tip]');
  var zoneNote = $('[data-zone-note]');
  var zoneClearBtn = $('[data-zone-clear]');
  var defaultZoneNote = zoneNote ? zoneNote.textContent : '';

  var MV_META = {
    in:  { label: 'Nhập', icon: 'in', refPrefix: 'PO-' },
    out: { label: 'Xuất', icon: 'out', refPrefix: 'SO-' },
    adj: { label: 'Điều chỉnh', icon: 'adjust', refPrefix: 'KK-' }
  };

  var filterState = {
    zone: null,
    type: 'all',
    query: '',
    sortKey: 'order',
    sortDir: 'desc'
  };

  function getRows() {
    return tbody ? $$('tr', tbody) : [];
  }

  function countZoneMoves(zoneCode) {
    var c = 0;
    getRows().forEach(function (r) { if (r.dataset.zone === zoneCode) c++; });
    return c;
  }

  function applyMovesFilter() {
    if (!movesSec || !tbody) return;
    var rows = getRows();
    var rackBtns = $$('.rack');
    var typeBtns = $$('button[data-type]', movesSec);
    var searchInput = $('[data-moves-search]', movesSec);
    var searchClear = $('[data-moves-search-clear]', movesSec);
    var chipsBox = $('[data-moves-chips]', movesSec);
    var countEl = $('[data-moves-count]', movesSec);
    var emptyEl = $('[data-moves-empty]', movesSec);
    var zoneTitleEl = $('[data-moves-zone]', movesSec);

    var qNorm = ui.normalizeVN(filterState.query);
    var shown = 0, inZone = 0;
    var info = defaultZoneNote;

    rows.forEach(function (r) {
      var matchZone = !filterState.zone || r.dataset.zone === filterState.zone;
      if (matchZone) inZone++;
      var matchType = filterState.type === 'all' || r.dataset.type === filterState.type;
      var matchQuery = true;
      if (qNorm) {
        var hay = ui.normalizeVN(
          (r.dataset.product || '') + ' ' +
          (r.dataset.sku || '') + ' ' +
          (r.dataset.code || '') + ' ' +
          (r.dataset.ref || '') + ' ' +
          (r.dataset.loc || '')
        );
        matchQuery = qNorm.split(/\s+/).every(function (tok) { return hay.indexOf(tok) > -1; });
      }
      var ok = matchZone && matchType && matchQuery;
      r.hidden = !ok;
      if (ok) shown++;
    });

    rackBtns.forEach(function (b) {
      var on = b.dataset.zone === filterState.zone;
      b.setAttribute('aria-pressed', String(on));
      if (on) {
        info = b.dataset.info + (inZone ? ' Có ' + inZone + ' giao dịch gần đây ở bảng bên dưới.' : ' Chưa có giao dịch gần đây.');
      }
    });

    typeBtns.forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.dataset.type === filterState.type));
    });

    var zoneBar = $('[data-zone-bar]');
    if (racksWrap) racksWrap.classList.toggle('has-pick', !!filterState.zone);
    if (zoneBar) zoneBar.hidden = !filterState.zone;
    if (zoneNote) zoneNote.textContent = info;
    if (zoneClearBtn) zoneClearBtn.hidden = !filterState.zone;
    if (zoneTitleEl) zoneTitleEl.textContent = filterState.zone ? ' · Khu ' + filterState.zone : '';
    if (searchClear) searchClear.hidden = !filterState.query;
    if (searchInput && searchInput.value !== filterState.query) searchInput.value = filterState.query;
    if (countEl) {
      countEl.textContent = shown === rows.length
        ? rows.length + ' phiếu'
        : shown + '/' + rows.length + ' phiếu';
    }
    if (emptyEl) emptyEl.hidden = shown > 0;

    // Vẽ chip bộ lọc đang bật
    if (chipsBox) {
      var chipsHtml = '';
      if (filterState.zone) {
        chipsHtml += '<button class="filter-chip" type="button" data-chip-clear="zone"><span>Khu ' + ui.escapeHtml(filterState.zone) + '</span><svg class="icon" aria-hidden="true"><use href="#i-close"/></svg></button>';
      }
      if (filterState.type !== 'all') {
        var tLabel = (MV_META[filterState.type] && MV_META[filterState.type].label) || filterState.type;
        chipsHtml += '<button class="filter-chip" type="button" data-chip-clear="type"><span>Loại: ' + ui.escapeHtml(tLabel) + '</span><svg class="icon" aria-hidden="true"><use href="#i-close"/></svg></button>';
      }
      if (filterState.query) {
        chipsHtml += '<button class="filter-chip" type="button" data-chip-clear="query"><span>“' + ui.escapeHtml(filterState.query) + '”</span><svg class="icon" aria-hidden="true"><use href="#i-close"/></svg></button>';
      }
      chipsBox.innerHTML = chipsHtml;
    }
  }

  function sortMovesTable(key, toggleDir) {
    if (!tbody) return;
    if (toggleDir) {
      if (filterState.sortKey === key) {
        filterState.sortDir = filterState.sortDir === 'asc' ? 'desc' : 'asc';
      } else {
        filterState.sortKey = key;
        filterState.sortDir = (key === 'qty' || key === 'order') ? 'desc' : 'asc';
      }
    }
    var dir = filterState.sortDir === 'asc' ? 1 : -1;
    var rows = getRows();
    rows.sort(function (a, b) {
      if (key === 'qty' || key === 'order') {
        var na = parseFloat(a.dataset[key] || '0');
        var nb = parseFloat(b.dataset[key] || '0');
        return (na - nb) * dir;
      }
      var sa = String(a.dataset[key] || '');
      var sb = String(b.dataset[key] || '');
      return sa.localeCompare(sb, 'vi') * dir;
    });
    rows.forEach(function (r) { tbody.appendChild(r); });

    $$('[data-sort]', movesSec).forEach(function (btn) {
      var active = btn.dataset.sort === filterState.sortKey;
      btn.classList.toggle('is-sorted', active);
      var th = btn.closest('th');
      if (th) {
        th.setAttribute('aria-sort', active ? (filterState.sortDir === 'asc' ? 'ascending' : 'descending') : 'none');
      }
    });
  }

  function exportVisibleCsv() {
    var visible = getRows().filter(function (r) { return !r.hidden; });
    if (!visible.length) {
      ui.toast('Không có dòng giao dịch nào để xuất CSV.', 'warn');
      return;
    }
    var lines = [['Mã phiếu', 'Tham chiếu', 'Nghiệp vụ', 'Sản phẩm', 'Mã SKU', 'Kho', 'Vị trí', 'Số lượng', 'Thời điểm']];
    visible.forEach(function (r) {
      var t = (MV_META[r.dataset.type] && MV_META[r.dataset.type].label) || r.dataset.type;
      lines.push([
        r.dataset.code || '',
        r.dataset.ref || '',
        t,
        r.dataset.product || '',
        r.dataset.sku || '',
        r.dataset.wh || whCode,
        r.dataset.loc || '',
        r.dataset.qty || '0',
        r.dataset.time || ''
      ]);
    });
    var csv = '\uFEFF' + lines.map(function (row) {
      return row.map(function (cell) {
        var s = String(cell).replace(/"/g, '""');
        return /[",\n]/.test(s) ? '"' + s + '"' : s;
      }).join(',');
    }).join('\r\n');

    var blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'kho-ctrl-giao-dich' + (filterState.zone ? '-khu-' + filterState.zone : '') + '.csv';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 400);
    ui.toast('Đã xuất ' + visible.length + ' phiếu giao dịch ra file CSV.', 'ok');
  }

  /* Khởi tạo tương tác Sơ đồ kệ + Tooltip công suất */
  if (racksWrap) {
    var rackBtns = $$('.rack', racksWrap);

    function showRackTip(btn) {
      if (!rackTip || !racksStage || window.innerWidth < 768) return;
      var z = btn.dataset.zone;
      var name = btn.dataset.zoneName || '';
      var racks = btn.dataset.racks || '';
      var used = +btn.dataset.used || 0;
      var total = +btn.dataset.total || 1;
      var pct = +btn.dataset.pct || Math.round((used / total) * 100);
      var free = Math.max(0, total - used);
      var mCount = countZoneMoves(z);

      rackTip.innerHTML =
        '<div class="rack-tip__head"><span>Khu ' + ui.escapeHtml(z) + ' · ' + ui.escapeHtml(name) + '</span><span class="mono">' + pct + '%</span></div>' +
        '<div class="rack-tip__bar' + (pct >= 85 ? ' is-high' : '') + '"><span style="width:' + Math.min(100, pct) + '%"></span></div>' +
        '<div class="rack-tip__row"><span>Dãy kệ</span><b>' + ui.escapeHtml(racks) + '</b></div>' +
        '<div class="rack-tip__row"><span>Đã xếp / Tổng</span><b>' + used + '/' + total + ' PL</b></div>' +
        '<div class="rack-tip__row"><span>Vị trí trống</span><b>' + free + ' ô</b></div>' +
        '<div class="rack-tip__row"><span>Phiếu gần đây</span><b>' + mCount + ' phiếu</b></div>';
      rackTip.hidden = false;

      var stageRect = racksStage.getBoundingClientRect();
      var btnRect = btn.getBoundingClientRect();
      var tipW = rackTip.offsetWidth || 224;
      var cx = (btnRect.left - stageRect.left) + btnRect.width / 2;
      var clampedX = Math.max(tipW / 2 + 8, Math.min(stageRect.width - tipW / 2 - 8, cx));
      var topY = btnRect.top - stageRect.top;
      rackTip.style.left = clampedX + 'px';
      rackTip.style.top = topY + 'px';
    }

    function hideRackTip() {
      if (rackTip) rackTip.hidden = true;
    }

    rackBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        filterState.zone = filterState.zone === b.dataset.zone ? null : b.dataset.zone;
        applyMovesFilter();
      });
      b.addEventListener('pointerenter', function (e) {
        if (e.pointerType === 'mouse') showRackTip(b);
      });
      b.addEventListener('pointerleave', hideRackTip);
      b.addEventListener('focus', function () { showRackTip(b); });
      b.addEventListener('blur', hideRackTip);
    });
  }

  if (zoneClearBtn) {
    zoneClearBtn.addEventListener('click', function () {
      filterState.zone = null;
      applyMovesFilter();
      var firstRack = $('.rack');
      if (firstRack) firstRack.focus();
    });
  }

  if (movesSec) {
    $$('button[data-type]', movesSec).forEach(function (b) {
      b.addEventListener('click', function () {
        filterState.type = b.dataset.type;
        applyMovesFilter();
      });
    });

    var searchInput = $('[data-moves-search]', movesSec);
    var searchClear = $('[data-moves-search-clear]', movesSec);
    if (searchInput) {
      searchInput.addEventListener('input', function () {
        filterState.query = searchInput.value.trim();
        applyMovesFilter();
      });
    }
    if (searchClear) {
      searchClear.addEventListener('click', function () {
        filterState.query = '';
        applyMovesFilter();
        if (searchInput) searchInput.focus();
      });
    }

    var chipsBox = $('[data-moves-chips]', movesSec);
    if (chipsBox) {
      chipsBox.addEventListener('click', function (e) {
        var chip = e.target.closest('[data-chip-clear]');
        if (!chip) return;
        var kind = chip.dataset.chipClear;
        if (kind === 'zone') filterState.zone = null;
        else if (kind === 'type') filterState.type = 'all';
        else if (kind === 'query') filterState.query = '';
        applyMovesFilter();
      });
    }

    var resetBtn = $('[data-moves-reset]', movesSec);
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        filterState.zone = null;
        filterState.type = 'all';
        filterState.query = '';
        applyMovesFilter();
      });
    }

    $$('[data-sort]', movesSec).forEach(function (btn) {
      btn.addEventListener('click', function () {
        sortMovesTable(btn.dataset.sort, true);
      });
    });

    var densityBtn = $('[data-density-toggle]', movesSec);
    var densityLbl = $('[data-density-label]', movesSec);
    var DENSITY_KEY = 'ims-table-compact';
    var initCompact = false;
    try { initCompact = localStorage.getItem(DENSITY_KEY) === '1'; } catch (e) { /* ignore */ }
    function applyDensity(compact, persist) {
      if (!tableEl) return;
      tableEl.classList.toggle('is-compact', compact);
      if (densityBtn) densityBtn.setAttribute('aria-pressed', String(compact));
      if (densityLbl) densityLbl.textContent = compact ? 'Thoáng' : 'Gọn';
      if (persist) {
        try { localStorage.setItem(DENSITY_KEY, compact ? '1' : '0'); } catch (e) { /* ignore */ }
      }
    }
    applyDensity(initCompact, false);
    if (densityBtn) {
      densityBtn.addEventListener('click', function () {
        applyDensity(!tableEl.classList.contains('is-compact'), true);
      });
    }

    var exportBtn = $('[data-export-csv]', movesSec);
    if (exportBtn) exportBtn.addEventListener('click', exportVisibleCsv);
  }

  /* ---------- 3. NGĂN KÉO ĐỐI CHIẾU VẬN ĐƠN & GHI PHIẾU NHANH (DRAWER) ---------- */
  var drawer = document.getElementById('kho-drawer');
  var drawerScrim = $('.drawer-scrim');
  var drawerEyebrow = $('[data-drawer-eyebrow]', drawer);
  var drawerTitle = $('[data-drawer-title]', drawer);
  var drawerBody = $('[data-drawer-body]', drawer);
  var drawerFoot = $('[data-drawer-foot]', drawer);
  var drawerLastFocus = null;

  function openDrawer(opts) {
    if (!drawer) return;
    var wasHidden = drawer.hidden;
    if (wasHidden) drawerLastFocus = document.activeElement;

    if (drawerEyebrow) drawerEyebrow.textContent = opts.eyebrow || (whCode + ' · Inspector');
    if (drawerTitle) drawerTitle.textContent = opts.title || 'Chi tiết phiếu kho';
    if (drawerBody) drawerBody.innerHTML = opts.bodyHtml || '';
    if (drawerFoot) drawerFoot.innerHTML = opts.footHtml || '';

    if (typeof opts.onMount === 'function') opts.onMount(drawer);

    if (wasHidden) {
      drawer.hidden = false;
      if (drawerScrim) drawerScrim.hidden = false;
      requestAnimationFrame(function () {
        drawer.classList.add('is-open');
        if (drawerScrim) drawerScrim.classList.add('is-open');
      });
    }
    setTimeout(function () {
      var focusTarget = drawer.querySelector('[data-drawer-autofocus]') || drawer.querySelector('input, select, button');
      if (focusTarget) focusTarget.focus();
    }, 50);
  }

  function closeDrawer(restoreFocus) {
    if (!drawer || drawer.hidden) return;
    drawer.classList.remove('is-open');
    if (drawerScrim) drawerScrim.classList.remove('is-open');
    if (tbody) {
      $$('tr.is-selected', tbody).forEach(function (r) {
        r.classList.remove('is-selected');
        r.removeAttribute('aria-selected');
      });
    }
    setTimeout(function () {
      if (!drawer.classList.contains('is-open')) {
        drawer.hidden = true;
        if (drawerScrim) drawerScrim.hidden = true;
      }
    }, 230);
    if (restoreFocus !== false && drawerLastFocus && drawerLastFocus.focus) {
      drawerLastFocus.focus();
    }
  }

  $$('[data-drawer-close]').forEach(function (el) {
    el.addEventListener('click', function () { closeDrawer(true); });
  });

  document.addEventListener('keydown', function (e) {
    if (!drawer || drawer.hidden) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      closeDrawer(true);
      return;
    }
    if (e.key === 'Tab') {
      var focusables = $$('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled])', drawer);
      if (!focusables.length) return;
      var first = focusables[0], last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });

  function openMovementDrawer(row) {
    if (!row) return;
    if (tbody) {
      $$('tr.is-selected', tbody).forEach(function (r) {
        r.classList.remove('is-selected');
        r.removeAttribute('aria-selected');
      });
    }
    row.classList.add('is-selected');
    row.setAttribute('aria-selected', 'true');

    var d = row.dataset;
    var meta = MV_META[d.type] || MV_META.in;
    var qtyNum = parseInt(d.qty || '0', 10);
    var qtyStr = (qtyNum > 0 ? '+' : '−') + fmt.format(Math.abs(qtyNum));
    var zoneCode = (d.loc || 'A')[0];

    var bodyHtml =
      '<div class="wb-ticket">' +
        '<div class="wb-ticket__top">' +
          '<span class="mv mv--' + ui.escapeHtml(d.type) + '"><svg class="icon" aria-hidden="true"><use href="#i-' + meta.icon + '"/></svg>' + meta.label + ' kho</span>' +
          '<span class="wb-ticket__barcode" aria-hidden="true"></span>' +
        '</div>' +
        '<div class="wb-ticket__main">' +
          '<strong class="wb-ticket__name">' + ui.escapeHtml(d.product) + '</strong>' +
          '<span class="wb-ticket__qty mono qty--' + ui.escapeHtml(d.type) + '">' + qtyStr + '</span>' +
        '</div>' +
        '<div class="copy-row">' +
          '<button class="copy-pill" type="button" data-copy-val="' + ui.escapeHtml(d.code) + '" data-copy-lbl="mã phiếu">' +
            '<span>' + ui.escapeHtml(d.code) + '</span><svg class="icon" aria-hidden="true"><use href="#i-copy"/></svg>' +
          '</button>' +
          '<button class="copy-pill" type="button" data-copy-val="' + ui.escapeHtml(d.sku) + '" data-copy-lbl="mã SKU">' +
            '<span>' + ui.escapeHtml(d.sku) + '</span><svg class="icon" aria-hidden="true"><use href="#i-copy"/></svg>' +
          '</button>' +
        '</div>' +
      '</div>' +
      '<dl class="wb-grid">' +
        '<div><dt>Chứng từ gốc</dt><dd class="mono">' + ui.escapeHtml(d.ref) + '</dd></div>' +
        '<div><dt>Vị trí kệ</dt><dd class="mono">' + ui.escapeHtml(d.wh || whCode) + ' · ' + ui.escapeHtml(d.loc) + '</dd></div>' +
        '<div><dt>Thời điểm ghi sổ</dt><dd class="mono">' + ui.escapeHtml(d.time) + '</dd></div>' +
        '<div><dt>Nhân sự xác nhận</dt><dd class="mono">OP-01 · Ca 02</dd></div>' +
      '</dl>' +
      '<div class="wb-steps">' +
        '<p class="wb-steps__head">Luồng xử lý phiếu</p>' +
        '<div class="wb-step"><span class="wb-step__dot"></span><div><b>Lập phiếu theo chứng từ ' + ui.escapeHtml(d.ref) + '</b><small>Phiếu ở trạng thái Chờ duyệt, chưa đổi tồn kho</small></div></div>' +
        '<div class="wb-step"><span class="wb-step__dot"></span><div><b>Quản lý kho duyệt phiếu</b><small>Tồn kho chỉ thay đổi khi phiếu được duyệt</small></div></div>' +
        '<div class="wb-step"><span class="wb-step__dot"></span><div><b>Ghi biến động kho ' + ui.escapeHtml(d.code) + '</b><small>' + qtyStr + ' đơn vị tại kệ ' + ui.escapeHtml(d.loc) + ' (' + ui.escapeHtml(d.wh || whCode) + '); chỉ xem, không sửa</small></div></div>' +
      '</div>';

    var footHtml =
      '<button class="btn btn--ghost" type="button" data-drawer-filter-zone="' + ui.escapeHtml(zoneCode) + '">Lọc riêng Khu ' + ui.escapeHtml(zoneCode) + '</button>' +
      '<button class="btn btn--primary" type="button" data-drawer-close-btn>Đóng</button>';

    openDrawer({
      eyebrow: (d.wh || whCode) + ' · Phiếu ' + d.code,
      title: 'Đối chiếu biến động kho',
      bodyHtml: bodyHtml,
      footHtml: footHtml,
      onMount: function (rootEl) {
        $$('[data-copy-val]', rootEl).forEach(function (btn) {
          btn.addEventListener('click', function () {
            ui.copyText(btn.dataset.copyVal, btn.dataset.copyLbl);
          });
        });
        var fz = $('[data-drawer-filter-zone]', rootEl);
        if (fz) {
          fz.addEventListener('click', function () {
            var z = fz.dataset.drawerFilterZone;
            closeDrawer(false);
            filterState.zone = z;
            applyMovesFilter();
            scrollToCard(document.getElementById('moves-card'));
            ui.toast('Đang lọc bảng giao dịch theo Khu ' + z + '.', 'ok');
          });
        }
        var cb = $('[data-drawer-close-btn]', rootEl);
        if (cb) cb.addEventListener('click', function () { closeDrawer(true); });
      }
    });
  }

  function openAlertDrawer(itemEl) {
    if (!itemEl) return;
    var kind = itemEl.dataset.alertItem;
    var sku = itemEl.dataset.sku || '';
    var name = itemEl.dataset.name || '';

    if (kind === 'low') {
      var qty = parseInt(itemEl.dataset.qty || '0', 10);
      var min = parseInt(itemEl.dataset.min || '0', 10);
      var unit = itemEl.dataset.unit || 'đơn vị';
      var suggest = Math.max(min - qty, Math.ceil(min * 0.5));

      openDrawer({
        eyebrow: 'Cảnh báo định mức tồn · ' + sku,
        title: name,
        bodyHtml:
          '<div class="wb-ticket">' +
            '<div class="wb-ticket__top">' +
              '<span class="tag ' + (qty === 0 ? 'tag--danger' : 'tag--warn') + '">' + (qty === 0 ? 'Đã hết hàng trong kho' : 'Chạm ngưỡng tối thiểu') + '</span>' +
              '<span class="wb-ticket__barcode" aria-hidden="true"></span>' +
            '</div>' +
            '<div class="wb-ticket__main">' +
              '<strong class="wb-ticket__name">Tồn hiện tại: ' + qty + ' ' + ui.escapeHtml(unit) + '</strong>' +
              '<span class="wb-ticket__qty mono qty--in">+' + suggest + '</span>' +
            '</div>' +
            '<div class="copy-row">' +
              '<button class="copy-pill" type="button" data-copy-val="' + ui.escapeHtml(sku) + '" data-copy-lbl="mã SKU">' +
                '<span>' + ui.escapeHtml(sku) + '</span><svg class="icon" aria-hidden="true"><use href="#i-copy"/></svg>' +
              '</button>' +
            '</div>' +
          '</div>' +
          '<dl class="wb-grid">' +
            '<div><dt>Định mức tối thiểu</dt><dd class="mono">' + min + ' ' + ui.escapeHtml(unit) + '</dd></div>' +
            '<div><dt>Đề xuất nhập bù</dt><dd class="mono">+' + suggest + ' ' + ui.escapeHtml(unit) + '</dd></div>' +
            '<div><dt>Kho áp dụng</dt><dd class="mono">' + ui.escapeHtml(whCode) + '</dd></div>' +
            '<div><dt>Mức ưu tiên</dt><dd>' + (qty === 0 ? 'Khẩn cấp (P1)' : 'Trong ca (P2)') + '</dd></div>' +
          '</dl>',
        footHtml:
          '<button class="btn btn--ghost" type="button" data-drawer-close-btn>Để sau</button>' +
          '<button class="btn btn--primary" type="button" data-alert-create-po>' +
            '<svg class="icon icon--sm" aria-hidden="true"><use href="#i-plus"/></svg>' +
            '<span>Lập phiếu nhập bù</span>' +
          '</button>',
        onMount: function (rootEl) {
          $$('[data-copy-val]', rootEl).forEach(function (b) {
            b.addEventListener('click', function () { ui.copyText(b.dataset.copyVal, b.dataset.copyLbl); });
          });
          var cb = $('[data-drawer-close-btn]', rootEl);
          if (cb) cb.addEventListener('click', function () { closeDrawer(true); });
          var poBtn = $('[data-alert-create-po]', rootEl);
          if (poBtn) {
            poBtn.addEventListener('click', function () {
              openQuickVoucherDrawer({
                type: 'in',
                product: name,
                sku: sku,
                qty: suggest
              });
            });
          }
        }
      });
    }
  }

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
            '<span class="csel__opt-text">' + ui.escapeHtml(o.textContent) + '</span>' +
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
    }

    function render() {
      var idx = sel.selectedIndex;
      var o = opts[idx];
      valueEl.textContent = o ? o.textContent : '';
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
        var q = ui.normalizeVN(k);
        for (var n = 1; n <= items.length; n++) {
          var j = (active + n) % items.length;
          if (ui.normalizeVN(opts[j].textContent).charAt(0) === q) { setActive(j); break; }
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

  /* Lập phiếu kho.
     BR-03: tồn kho chỉ đổi khi phiếu được duyệt, nên form này KHÔNG thêm dòng vào bảng
     biến động. Khi làm UC-01, form sẽ gửi lên route lập phiếu và phiếu lưu ở trạng thái
     "Chờ duyệt"; hiện chưa có backend nên chỉ kiểm tra dữ liệu rồi báo chưa lưu.
     BR-27: chỉ Manager (admin) được lập phiếu điều chỉnh (data-can-adjust do server truyền). */
  var canAdjust = !!(dashEl && dashEl.dataset.canAdjust === 'true');

  function openQuickVoucherDrawer(prefill) {
    var pf = prefill || {};
    var initType = pf.type || 'in';
    if (initType === 'adj' && !canAdjust) initType = 'in';
    var locs = ['A-02', 'A-05', 'B-01', 'B-02', 'C-04', 'D-01', 'E-01'];

    openDrawer({
      eyebrow: whCode + ' · Phiếu mới',
      title: 'Lập phiếu kho',
      bodyHtml:
        '<form class="quick-form" id="quick-voucher-form" novalidate>' +
          '<div class="field">' +
            '<label class="field__label" for="qv-type">Loại phiếu</label>' +
            '<select class="quick-select" id="qv-type" name="type">' +
              '<option value="in" data-icon="i-in"' + (initType === 'in' ? ' selected' : '') + '>Phiếu nhập (+)</option>' +
              '<option value="out" data-icon="i-out"' + (initType === 'out' ? ' selected' : '') + '>Phiếu xuất (−)</option>' +
              (canAdjust
                ? '<option value="adj" data-icon="i-adjust"' + (initType === 'adj' ? ' selected' : '') + '>Phiếu điều chỉnh (±)</option>'
                : '') +
            '</select>' +
          '</div>' +
          '<div class="field">' +
            '<label class="field__label" for="qv-product">Tên sản phẩm</label>' +
            '<div class="field__control"><input class="field__input" id="qv-product" name="product" type="text" data-drawer-autofocus placeholder="Ví dụ: Gạo ST25 túi 5kg" value="' + ui.escapeHtml(pf.product || '') + '" required></div>' +
          '</div>' +
          '<div class="quick-form__row">' +
            '<div class="field">' +
              '<label class="field__label" for="qv-sku">Mã SKU</label>' +
              '<div class="field__control"><input class="field__input mono" id="qv-sku" name="sku" type="text" placeholder="SKU-TP-0142" value="' + ui.escapeHtml(pf.sku || '') + '" required></div>' +
            '</div>' +
            '<div class="field">' +
              '<label class="field__label" for="qv-loc">Vị trí kệ</label>' +
              '<select class="quick-select mono" id="qv-loc" name="loc">' +
                locs.map(function (loc) {
                  return '<option value="' + loc + '"' + (pf.loc === loc ? ' selected' : '') + '>' + loc + '</option>';
                }).join('') +
              '</select>' +
            '</div>' +
          '</div>' +
          '<div class="quick-form__row">' +
            '<div class="field">' +
              '<label class="field__label" for="qv-qty" data-qv-qty-label>Số lượng</label>' +
              '<div class="field__control"><input class="field__input mono" id="qv-qty" name="qty" type="number" step="1" value="' + ui.escapeHtml(pf.qty || '') + '" required></div>' +
            '</div>' +
            '<div class="field" data-qv-ref-field>' +
              '<label class="field__label" for="qv-ref">Đơn mua / đơn bán</label>' +
              '<div class="field__control"><input class="field__input mono" id="qv-ref" name="ref" type="text" placeholder="PO-0091 / SO-1520" value="' + ui.escapeHtml(pf.ref || '') + '"></div>' +
            '</div>' +
          '</div>' +
          '<div class="field" data-qv-reason-field hidden>' +
            '<label class="field__label" for="qv-reason">Lý do điều chỉnh</label>' +
            '<div class="field__control"><input class="field__input" id="qv-reason" name="reason" type="text" placeholder="Ví dụ: hàng hỏng khi kiểm kê"></div>' +
          '</div>' +
          '<p class="field__msg" data-qv-hint></p>' +
          '<p class="field__msg" data-qv-err></p>' +
        '</form>',
      footHtml:
        '<button class="btn btn--ghost" type="button" data-drawer-close-btn>Huỷ</button>' +
        '<button class="btn btn--primary" type="submit" form="quick-voucher-form">' +
          '<svg class="icon icon--sm" aria-hidden="true"><use href="#i-check"/></svg>' +
          '<span>Lưu phiếu (chờ duyệt)</span>' +
        '</button>',
      onMount: function (rootEl) {
        var form = $('#quick-voucher-form', rootEl);
        var typeSel = $('#qv-type', rootEl);
        var qtyInp = $('#qv-qty', rootEl);
        var refField = $('[data-qv-ref-field]', rootEl);
        var reasonField = $('[data-qv-reason-field]', rootEl);
        var qtyLabel = $('[data-qv-qty-label]', rootEl);
        var hintEl = $('[data-qv-hint]', rootEl);
        var errEl = $('[data-qv-err]', rootEl);
        var cb = $('[data-drawer-close-btn]', rootEl);
        if (cb) cb.addEventListener('click', function () { closeDrawer(true); });

        $$('select.quick-select', rootEl).forEach(enhanceSelect);

        // Đổi loại phiếu thì đổi các ô theo quy tắc của loại đó
        function syncType() {
          var t = typeSel.value;
          var isAdj = t === 'adj';
          refField.hidden = isAdj;
          reasonField.hidden = !isAdj;
          // BR-27: điều chỉnh nhập số dương để tăng, số âm để giảm
          qtyInp.min = isAdj ? '' : '1';
          qtyLabel.textContent = isAdj ? 'Số lượng (+ tăng / − giảm)' : 'Số lượng';
          hintEl.textContent = t === 'out'
            ? 'Phiếu xuất lập theo đơn bán đã duyệt và xuất đủ số lượng trên đơn (BR-24).'
            : t === 'in'
              ? 'Có đơn mua đã duyệt thì ghi mã đơn; không có thì để trống.'
              : '';
        }
        typeSel.addEventListener('change', syncType);
        syncType();

        form.addEventListener('submit', function (e) {
          e.preventDefault();
          var type = typeSel.value;
          var prod = form.product.value.trim();
          var sku = form.sku.value.trim();
          var qty = parseInt(form.qty.value, 10);
          var ref = form.ref.value.trim();
          var reason = form.reason.value.trim();
          var msg = '';

          if (type === 'adj' && !canAdjust) msg = 'Chỉ quản lý kho được lập phiếu điều chỉnh.';
          else if (!prod || !sku) msg = 'Nhập đủ tên sản phẩm và mã SKU.';
          else if (!qty) msg = 'Số lượng phải khác 0.';
          else if (type !== 'adj' && qty < 0) msg = 'Số lượng phải lớn hơn 0.';
          else if (type === 'out' && !ref) msg = 'Phiếu xuất phải ghi mã đơn bán.';
          else if (type === 'adj' && !reason) msg = 'Phiếu điều chỉnh bắt buộc ghi lý do.';
          errEl.textContent = msg;
          if (msg) return;

          closeDrawer(true);
          ui.toast('Chưa lưu: chức năng lập phiếu đang phát triển. Phiếu sẽ ở trạng thái Chờ duyệt, tồn kho chỉ đổi khi được duyệt.', 'warn');
        });
      }
    });
  }

  /* Gắn sự kiện click / Enter trên bảng giao dịch & danh sách cảnh báo & nút Lập phiếu */
  if (tbody) {
    tbody.addEventListener('click', function (e) {
      if (e.target.closest('a, button, input, label')) return;
      var row = e.target.closest('tr');
      if (row) openMovementDrawer(row);
    });
    tbody.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      var row = e.target.closest('tr');
      if (row) {
        e.preventDefault();
        openMovementDrawer(row);
      }
    });
  }

  $$('[data-alert-item]').forEach(function (item) {
    item.addEventListener('click', function () { openAlertDrawer(item); });
    item.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openAlertDrawer(item);
      }
    });
  });

  $$('[data-open-quick-voucher]').forEach(function (btn) {
    btn.addEventListener('click', function () { openQuickVoucherDrawer(); });
  });

  /* ---------- 4. DRILL-DOWN THẺ KPI & SỰ KIỆN TỪ TOPBAR ---------- */
  function handleJump(targetKey) {
    if (targetKey === 'low') {
      scrollToCard(document.getElementById('alerts-card'));
    } else if (targetKey === 'moves') {
      scrollToCard(document.getElementById('moves-card'));
    } else if (targetKey === 'racks') {
      scrollToCard(document.getElementById('racks-card'));
    }
  }

  $$('[data-kpi-jump]').forEach(function (kpi) {
    kpi.addEventListener('click', function () { handleJump(kpi.dataset.kpiJump); });
    kpi.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        handleJump(kpi.dataset.kpiJump);
      }
    });
  });

  window.addEventListener('kho:goto-alert', function (e) {
    handleJump((e.detail && e.detail.tab) || 'low');
  });
  window.addEventListener('kho:filter-zone', function (e) {
    var z = e.detail && e.detail.zone;
    if (!z) return;
    filterState.zone = z;
    applyMovesFilter();
    if (e.detail.scroll) scrollToCard(document.getElementById('racks-card'));
  });

  /* ---------- 5. BIỂU ĐỒ SVG ĐA CHẾ ĐỘ (ĐƯỜNG VÙNG SPLINE & CỘT ĐÔI) ---------- */
  var chartApi = null;

  function initFlowChart() {
    var root = $('[data-flow]');
    if (!root) return;
    var box = $('[data-chart]', root);
    var tip = $('[data-flow-tip]', root);
    var dataEl = $('[data-flow-json]', root);
    var peakEl = $('[data-flow-peak]', root);
    if (!box || !tip || !dataEl) return;

    var rawData = [];
    try { rawData = JSON.parse(dataEl.textContent || '[]'); } catch (e) { return; }
    if (!rawData.length) return;

    var NS = 'http://www.w3.org/2000/svg';
    var rangeBtns = $$('[data-range]', root);
    var modeBtns = $$('[data-chart-mode]', root);
    var seriesBtns = $$('[data-series-toggle]', root);
    var sumInEl = $('[data-sum-in]', root);
    var sumOutEl = $('[data-sum-out]', root);
    var sumNetEl = $('[data-sum-net]', root);

    var initRange = 14;
    rangeBtns.forEach(function (b) {
      if (b.getAttribute('aria-pressed') === 'true') initRange = +b.dataset.range || 14;
    });

    var state = {
      range: initRange,
      mode: 'area',
      showIn: true,
      showOut: true,
      active: -1,
      geo: null,
      w: 0,
      h: 0
    };

    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('class', 'chart-svg');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    box.insertBefore(svg, box.firstChild);

    function el(name, attrs, parent) {
      var node = document.createElementNS(NS, name);
      for (var k in attrs) {
        if (Object.prototype.hasOwnProperty.call(attrs, k)) node.setAttribute(k, attrs[k]);
      }
      if (parent) parent.appendChild(node);
      return node;
    }

    function linearPath(pts) {
      if (!pts.length) return '';
      var d = 'M' + pts[0].x.toFixed(1) + ' ' + pts[0].y.toFixed(1);
      for (var k = 1; k < pts.length; k++) {
        d += ' L' + pts[k].x.toFixed(1) + ' ' + pts[k].y.toFixed(1);
      }
      return d;
    }

    function niceStep(raw) {
      var pow = Math.pow(10, Math.floor(Math.log(raw || 1) / Math.LN10));
      var n = raw / pow;
      return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * pow;
    }

    function getSlice() {
      return rawData.slice(Math.max(0, rawData.length - state.range));
    }

    function updateTotals(items) {
      var sumIn = 0, sumOut = 0, peakVal = -1, peakLabel = '';
      items.forEach(function (it) {
        var vi = +it.in, vo = +it.out;
        sumIn += vi;
        sumOut += vo;
        if (state.showIn && vi > peakVal) { peakVal = vi; peakLabel = 'Đỉnh nhập: ' + it.date + ' (+' + fmt.format(vi) + ')'; }
        if (state.showOut && vo > peakVal) { peakVal = vo; peakLabel = 'Đỉnh xuất: ' + it.date + ' (−' + fmt.format(vo) + ')'; }
      });
      var net = sumIn - sumOut;
      if (sumInEl) sumInEl.textContent = '+' + fmt.format(sumIn);
      if (sumOutEl) sumOutEl.textContent = '−' + fmt.format(sumOut);
      if (sumNetEl) {
        sumNetEl.textContent = (net > 0 ? '+' : net < 0 ? '−' : '') + fmt.format(Math.abs(net));
        sumNetEl.classList.toggle('is-neg', net < 0);
      }
      if (peakEl && peakLabel) {
        peakEl.textContent = peakLabel;
        peakEl.hidden = false;
      }
    }

    function render(animate) {
      var w = box.clientWidth, h = box.clientHeight;
      if (!w || !h) return;
      state.w = w; state.h = h;

      var items = getSlice(), n = items.length;
      var pad = { t: 16, r: 18, b: 34, l: 44 };
      var peak = 1;
      items.forEach(function (it) {
        if (state.showIn) peak = Math.max(peak, +it.in);
        if (state.showOut) peak = Math.max(peak, +it.out);
      });
      var step = niceStep(peak / 4);
      var yMax = Math.ceil((peak * 1.1) / step) * step;

      var iw = Math.max(10, w - pad.l - pad.r);
      var ih = Math.max(10, h - pad.t - pad.b);
      var base = pad.t + ih;

      var slotW = iw / Math.max(1, n);
      var X = function (i) {
        if (state.mode === 'bar') return pad.l + (i + 0.5) * slotW;
        return pad.l + (n > 1 ? (i * iw) / (n - 1) : iw / 2);
      };
      var Y = function (v) { return pad.t + ih - (v / yMax) * ih; };

      svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
      while (svg.firstChild) svg.removeChild(svg.firstChild);

      var defs = el('defs', {}, svg);
      var gradIn = el('linearGradient', { id: 'flow-grad-in', x1: '0', y1: '0', x2: '0', y2: '1' }, defs);
      el('stop', { offset: '0%', 'stop-color': 'var(--series-in)', 'stop-opacity': '0.13' }, gradIn);
      el('stop', { offset: '58%', 'stop-color': 'var(--series-in)', 'stop-opacity': '0.045' }, gradIn);
      el('stop', { offset: '100%', 'stop-color': 'var(--series-in)', 'stop-opacity': '0.0' }, gradIn);

      var grid = el('g', { 'class': 'chart-grid' }, svg);
      var axis = el('g', { 'class': 'chart-axis' }, svg);
      for (var v = 0; v <= yMax; v += step) {
        var gy = Math.round(Y(v)) + 0.5;
        el('line', { x1: pad.l, x2: w - pad.r, y1: gy, y2: gy, 'class': v === 0 ? 'is-base' : '' }, grid);
        el('text', { x: pad.l - 10, y: gy + 4, 'text-anchor': 'end' }, axis).textContent = fmt.format(v);
      }

      var stepPx = state.mode === 'bar' ? slotW : (n > 1 ? iw / (n - 1) : iw);
      var showDay = n <= 7 && iw >= 340;
      var minGap = showDay ? 58 : 46;
      var every = n > 1 ? Math.max(1, Math.ceil(minGap / Math.max(1, stepPx))) : 1;
      var xLabels = [];
      for (var i = 0; i < n; i++) {
        if ((n - 1 - i) % every !== 0) { xLabels.push(null); continue; }
        var txt = el('text', { x: X(i).toFixed(1), y: base + 22, 'text-anchor': 'middle' }, axis);
        txt.textContent = (showDay ? items[i].day + ' ' : '') + items[i].date;
        xLabels.push(txt);
      }

      var ptsIn = [], ptsOut = [];
      for (var j = 0; j < n; j++) {
        ptsIn.push({ x: X(j), y: Y(+items[j].in) });
        ptsOut.push({ x: X(j), y: Y(+items[j].out) });
      }

      var animNodes = [];
      var colBand = null;

      if (state.mode === 'bar') {
        colBand = el('rect', { x: pad.l, y: pad.t, width: Math.max(8, slotW - 4), height: ih, rx: '6', 'class': 'chart-col-band' }, svg);
        var barsGroup = el('g', {}, svg);
        var both = state.showIn && state.showOut;
        var barW = Math.max(4, Math.min(both ? 14 : 22, (slotW * (both ? 0.34 : 0.52))));
        var barGap = both ? 3 : 0;

        for (var bIdx = 0; bIdx < n; bIdx++) {
          var cx = X(bIdx);
          if (state.showIn) {
            var hIn = Math.max(2, base - ptsIn[bIdx].y);
            var xIn = both ? (cx - barW - barGap / 2) : (cx - barW / 2);
            el('rect', {
              x: xIn.toFixed(1),
              y: (base - hIn).toFixed(1),
              width: barW.toFixed(1),
              height: hIn.toFixed(1),
              rx: '3',
              'class': 'chart-bar chart-bar--in'
            }, barsGroup);
          }
          if (state.showOut) {
            var hOut = Math.max(2, base - ptsOut[bIdx].y);
            var xOut = both ? (cx + barGap / 2) : (cx - barW / 2);
            el('rect', {
              x: xOut.toFixed(1),
              y: (base - hOut).toFixed(1),
              width: barW.toFixed(1),
              height: hOut.toFixed(1),
              rx: '3',
              'class': 'chart-bar chart-bar--out'
            }, barsGroup);
          }
        }
        animNodes.push(barsGroup);
      } else {
        var dIn = linearPath(ptsIn);
        var dOut = linearPath(ptsOut);
        var closeArea = ' L' + X(n - 1).toFixed(1) + ' ' + base.toFixed(1) + ' L' + X(0).toFixed(1) + ' ' + base.toFixed(1) + ' Z';

        if (state.showIn) {
          animNodes.push(el('path', { d: dIn + closeArea, fill: 'url(#flow-grad-in)', 'class': 'chart-area' }, svg));
        }
        if (state.showOut) {
          animNodes.push(el('path', { d: dOut, 'class': 'chart-line chart-line--out' }, svg));
        }
        if (state.showIn) {
          animNodes.push(el('path', { d: dIn, 'class': 'chart-line chart-line--in' }, svg));
        }
      }

      var hov = el('g', { 'class': 'chart-hover' }, svg);
      var guide = el('line', { y1: pad.t, y2: base, 'class': 'chart-guide' }, hov);
      if (state.mode === 'bar') guide.style.display = 'none';
      var haloOut = el('circle', { r: '9', 'class': 'chart-halo--out' }, hov);
      var haloIn = el('circle', { r: '9', 'class': 'chart-halo--in' }, hov);
      var focOut = el('circle', { r: '4.8', 'class': 'chart-focus--out' }, hov);
      var focIn = el('circle', { r: '4.8', 'class': 'chart-focus--in' }, hov);
      if (state.mode === 'bar' || !state.showOut) { haloOut.style.display = 'none'; focOut.style.display = 'none'; }
      if (state.mode === 'bar' || !state.showIn) { haloIn.style.display = 'none'; focIn.style.display = 'none'; }

      var hit = el('rect', { x: pad.l - 14, y: 0, width: iw + 28, height: base + 10, 'class': 'chart-hit' }, svg);

      state.geo = {
        X: X, Y: Y, n: n, items: items, pad: pad, iw: iw, slotW: slotW,
        ptsIn: ptsIn, ptsOut: ptsOut, xLabels: xLabels,
        guide: guide, colBand: colBand, haloIn: haloIn, haloOut: haloOut, focIn: focIn, focOut: focOut
      };

      hit.addEventListener('pointermove', onPointer);
      hit.addEventListener('pointerdown', onPointer);
      hit.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') hideTip(); });

      updateTotals(items);

      if (animate && !reduceMQ.matches) {
        animNodes.forEach(function (g) {
          g.style.opacity = '0';
          g.style.transition = 'none';
          void g.getBoundingClientRect();
          g.style.transition = 'opacity 320ms cubic-bezier(.2, .8, .2, 1)';
          g.style.opacity = '1';
        });
      }
    }

    function showTip(idx) {
      var g = state.geo;
      if (!g || idx < 0 || idx >= g.n) return;
      state.active = idx;

      var it = g.items[idx];
      var x = g.X(idx), yi = g.ptsIn[idx].y, yo = g.ptsOut[idx].y;
      var inVal = +it.in, outVal = +it.out, net = inVal - outVal;

      g.guide.setAttribute('x1', x); g.guide.setAttribute('x2', x);
      if (g.colBand) {
        var bw = Math.max(8, g.slotW - 6);
        g.colBand.setAttribute('x', (x - bw / 2).toFixed(1));
        g.colBand.setAttribute('width', bw.toFixed(1));
      }
      g.haloIn.setAttribute('cx', x); g.haloIn.setAttribute('cy', yi);
      g.focIn.setAttribute('cx', x); g.focIn.setAttribute('cy', yi);
      g.haloOut.setAttribute('cx', x); g.haloOut.setAttribute('cy', yo);
      g.focOut.setAttribute('cx', x); g.focOut.setAttribute('cy', yo);

      g.xLabels.forEach(function (lbl, k) {
        if (lbl) lbl.classList.toggle('is-active', k === idx);
      });

      box.classList.add('is-hover');

      var netCls = net > 0 ? 'is-pos' : net < 0 ? 'is-neg' : '';
      var netStr = (net > 0 ? '+' : net < 0 ? '−' : '') + fmt.format(Math.abs(net));

      tip.innerHTML =
        '<span class="flow__tip-head">' + it.day + ' · ' + it.date + '</span>' +
        (state.showIn ? '<span class="flow__tip-row"><span class="flow__tip-label"><i class="flow__tip-dot flow__tip-dot--in"></i>Nhập kho</span><b>+' + fmt.format(inVal) + '</b></span>' : '') +
        (state.showOut ? '<span class="flow__tip-row"><span class="flow__tip-label"><i class="flow__tip-dot flow__tip-dot--out"></i>Xuất kho</span><b>−' + fmt.format(outVal) + '</b></span>' : '') +
        (state.showIn && state.showOut ? '<span class="flow__tip-row flow__tip-net"><span class="flow__tip-label">Chênh lệch</span><b class="' + netCls + '">' + netStr + '</b></span>' : '');
      tip.hidden = false;

      var tw = tip.offsetWidth, th = tip.offsetHeight;
      var left = Math.min(Math.max(x, tw / 2 + 8), state.w - tw / 2 - 8);
      var anchorY = state.showIn && state.showOut ? Math.min(yi, yo) : (state.showIn ? yi : yo);
      var lowY = state.showIn && state.showOut ? Math.max(yi, yo) : anchorY;
      var below = anchorY - th - 14 < 0;
      tip.classList.toggle('is-below', below);
      tip.style.left = left + 'px';
      tip.style.top = (below ? lowY : anchorY) + 'px';
    }

    function hideTip() {
      box.classList.remove('is-hover');
      tip.hidden = true;
      if (state.geo) {
        state.geo.xLabels.forEach(function (lbl) { if (lbl) lbl.classList.remove('is-active'); });
      }
    }

    function onPointer(e) {
      var g = state.geo;
      if (!g) return;
      var rect = svg.getBoundingClientRect();
      var x = e.clientX - rect.left;
      var i;
      if (state.mode === 'bar') {
        i = Math.floor((x - g.pad.l) / Math.max(1, g.slotW));
      } else {
        i = g.n > 1 ? Math.round(((x - g.pad.l) / g.iw) * (g.n - 1)) : 0;
      }
      i = Math.max(0, Math.min(g.n - 1, i));
      if (i !== state.active || !box.classList.contains('is-hover')) showTip(i);
    }

    box.addEventListener('keydown', function (e) {
      var g = state.geo;
      if (!g) return;
      var i = state.active < 0 ? g.n - 1 : state.active;
      if (e.key === 'ArrowRight') i = Math.min(g.n - 1, i + 1);
      else if (e.key === 'ArrowLeft') i = Math.max(0, i - 1);
      else if (e.key === 'Home') i = 0;
      else if (e.key === 'End') i = g.n - 1;
      else if (e.key === 'Escape') { hideTip(); return; }
      else return;
      e.preventDefault();
      showTip(i);
    });
    box.addEventListener('focus', function () {
      if (state.geo) showTip(state.active < 0 ? state.geo.n - 1 : state.active);
    });
    box.addEventListener('blur', hideTip);

    rangeBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var r = +btn.dataset.range;
        if (!r || r === state.range) return;
        state.range = r;
        rangeBtns.forEach(function (b) { b.setAttribute('aria-pressed', String(b === btn)); });
        state.active = -1;
        hideTip();
        render(true);
      });
    });

    function setChartMode(mode) {
      if (!mode || mode === state.mode) return;
      state.mode = mode;
      modeBtns.forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.chartMode === mode)); });
      state.active = -1;
      hideTip();
      render(true);
    }

    modeBtns.forEach(function (btn) {
      btn.addEventListener('click', function () { setChartMode(btn.dataset.chartMode); });
    });

    seriesBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var key = btn.dataset.seriesToggle;
        if (key === 'in') {
          if (state.showIn && !state.showOut) { state.showOut = true; }
          else { state.showIn = !state.showIn; }
        } else {
          if (state.showOut && !state.showIn) { state.showIn = true; }
          else { state.showOut = !state.showOut; }
        }
        seriesBtns.forEach(function (b) {
          var on = b.dataset.seriesToggle === 'in' ? state.showIn : state.showOut;
          b.setAttribute('aria-pressed', String(on));
        });
        hideTip();
        render(true);
      });
    });

    var raf = 0;
    function onResize() {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(function () {
        if (box.clientWidth !== state.w || box.clientHeight !== state.h) render(false);
      });
    }
    if ('ResizeObserver' in window) new ResizeObserver(onResize).observe(box);
    else window.addEventListener('resize', onResize);

    render(false);
    chartApi = {
      toggleMode: function () { setChartMode(state.mode === 'area' ? 'bar' : 'area'); },
      getMode: function () { return state.mode; }
    };
  }

  /* ---------- 6. ĐĂNG KÝ DỮ LIỆU ĐỘNG VÀO COMMAND PALETTE (Ctrl+K) ---------- */
  if (window.KhoUI && window.KhoUI.registerCommands) {
    window.KhoUI.registerCommands(function () {
      var cmds = [];

      cmds.push({
        group: 'Thao tác nhanh',
        icon: 'plus',
        title: 'Lập phiếu kho',
        sub: canAdjust ? 'Phiếu nhập / xuất / điều chỉnh, lưu ở trạng thái Chờ duyệt' : 'Phiếu nhập / xuất, lưu ở trạng thái Chờ duyệt',
        tag: 'Phiếu kho',
        keywords: 'tao phieu ghi phieu nhap xuat dieu chinh po so kk',
        run: function () { openQuickVoucherDrawer(); }
      });

      cmds.push({
        group: 'Thao tác nhanh',
        icon: 'download',
        title: 'Xuất CSV danh sách giao dịch kho',
        sub: 'Tải về bảng giao dịch đang hiển thị (chuẩn tiếng Việt UTF-8)',
        tag: 'CSV',
        keywords: 'xuat csv download tai file bao cao excel',
        run: function () { exportVisibleCsv(); }
      });

      if (chartApi) {
        var nextMode = chartApi.getMode() === 'area' ? 'Cột đôi' : 'Đường vùng';
        cmds.push({
          group: 'Thao tác nhanh',
          icon: 'chart',
          title: 'Chuyển biểu đồ nhập/xuất sang dạng ' + nextMode,
          sub: 'Đổi góc nhìn trực quan trên biểu đồ §02',
          tag: '§02',
          keywords: 'bieu do chart cot duong area bar',
          run: function () {
            chartApi.toggleMode();
            scrollToCard($('[data-flow]'));
          }
        });
      }

      $$('.rack').forEach(function (b) {
        var z = b.dataset.zone;
        var name = b.dataset.zoneName || '';
        var pct = b.dataset.pct || '';
        cmds.push({
          group: 'Khu lưu trữ kho',
          icon: 'warehouse',
          title: 'Lọc giao dịch Khu ' + z + ' — ' + name,
          sub: 'Kệ ' + (b.dataset.racks || '') + ' · Đang lấp đầy ' + pct + '%',
          tag: 'Khu ' + z,
          keywords: 'khu ' + z + ' ' + name + ' ' + (b.dataset.racks || ''),
          run: function () {
            filterState.zone = z;
            applyMovesFilter();
            scrollToCard(document.getElementById('moves-card'));
          }
        });
      });

      $$('[data-alert-item]').forEach(function (li) {
        var isLow = li.dataset.alertItem === 'low';
        var sku = li.dataset.sku || '';
        var name = li.dataset.name || '';
        cmds.push({
          group: 'Cảnh báo & SKU cần xử lý',
          icon: isLow ? 'alert' : 'hourglass',
          title: name + ' (' + sku + ')',
          sub: isLow
            ? 'Tồn ' + li.dataset.qty + '/' + li.dataset.min + ' ' + (li.dataset.unit || '') + ' — Mở đề xuất nhập bù'
            : 'Lô ' + (li.dataset.lot || '') + ' · Còn ' + (li.dataset.days || '') + ' ngày HSD',
          tag: isLow ? 'Sắp hết' : 'Hạn dùng',
          keywords: sku + ' ' + name + ' ' + (li.dataset.lot || '') + ' canh bao',
          run: function () { openAlertDrawer(li); }
        });
      });

      getRows().forEach(function (r) {
        var d = r.dataset;
        var meta = MV_META[d.type] || MV_META.in;
        cmds.push({
          group: 'Phiếu biến động gần đây',
          icon: meta.icon,
          title: d.code + ' · ' + d.product,
          sub: meta.label + ' ' + (parseInt(d.qty, 10) > 0 ? '+' + d.qty : d.qty) + ' tại kệ ' + d.loc + ' (' + d.ref + ')',
          tag: d.loc,
          keywords: d.code + ' ' + d.ref + ' ' + d.sku + ' ' + d.product + ' ' + d.loc,
          run: function () {
            scrollToCard(document.getElementById('moves-card'));
            openMovementDrawer(r);
          }
        });
      });

      return cmds;
    });
  }

  initFlowChart();
  applyMovesFilter();
})();
