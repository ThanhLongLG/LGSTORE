/* =====================================================================
   index.js · Trang tổng quan KHO.CTRL
   1. Lọc bảng phiếu nhập xuất theo khu kệ & nghiệp vụ
   2. Biểu đồ đường vùng SVG (Monotone Cubic Spline) + Tooltip + 7/14 ngày
   3. Tab Mặt hàng cần xử lý
   ===================================================================== */
(function () {
  'use strict';

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var fmt = new Intl.NumberFormat('vi-VN');
  var reduceMQ = window.matchMedia('(prefers-reduced-motion: reduce)');

  /* ---------- 1. Bảng giao dịch: lọc theo khu kệ và theo loại ---------- */
  var moves = $('[data-moves]'), racks = $('.racks'), note = $('[data-zone-note]'), clear = $('[data-zone-clear]');
  if (moves && racks && note && clear) {
    var rackBtns = $$('.rack'), typeBtns = $$('button[data-type]', moves), rows = $$('tbody tr', moves);
    var defaultNote = note.textContent, zone = null, type = 'all';

    var applyFilter = function () {
      var shown = 0, inZone = 0, info = defaultNote;
      rows.forEach(function (r) {
        var z = !zone || r.dataset.zone === zone;
        var ok = z && (type === 'all' || r.dataset.type === type);
        r.hidden = !ok;
        if (z) inZone++;
        if (ok) shown++;
      });
      rackBtns.forEach(function (b) {
        var on = b.dataset.zone === zone;
        b.setAttribute('aria-pressed', String(on));
        if (on) info = b.dataset.info + (inZone ? ' Có ' + inZone + ' giao dịch gần đây, xem ở bảng bên dưới.' : ' Chưa có giao dịch gần đây.');
      });
      racks.classList.toggle('has-pick', !!zone);
      note.textContent = info;
      clear.hidden = !zone;
      $('[data-moves-zone]').textContent = zone ? ' · Khu ' + zone : '';
      $('[data-moves-empty]').hidden = shown > 0;
    };

    rackBtns.forEach(function (b) {
      b.addEventListener('click', function () { zone = zone === b.dataset.zone ? null : b.dataset.zone; applyFilter(); });
    });
    clear.addEventListener('click', function () { zone = null; applyFilter(); if (rackBtns[0]) rackBtns[0].focus(); });
    typeBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        type = b.dataset.type;
        typeBtns.forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
        applyFilter();
      });
    });
  }

  /* ---------- 2. Biểu đồ đường vùng SVG mượt (Spline Area Chart) ---------- */
  function initSplineChart() {
    var root = $('[data-flow]');
    if (!root) return;
    var box = $('[data-chart]', root);
    var tip = $('[data-flow-tip]', root);
    var dataEl = $('[data-flow-json]', root);
    if (!box || !tip || !dataEl) return;

    var rawData = [];
    try { rawData = JSON.parse(dataEl.textContent || '[]'); } catch (e) { return; }
    if (!rawData.length) return;

    var NS = 'http://www.w3.org/2000/svg';
    var rangeBtns = $$('[data-range]', root);
    var sumInEl = $('[data-sum-in]', root);
    var sumOutEl = $('[data-sum-out]', root);
    var sumNetEl = $('[data-sum-net]', root);

    var initRange = 14;
    rangeBtns.forEach(function (b) {
      if (b.getAttribute('aria-pressed') === 'true') initRange = +b.dataset.range || 14;
    });

    var state = { range: initRange, active: -1, geo: null, w: 0, h: 0 };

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

    function monotoneSpline(pts) {
      var n = pts.length;
      if (!n) return '';
      if (n === 1) return 'M' + pts[0].x.toFixed(1) + ' ' + pts[0].y.toFixed(1);
      if (n === 2) return 'M' + pts[0].x.toFixed(1) + ' ' + pts[0].y.toFixed(1) + ' L' + pts[1].x.toFixed(1) + ' ' + pts[1].y.toFixed(1);

      var dx = [], dy = [], m = [], c1 = [];
      for (var i = 0; i < n - 1; i++) {
        dx[i] = pts[i + 1].x - pts[i].x;
        dy[i] = pts[i + 1].y - pts[i].y;
        m[i] = dy[i] / (dx[i] || 1);
      }
      c1[0] = m[0];
      for (var j = 1; j < n - 1; j++) {
        if (m[j - 1] * m[j] <= 0) {
          c1[j] = 0;
        } else {
          var common = dx[j - 1] + dx[j];
          c1[j] = (3 * common) / ((common + dx[j]) / m[j - 1] + (common + dx[j - 1]) / m[j]);
        }
      }
      c1[n - 1] = m[n - 2];

      var d = 'M' + pts[0].x.toFixed(1) + ' ' + pts[0].y.toFixed(1);
      for (var k = 0; k < n - 1; k++) {
        var step = dx[k] / 3;
        var cp1x = pts[k].x + step;
        var cp1y = pts[k].y + c1[k] * step;
        var cp2x = pts[k + 1].x - step;
        var cp2y = pts[k + 1].y - c1[k + 1] * step;
        d += ' C' + cp1x.toFixed(1) + ' ' + cp1y.toFixed(1) + ', ' +
             cp2x.toFixed(1) + ' ' + cp2y.toFixed(1) + ', ' +
             pts[k + 1].x.toFixed(1) + ' ' + pts[k + 1].y.toFixed(1);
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
      var sumIn = 0, sumOut = 0;
      items.forEach(function (it) { sumIn += +it.in; sumOut += +it.out; });
      var net = sumIn - sumOut;
      if (sumInEl) sumInEl.textContent = '+' + fmt.format(sumIn);
      if (sumOutEl) sumOutEl.textContent = '−' + fmt.format(sumOut);
      if (sumNetEl) {
        sumNetEl.textContent = (net > 0 ? '+' : net < 0 ? '−' : '') + fmt.format(Math.abs(net));
        sumNetEl.classList.toggle('is-neg', net < 0);
      }
    }

    function render(animate) {
      var w = box.clientWidth, h = box.clientHeight;
      if (!w || !h) return;
      state.w = w; state.h = h;

      var items = getSlice(), n = items.length;
      var pad = { t: 16, r: 18, b: 34, l: 44 };
      var peak = 1;
      items.forEach(function (it) { peak = Math.max(peak, +it.in, +it.out); });
      var step = niceStep(peak / 4);
      var yMax = Math.ceil((peak * 1.1) / step) * step;

      var iw = Math.max(10, w - pad.l - pad.r);
      var ih = Math.max(10, h - pad.t - pad.b);
      var base = pad.t + ih;

      var X = function (i) { return pad.l + (n > 1 ? (i * iw) / (n - 1) : iw / 2); };
      var Y = function (v) { return pad.t + ih - (v / yMax) * ih; };

      svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
      while (svg.firstChild) svg.removeChild(svg.firstChild);

      var defs = el('defs', {}, svg);
      var gradIn = el('linearGradient', { id: 'flow-grad-in', x1: '0', y1: '0', x2: '0', y2: '1' }, defs);
      el('stop', { offset: '0%', 'stop-color': 'var(--series-in)', 'stop-opacity': '0.16' }, gradIn);
      el('stop', { offset: '100%', 'stop-color': 'var(--series-in)', 'stop-opacity': '0.0' }, gradIn);

      var gradOut = el('linearGradient', { id: 'flow-grad-out', x1: '0', y1: '0', x2: '0', y2: '1' }, defs);
      el('stop', { offset: '0%', 'stop-color': 'var(--series-out)', 'stop-opacity': '0.11' }, gradOut);
      el('stop', { offset: '100%', 'stop-color': 'var(--series-out)', 'stop-opacity': '0.0' }, gradOut);

      var grid = el('g', { 'class': 'chart-grid' }, svg);
      var axis = el('g', { 'class': 'chart-axis' }, svg);
      for (var v = 0; v <= yMax; v += step) {
        var gy = Math.round(Y(v)) + 0.5;
        el('line', { x1: pad.l, x2: w - pad.r, y1: gy, y2: gy, 'class': v === 0 ? 'is-base' : '' }, grid);
        el('text', { x: pad.l - 10, y: gy + 4, 'text-anchor': 'end' }, axis).textContent = fmt.format(v);
      }

      var stepPx = n > 1 ? iw / (n - 1) : iw;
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
      var dIn = monotoneSpline(ptsIn);
      var dOut = monotoneSpline(ptsOut);
      var closeArea = ' L' + X(n - 1).toFixed(1) + ' ' + base.toFixed(1) + ' L' + X(0).toFixed(1) + ' ' + base.toFixed(1) + ' Z';

      var areaOut = el('path', { d: dOut + closeArea, fill: 'url(#flow-grad-out)', 'class': 'chart-area' }, svg);
      var areaIn = el('path', { d: dIn + closeArea, fill: 'url(#flow-grad-in)', 'class': 'chart-area' }, svg);
      var lineOut = el('path', { d: dOut, 'class': 'chart-line chart-line--out' }, svg);
      var lineIn = el('path', { d: dIn, 'class': 'chart-line chart-line--in' }, svg);

      var dotsGroup = el('g', {}, svg);
      for (var m = 0; m < n; m++) {
        el('circle', { cx: ptsOut[m].x.toFixed(1), cy: ptsOut[m].y.toFixed(1), r: '3.2', 'class': 'chart-dot chart-dot--out' }, dotsGroup);
        el('circle', { cx: ptsIn[m].x.toFixed(1), cy: ptsIn[m].y.toFixed(1), r: '3.4', 'class': 'chart-dot chart-dot--in' }, dotsGroup);
      }

      var hov = el('g', { 'class': 'chart-hover' }, svg);
      var guide = el('line', { y1: pad.t, y2: base, 'class': 'chart-guide' }, hov);
      var haloOut = el('circle', { r: '9', 'class': 'chart-halo--out' }, hov);
      var haloIn = el('circle', { r: '9', 'class': 'chart-halo--in' }, hov);
      var focOut = el('circle', { r: '4.8', 'class': 'chart-focus--out' }, hov);
      var focIn = el('circle', { r: '4.8', 'class': 'chart-focus--in' }, hov);

      var hit = el('rect', { x: pad.l - 14, y: 0, width: iw + 28, height: base + 10, 'class': 'chart-hit' }, svg);

      state.geo = {
        X: X, Y: Y, n: n, items: items, pad: pad, iw: iw,
        ptsIn: ptsIn, ptsOut: ptsOut, xLabels: xLabels,
        guide: guide, haloIn: haloIn, haloOut: haloOut, focIn: focIn, focOut: focOut
      };

      hit.addEventListener('pointermove', onPointer);
      hit.addEventListener('pointerdown', onPointer);
      hit.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') hideTip(); });

      updateTotals(items);

      /* Khi chuyển tab 7/14 ngày: cập nhật mượt trong 420ms, không tự chạy vô tận */
      if (animate && !reduceMQ.matches) {
        [areaIn, areaOut, lineIn, lineOut, dotsGroup].forEach(function (g) {
          g.style.opacity = '0';
          g.style.transition = 'none';
          void g.getBoundingClientRect();
          g.style.transition = 'opacity 360ms cubic-bezier(.2, .8, .2, 1)';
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
        '<span class="flow__tip-row"><span class="flow__tip-label"><i class="flow__tip-dot flow__tip-dot--in"></i>Nhập kho</span><b>+' + fmt.format(inVal) + '</b></span>' +
        '<span class="flow__tip-row"><span class="flow__tip-label"><i class="flow__tip-dot flow__tip-dot--out"></i>Xuất kho</span><b>−' + fmt.format(outVal) + '</b></span>' +
        '<span class="flow__tip-row flow__tip-net"><span class="flow__tip-label">Chênh lệch</span><b class="' + netCls + '">' + netStr + '</b></span>';
      tip.hidden = false;

      var tw = tip.offsetWidth, th = tip.offsetHeight;
      var left = Math.min(Math.max(x, tw / 2 + 8), state.w - tw / 2 - 8);
      var topY = Math.min(yi, yo);
      var below = topY - th - 14 < 0;
      tip.classList.toggle('is-below', below);
      tip.style.left = left + 'px';
      tip.style.top = (below ? Math.max(yi, yo) : topY) + 'px';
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
      var i = g.n > 1 ? Math.round(((x - g.pad.l) / g.iw) * (g.n - 1)) : 0;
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

    var raf = 0;
    function onResize() {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(function () {
        if (box.clientWidth !== state.w || box.clientHeight !== state.h) render(false);
      });
    }
    if ('ResizeObserver' in window) new ResizeObserver(onResize).observe(box);
    else window.addEventListener('resize', onResize);

    /* Trạng thái đầu tiên hiển thị tĩnh tức thì (motion.md: A chart stays still) */
    render(false);
  }

  /* ---------- 3. Tab "Mặt hàng cần xử lý" ---------- */
  var tabs = $$('[data-tabs] [role="tab"]');
  function selectTab(i) {
    tabs.forEach(function (t, j) {
      var on = i === j;
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      var panel = document.getElementById(t.getAttribute('aria-controls'));
      if (!panel) return;
      panel.hidden = !on;
      if (on && !reduceMQ.matches) {
        panel.classList.remove('is-entering');
        void panel.offsetWidth;
        panel.classList.add('is-entering');
      }
    });
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () { selectTab(i); });
    t.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
      e.preventDefault();
      var next = 1 - i;
      selectTab(next);
      tabs[next].focus();
    });
  });

  initSplineChart();
})();
