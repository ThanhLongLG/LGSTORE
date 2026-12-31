/* =====================================================================
   index.js · Trang tổng quan KHO.CTRL
   1. Bảng giao dịch: lọc theo loại và từ khóa không dấu, sắp xếp cột, mật độ dòng, xuất CSV
   2. Ngăn kéo xem chi tiết một giao dịch hoặc một mặt hàng sắp hết
   3. Thẻ KPI cuộn tới phần tương ứng
   4. Biểu đồ SVG nhập xuất (đường / cột), bật tắt từng chuỗi
   5. Thêm lệnh vào bảng lệnh (Ctrl+K)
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
    escapeHtml: function (s) { return String(s || ''); },
    enhanceSelect: function () {}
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

  /* ---------- 1. BẢNG GIAO DỊCH, BỘ LỌC & XUẤT CSV (§04) ---------- */
  var movesSec = $('[data-moves]');
  var tbody = $('[data-moves-tbody]', movesSec);
  var tableEl = $('[data-moves-table]', movesSec);

  var MV_META = {
    in:  { label: 'Nhập', icon: 'in' },
    out: { label: 'Xuất', icon: 'out' },
    adj: { label: 'Điều chỉnh', icon: 'adjust' }
  };

  var filterState = {
    type: 'all',
    query: '',
    sortKey: 'order',
    sortDir: 'desc'
  };

  function getRows() {
    return tbody ? $$('tr', tbody) : [];
  }

  function applyMovesFilter() {
    if (!movesSec || !tbody) return;
    var rows = getRows();
    var typeBtns = $$('button[data-type]', movesSec);
    var searchInput = $('[data-moves-search]', movesSec);
    var searchClear = $('[data-moves-search-clear]', movesSec);
    var chipsBox = $('[data-moves-chips]', movesSec);
    var countEl = $('[data-moves-count]', movesSec);
    var emptyEl = $('[data-moves-empty]', movesSec);

    var qNorm = ui.normalizeVN(filterState.query);
    var shown = 0;

    rows.forEach(function (r) {
      var matchType = filterState.type === 'all' || r.dataset.type === filterState.type;
      var matchQuery = true;
      if (qNorm) {
        var hay = ui.normalizeVN(
          (r.dataset.product || '') + ' ' +
          (r.dataset.sku || '') + ' ' +
          (r.dataset.code || '') + ' ' +
          (r.dataset.ref || '')
        );
        matchQuery = qNorm.split(/\s+/).every(function (tok) { return hay.indexOf(tok) > -1; });
      }
      var ok = matchType && matchQuery;
      r.hidden = !ok;
      if (ok) shown++;
    });

    typeBtns.forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.dataset.type === filterState.type));
    });

    if (searchClear) searchClear.hidden = !filterState.query;
    if (searchInput && searchInput.value !== filterState.query) searchInput.value = filterState.query;
    if (countEl) {
      countEl.textContent = shown === rows.length
        ? rows.length + ' dòng'
        : shown + '/' + rows.length + ' dòng';
    }
    if (emptyEl) emptyEl.hidden = shown > 0;

    // Vẽ chip bộ lọc đang bật
    if (chipsBox) {
      var chipsHtml = '';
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
    var lines = [['Mã phiếu', 'Mã đơn', 'Loại', 'Sản phẩm', 'Mã sản phẩm', 'Số lượng', 'Tồn sau đó', 'Thời điểm']];
    visible.forEach(function (r) {
      var t = (MV_META[r.dataset.type] && MV_META[r.dataset.type].label) || r.dataset.type;
      lines.push([
        r.dataset.code || '',
        r.dataset.ref || '',
        t,
        r.dataset.product || '',
        r.dataset.sku || '',
        r.dataset.qty || '0',
        r.dataset.balance || '',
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
    a.download = 'kho-ctrl-giao-dich.csv';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 400);
    ui.toast('Đã xuất ' + visible.length + ' dòng ra file CSV.', 'ok');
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
        if (kind === 'type') filterState.type = 'all';
        else if (kind === 'query') filterState.query = '';
        applyMovesFilter();
      });
    }

    var resetBtn = $('[data-moves-reset]', movesSec);
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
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

  /* ---------- 2. NGĂN KÉO XEM CHI TIẾT (DRAWER) ---------- */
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

    if (drawerEyebrow) drawerEyebrow.textContent = opts.eyebrow || whCode;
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
          '<button class="copy-pill" type="button" data-copy-val="' + ui.escapeHtml(d.sku) + '" data-copy-lbl="mã sản phẩm">' +
            '<span>' + ui.escapeHtml(d.sku) + '</span><svg class="icon" aria-hidden="true"><use href="#i-copy"/></svg>' +
          '</button>' +
        '</div>' +
      '</div>' +
      '<dl class="wb-grid">' +
        '<div><dt>Theo đơn</dt><dd class="mono">' + ui.escapeHtml(d.ref || 'Không có') + '</dd></div>' +
        '<div><dt>Tồn sau đó</dt><dd class="mono">' + ui.escapeHtml(d.balance) + '</dd></div>' +
        '<div><dt>Thời điểm duyệt</dt><dd class="mono">' + ui.escapeHtml(d.time) + '</dd></div>' +
        '<div><dt>Người duyệt</dt><dd>' + ui.escapeHtml(d.by) + '</dd></div>' +
      '</dl>';

    var footHtml =
      '<button class="btn btn--ghost" type="button" data-drawer-close-btn>Đóng</button>' +
      '<a class="btn btn--primary" href="' + ui.escapeHtml(d.url) + '">Mở phiếu</a>';

    openDrawer({
      eyebrow: whCode + ' · Phiếu ' + d.code,
      title: 'Chi tiết biến động kho',
      bodyHtml: bodyHtml,
      footHtml: footHtml,
      onMount: function (rootEl) {
        $$('[data-copy-val]', rootEl).forEach(function (btn) {
          btn.addEventListener('click', function () {
            ui.copyText(btn.dataset.copyVal, btn.dataset.copyLbl);
          });
        });
        var cb = $('[data-drawer-close-btn]', rootEl);
        if (cb) cb.addEventListener('click', function () { closeDrawer(true); });
      }
    });
  }

  function openAlertDrawer(itemEl) {
    if (!itemEl) return;
    var d = itemEl.dataset;
    var qty = parseInt(d.qty || '0', 10);
    var min = parseInt(d.min || '0', 10);
    var unit = ui.escapeHtml(d.unit);
    var sku = ui.escapeHtml(d.sku);

    openDrawer({
      eyebrow: 'Hàng sắp hết · ' + d.sku,
      title: d.name,
      bodyHtml:
        '<div class="wb-ticket">' +
          '<div class="wb-ticket__top">' +
            '<span class="tag tag--danger">' + (qty === 0 ? 'Đã hết hàng' : 'Dưới mức tối thiểu') + '</span>' +
            '<span class="wb-ticket__barcode" aria-hidden="true"></span>' +
          '</div>' +
          '<div class="wb-ticket__main">' +
            '<strong class="wb-ticket__name">Tồn hiện tại: ' + fmt.format(qty) + ' ' + unit + '</strong>' +
          '</div>' +
          '<div class="copy-row">' +
            '<button class="copy-pill" type="button" data-copy-val="' + sku + '" data-copy-lbl="mã sản phẩm">' +
              '<span>' + sku + '</span><svg class="icon" aria-hidden="true"><use href="#i-copy"/></svg>' +
            '</button>' +
          '</div>' +
        '</div>' +
        '<dl class="wb-grid">' +
          '<div><dt>Mức tối thiểu</dt><dd class="mono">' + fmt.format(min) + ' ' + unit + '</dd></div>' +
          '<div><dt>Còn thiếu</dt><dd class="mono">' + fmt.format(min - qty) + ' ' + unit + '</dd></div>' +
        '</dl>',
      footHtml:
        '<a class="btn btn--ghost" href="' + ui.escapeHtml(d.url) + '">Xem sản phẩm</a>' +
        '<a class="btn btn--primary" href="' + ui.escapeHtml(dashEl.dataset.purchaseUrl) + '">Tạo đơn mua</a>',
      onMount: function (rootEl) {
        $$('[data-copy-val]', rootEl).forEach(function (b) {
          b.addEventListener('click', function () { ui.copyText(b.dataset.copyVal, b.dataset.copyLbl); });
        });
      }
    });
  }

  /* Gắn sự kiện click / Enter trên bảng giao dịch & danh sách cảnh báo */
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

  /* ---------- 3. THẺ KPI CUỘN TỚI PHẦN TƯƠNG ỨNG ---------- */
  function handleJump(targetKey) {
    if (targetKey === 'low') {
      scrollToCard(document.getElementById('alerts-card'));
    } else if (targetKey === 'flow') {
      scrollToCard(document.getElementById('flow-card'));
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

  /* ---------- 4. BIỂU ĐỒ SVG ĐA CHẾ ĐỘ (ĐƯỜNG VÙNG SPLINE & CỘT ĐÔI) ---------- */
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

  /* ---------- 5. ĐĂNG KÝ DỮ LIỆU ĐỘNG VÀO COMMAND PALETTE (Ctrl+K) ---------- */
  if (window.KhoUI && window.KhoUI.registerCommands) {
    window.KhoUI.registerCommands(function () {
      var cmds = [];

      cmds.push({
        group: 'Thao tác nhanh',
        icon: 'plus',
        title: 'Lập phiếu nhập kho',
        sub: 'Phiếu ở trạng thái Chờ duyệt, tồn kho chỉ đổi khi được duyệt',
        tag: 'Phiếu kho',
        keywords: 'tao lap phieu nhap kho',
        run: function () { window.location.href = dashEl.dataset.importUrl; }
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

      $$('[data-alert-item]').forEach(function (li) {
        var d = li.dataset;
        cmds.push({
          group: 'Hàng sắp hết',
          icon: 'alert',
          title: d.name + ' (' + d.sku + ')',
          sub: 'Tồn ' + d.qty + '/' + d.min + ' ' + d.unit,
          tag: 'Sắp hết',
          keywords: d.sku + ' ' + d.name + ' canh bao',
          run: function () { openAlertDrawer(li); }
        });
      });

      getRows().forEach(function (r) {
        var d = r.dataset;
        var meta = MV_META[d.type] || MV_META.in;
        cmds.push({
          group: 'Biến động kho gần đây',
          icon: meta.icon,
          title: d.code + ' · ' + d.product,
          sub: meta.label + ' ' + (parseInt(d.qty, 10) > 0 ? '+' + d.qty : d.qty) + (d.ref ? ' (' + d.ref + ')' : ''),
          tag: meta.label,
          keywords: d.code + ' ' + d.ref + ' ' + d.sku + ' ' + d.product,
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
