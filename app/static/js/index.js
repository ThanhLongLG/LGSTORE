/* =====================================================================
   index.js — CHỈ dành cho trang Tổng quan.
   1. Hiệu ứng xuất hiện (stagger) khi cuộn tới
   2. Đếm số KPI
   3. Biểu đồ nhập/xuất SVG thuần (tooltip, bàn phím, 7/14 ngày)
   4. Tab cảnh báo kho
   5. 3D tilt + ánh sáng viền (chỉ desktop có chuột)
   Tôn trọng prefers-reduced-motion.
   ===================================================================== */
(function () {
  'use strict';

  var reduceMQ = window.matchMedia('(prefers-reduced-motion: reduce)');
  var tiltMQ = window.matchMedia('(hover: hover) and (pointer: fine) and (min-width: 1024px)');
  var fmt = new Intl.NumberFormat('vi-VN');
  function reduced() { return reduceMQ.matches; }
  function onMQChange(mq, fn) {
    if (mq.addEventListener) mq.addEventListener('change', fn);
    else if (mq.addListener) mq.addListener(fn);
  }

  /* ------------------------------------------------------------------
     DỮ LIỆU MẪU — 14 ngày gần nhất (22/11 → 05/12/2026)
     ------------------------------------------------------------------ */
  var DATA = {
    labels: ['22/11', '23/11', '24/11', '25/11', '26/11', '27/11', '28/11',
             '29/11', '30/11', '01/12', '02/12', '03/12', '04/12', '05/12'],
    days:   ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7',
             'CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'],
    inbound:  [110, 420, 380, 510, 460, 530, 300, 95, 480, 610, 520, 560, 590, 340],
    outbound: [150, 360, 410, 450, 500, 470, 390, 140, 520, 540, 600, 580, 610, 420]
  };

  /* ------------------------------------------------------------------
     1. ĐẾM SỐ
     ------------------------------------------------------------------ */
  function countUp(el) {
    if (el.getAttribute('data-counted')) return;
    el.setAttribute('data-counted', '1');
    var target = parseFloat(el.getAttribute('data-count')) || 0;
    var finalText = fmt.format(target);
    el.style.minWidth = finalText.length + 'ch';      // tránh xô lệch bố cục khi đếm
    if (reduced()) { el.textContent = finalText; return; }

    var duration = 1300, start = null;
    el.textContent = fmt.format(0);
    function frame(now) {
      if (start === null) start = now;
      var p = Math.min((now - start) / duration, 1);
      var eased = 1 - Math.pow(1 - p, 4);
      el.textContent = p < 1 ? fmt.format(Math.round(target * eased)) : finalText;
      if (p < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  /* ------------------------------------------------------------------
     3. BIỂU ĐỒ NHẬP / XUẤT (SVG)
     ------------------------------------------------------------------ */
  function createChart(root) {
    var NS = 'http://www.w3.org/2000/svg';
    var box = root.querySelector('[data-chart]');
    var tip = box.querySelector('.chart__tip');
    var live = root.querySelector('[data-chart-live]');
    var table = root.querySelector('[data-chart-table]');
    var sums = {
      inb: root.querySelector('[data-sum="in"]'),
      outb: root.querySelector('[data-sum="out"]'),
      net: root.querySelector('[data-sum="net"]')
    };
    var rangeBtns = root.querySelectorAll('[data-range]');
    var state = { range: 7, started: false, active: -1, geo: null, w: 0, h: 0 };

    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('class', 'chart__svg');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    box.insertBefore(svg, box.firstChild);

    function el(name, attrs, parent) {
      var node = document.createElementNS(NS, name);
      for (var k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) node.setAttribute(k, attrs[k]);
      if (parent) parent.appendChild(node);
      return node;
    }
    function niceStep(raw) {
      var pow = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
      var n = raw / pow;
      return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * pow;
    }
    function signed(n) { return (n > 0 ? '+' : n < 0 ? '−' : '') + fmt.format(Math.abs(n)); }
    function slice() {
      var s = DATA.labels.length - state.range;
      return {
        labels: DATA.labels.slice(s), days: DATA.days.slice(s),
        inb: DATA.inbound.slice(s), outb: DATA.outbound.slice(s)
      };
    }

    function render(animate) {
      var w = box.clientWidth, h = box.clientHeight;
      if (!w || !h) return;
      state.w = w; state.h = h;

      var d = slice(), n = d.labels.length;
      var pad = { t: 14, r: 14, b: 30, l: 44 };
      var max = Math.max.apply(null, d.inb.concat(d.outb));
      var step = niceStep(max / 4);
      var yMax = Math.ceil((max * 1.06) / step) * step;
      var iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, base = pad.t + ih;
      var X = function (i) { return pad.l + (n > 1 ? (i * iw) / (n - 1) : iw / 2); };
      var Y = function (v) { return pad.t + ih - (v / yMax) * ih; };

      svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
      while (svg.firstChild) svg.removeChild(svg.firstChild);

      // defs: hatch fill + mask vẽ dần cho đường nét đứt
      var defs = el('defs', {}, svg);
      var pat = el('pattern', { id: 'io-hatch', width: 6, height: 6, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' }, defs);
      el('line', { x1: 0, y1: 0, x2: 0, y2: 6, 'class': 'chart__hatch' }, pat);
      var mask = el('mask', { id: 'io-out-mask', maskUnits: 'userSpaceOnUse', x: 0, y: 0, width: w, height: h }, defs);

      // lưới + trục
      var grid = el('g', { 'class': 'chart__grid' }, svg);
      var axis = el('g', { 'class': 'chart__axis' }, svg);
      for (var v = 0; v <= yMax; v += step) {
        var gy = Math.round(Y(v)) + 0.5;
        el('line', { x1: pad.l, x2: w - pad.r, y1: gy, y2: gy, 'class': v === 0 ? 'is-base' : '' }, grid);
        el('text', { x: pad.l - 8, y: gy + 3.5, 'text-anchor': 'end' }, axis).textContent = fmt.format(v);
      }
      var every = n > 1 && iw / (n - 1) < 46 ? 2 : 1;
      for (var i = 0; i < n; i++) {
        if ((n - 1 - i) % every !== 0) continue;
        var tx = Math.round(X(i)) + 0.5;
        el('line', { x1: tx, x2: tx, y1: base, y2: base + 5, 'class': 'is-tick' }, grid);
        var anchor = i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle';
        el('text', { x: X(i) + (i === 0 ? -4 : i === n - 1 ? 4 : 0), y: h - 8, 'text-anchor': anchor }, axis).textContent = d.labels[i];
      }

      // đường dữ liệu
      function pathOf(arr) {
        return arr.map(function (val, k) { return (k ? 'L' : 'M') + X(k).toFixed(1) + ' ' + Y(val).toFixed(1); }).join(' ');
      }
      var inD = pathOf(d.inb), outD = pathOf(d.outb);
      var area = el('path', { d: inD + ' L' + X(n - 1).toFixed(1) + ' ' + base + ' L' + X(0).toFixed(1) + ' ' + base + ' Z', fill: 'url(#io-hatch)', 'class': 'chart__area' }, svg);
      var maskPath = el('path', { d: outD, fill: 'none', stroke: '#fff', 'stroke-width': 10, 'stroke-linejoin': 'round', 'stroke-linecap': 'square' }, mask);
      el('path', { d: outD, 'class': 'chart__line chart__line--out', mask: 'url(#io-out-mask)' }, svg);
      var inLine = el('path', { d: inD, 'class': 'chart__line chart__line--in' }, svg);

      // điểm: Nhập = vuông, Xuất = thoi (không phân biệt chỉ bằng màu)
      var pts = el('g', { 'class': 'chart__pts' }, svg);
      for (var j = 0; j < n; j++) {
        var px = X(j), pyi = Y(d.inb[j]), pyo = Y(d.outb[j]);
        el('rect', { x: px - 3, y: pyi - 3, width: 6, height: 6, 'class': 'chart__pt--in' }, pts);
        el('rect', { x: px - 3, y: pyo - 3, width: 6, height: 6, transform: 'rotate(45 ' + px + ' ' + pyo + ')', 'class': 'chart__pt--out' }, pts);
      }

      // lớp hover
      var hov = el('g', { 'class': 'chart__hover' }, svg);
      var guide = el('line', { y1: pad.t, y2: base, 'class': 'chart__guide' }, hov);
      var hIn = el('rect', { width: 10, height: 10, 'class': 'chart__pt--in chart__pt--focus' }, hov);
      var hOut = el('rect', { width: 10, height: 10, 'class': 'chart__pt--out chart__pt--focus' }, hov);
      var hit = el('rect', { x: pad.l - 12, y: 0, width: iw + 24, height: base, 'class': 'chart__hit' }, svg);

      state.geo = { X: X, Y: Y, n: n, d: d, pad: pad, iw: iw, guide: guide, hIn: hIn, hOut: hOut };
      hit.addEventListener('pointermove', onPointer);
      hit.addEventListener('pointerdown', onPointer);
      hit.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') hide(); });

      if (state.active >= n) state.active = n - 1;
      if (box.classList.contains('is-hover') && state.active >= 0) show(state.active, false);

      updateSums(d);
      updateTable(d);
      if (animate && !reduced()) play(inLine, maskPath, area, pts);
    }

    // Vẽ dần theo path (stroke-dashoffset); đường nét đứt được lộ ra qua mask.
    function play(line, maskPath, area, pts) {
      [line, maskPath].forEach(function (p) {
        var L = p.getTotalLength();
        p.style.transition = 'none';
        p.style.strokeDasharray = L + ' ' + L;
        p.style.strokeDashoffset = String(L);
      });
      area.style.opacity = '0';
      pts.style.opacity = '0';
      svg.getBoundingClientRect(); // reflow
      requestAnimationFrame(function () {
        line.style.transition = 'stroke-dashoffset 1.15s cubic-bezier(.65,0,.35,1)';
        maskPath.style.transition = 'stroke-dashoffset 1.15s cubic-bezier(.65,0,.35,1) .18s';
        line.style.strokeDashoffset = '0';
        maskPath.style.strokeDashoffset = '0';
        area.style.transition = 'opacity .6s ease .7s';
        area.style.opacity = '';
        pts.style.transition = 'opacity .4s ease 1s';
        pts.style.opacity = '';
      });
    }

    function row(label, value, neg) {
      return '<span class="chart__tip-row"><span>' + label + '</span><b' + (neg ? ' class="is-neg"' : '') + '>' + value + '</b></span>';
    }

    function show(i, announce) {
      var g = state.geo;
      if (!g) return;
      state.active = i;
      var x = g.X(i), inb = g.d.inb[i], outb = g.d.outb[i];
      var yi = g.Y(inb), yo = g.Y(outb), net = inb - outb;

      g.guide.setAttribute('x1', x); g.guide.setAttribute('x2', x);
      g.hIn.setAttribute('x', x - 5); g.hIn.setAttribute('y', yi - 5);
      g.hOut.setAttribute('x', x - 5); g.hOut.setAttribute('y', yo - 5);
      g.hOut.setAttribute('transform', 'rotate(45 ' + x + ' ' + yo + ')');
      box.classList.add('is-hover');

      tip.innerHTML =
        '<span class="chart__tip-date">' + g.d.days[i] + ' · ' + g.d.labels[i] + '</span>' +
        row('Nhập', fmt.format(inb)) + row('Xuất', fmt.format(outb)) + row('Chênh lệch', signed(net), net < 0);
      tip.hidden = false;

      var tw = tip.offsetWidth, th = tip.offsetHeight;
      var left = Math.min(Math.max(x, tw / 2 + 2), state.w - tw / 2 - 2);
      var top = Math.min(yi, yo);
      var below = top - th - 16 < 0;
      tip.classList.toggle('is-below', below);
      tip.style.left = left + 'px';
      tip.style.top = (below ? Math.max(yi, yo) : top) + 'px';

      if (announce && live) {
        live.textContent = g.d.labels[i] + ': nhập ' + fmt.format(inb) + ', xuất ' + fmt.format(outb) + ', chênh lệch ' + signed(net) + '.';
      }
    }

    function hide() {
      box.classList.remove('is-hover');
      tip.hidden = true;
    }

    function onPointer(e) {
      var g = state.geo;
      if (!g) return;
      var rect = svg.getBoundingClientRect();
      var x = e.clientX - rect.left;
      var i = g.n > 1 ? Math.round(((x - g.pad.l) / g.iw) * (g.n - 1)) : 0;
      i = Math.max(0, Math.min(g.n - 1, i));
      if (i !== state.active || !box.classList.contains('is-hover')) show(i, false);
    }

    function updateSums(d) {
      var tIn = d.inb.reduce(function (a, b) { return a + b; }, 0);
      var tOut = d.outb.reduce(function (a, b) { return a + b; }, 0);
      if (sums.inb) sums.inb.textContent = fmt.format(tIn);
      if (sums.outb) sums.outb.textContent = fmt.format(tOut);
      if (sums.net) {
        sums.net.textContent = signed(tIn - tOut);
        sums.net.classList.toggle('is-neg', tIn - tOut < 0);
      }
    }

    // Bảng dữ liệu ẩn cho trình đọc màn hình
    function updateTable(d) {
      if (!table) return;
      var html = '<caption>Số lượng nhập và xuất kho ' + state.range + ' ngày gần nhất</caption>' +
        '<thead><tr><th scope="col">Ngày</th><th scope="col">Nhập</th><th scope="col">Xuất</th></tr></thead><tbody>';
      for (var i = 0; i < d.labels.length; i++) {
        html += '<tr><th scope="row">' + d.labels[i] + '</th><td>' + d.inb[i] + '</td><td>' + d.outb[i] + '</td></tr>';
      }
      table.innerHTML = html + '</tbody>';
    }

    // Bàn phím
    box.addEventListener('keydown', function (e) {
      var g = state.geo;
      if (!g) return;
      var i = state.active < 0 ? g.n - 1 : state.active;
      switch (e.key) {
        case 'ArrowRight': i = Math.min(g.n - 1, i + 1); break;
        case 'ArrowLeft': i = Math.max(0, i - 1); break;
        case 'Home': i = 0; break;
        case 'End': i = g.n - 1; break;
        case 'Escape': hide(); return;
        default: return;
      }
      e.preventDefault();
      show(i, true);
    });
    box.addEventListener('focus', function () {
      if (state.geo) show(state.active < 0 ? state.geo.n - 1 : state.active, true);
    });
    box.addEventListener('blur', hide);
    document.addEventListener('pointerdown', function (e) {
      if (!box.contains(e.target)) hide();
    });

    // Chuyển nhanh 7 / 14 ngày
    rangeBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var r = parseInt(btn.getAttribute('data-range'), 10);
        if (r === state.range) return;
        state.range = r;
        rangeBtns.forEach(function (b) { b.setAttribute('aria-pressed', String(b === btn)); });
        state.active = -1;
        hide();
        state.started = true;
        render(true);
      });
    });

    // Vẽ lại khi đổi kích thước (không animation)
    var rafId = 0;
    function onResize() {
      if (!state.started) return;
      cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(function () {
        if (box.clientWidth !== state.w || box.clientHeight !== state.h) render(false);
      });
    }
    if ('ResizeObserver' in window) new ResizeObserver(onResize).observe(box);
    else window.addEventListener('resize', onResize);

    return {
      root: root,
      start: function () {
        if (state.started) return;
        state.started = true;
        render(true);
      }
    };
  }

  /* ------------------------------------------------------------------
     4. TABS CẢNH BÁO
     ------------------------------------------------------------------ */
  function initTabs() {
    document.querySelectorAll('[data-tabs]').forEach(function (list) {
      var tabs = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));

      function select(idx, focus) {
        tabs.forEach(function (t, i) {
          var on = i === idx;
          t.setAttribute('aria-selected', String(on));
          t.tabIndex = on ? 0 : -1;
          var panel = document.getElementById(t.getAttribute('aria-controls'));
          if (!panel) return;
          panel.hidden = !on;
          if (on && !reduced()) {
            panel.classList.remove('is-entering');
            void panel.offsetWidth;
            panel.classList.add('is-entering');
          }
        });
        list.setAttribute('data-active', String(idx));
        if (focus) tabs[idx].focus();
      }

      tabs.forEach(function (t, i) {
        t.addEventListener('click', function () { select(i, false); });
        t.addEventListener('keydown', function (e) {
          var n = tabs.length, j = null;
          if (e.key === 'ArrowRight') j = (i + 1) % n;
          else if (e.key === 'ArrowLeft') j = (i - 1 + n) % n;
          else if (e.key === 'Home') j = 0;
          else if (e.key === 'End') j = n - 1;
          if (j !== null) { e.preventDefault(); select(j, true); }
        });
      });
    });
  }

  /* ------------------------------------------------------------------
     5. 3D TILT + ÁNH SÁNG VIỀN
     ------------------------------------------------------------------ */
  function initTilt() {
    var items = Array.prototype.slice.call(document.querySelectorAll('.tilt'));

    function reset(el) {
      el.classList.remove('is-tilting');
      el.style.setProperty('--rx', '0deg');
      el.style.setProperty('--ry', '0deg');
    }

    items.forEach(function (el) {
      var max = parseFloat(el.getAttribute('data-tilt')) || 5;
      var rect = null, raf = 0, px = 0.5, py = 0.5;

      ['tilt__sheen', 'tilt__rim'].forEach(function (cls) {
        var s = document.createElement('span');
        s.className = cls;
        s.setAttribute('aria-hidden', 'true');
        el.appendChild(s);
      });

      function apply() {
        raf = 0;
        el.style.setProperty('--rx', ((0.5 - py) * 2 * max).toFixed(2) + 'deg');
        el.style.setProperty('--ry', ((px - 0.5) * 2 * max).toFixed(2) + 'deg');
        el.style.setProperty('--mx', (px * 100).toFixed(1) + '%');
        el.style.setProperty('--my', (py * 100).toFixed(1) + '%');
      }

      el.addEventListener('pointerenter', function (e) {
        if (e.pointerType !== 'mouse' || !tiltMQ.matches || reduced()) return;
        rect = el.getBoundingClientRect();
      });
      el.addEventListener('pointermove', function (e) {
        if (e.pointerType !== 'mouse' || !tiltMQ.matches || reduced()) return;
        if (!rect) rect = el.getBoundingClientRect();
        px = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        py = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
        el.classList.add('is-tilting');
        if (!raf) raf = requestAnimationFrame(apply);
      });
      el.addEventListener('pointerleave', function () {
        if (raf) { cancelAnimationFrame(raf); raf = 0; }
        rect = null;
        reset(el);
      });
    });

    var resetAll = function () { items.forEach(reset); };
    onMQChange(tiltMQ, resetAll);
    onMQChange(reduceMQ, resetAll);
    window.addEventListener('scroll', function () { items.forEach(function (el) { if (el.classList.contains('is-tilting')) el.dispatchEvent(new PointerEvent('pointerleave')); }); }, { passive: true });
  }

  /* ------------------------------------------------------------------
     1. XUẤT HIỆN LẦN LƯỢT (stagger) + kích hoạt dữ liệu
     ------------------------------------------------------------------ */
  var chartRoot = document.querySelector('[data-io-chart]');
  var chart = chartRoot ? createChart(chartRoot) : null;

  function onRevealed(el) {
    if (el.hasAttribute('data-count')) countUp(el);
    el.querySelectorAll('[data-count]').forEach(countUp);
    if (chart && el === chart.root) chart.start();
  }

  function initReveal() {
    var items = Array.prototype.slice.call(document.querySelectorAll('.reveal'));
    if (reduced() || !('IntersectionObserver' in window)) {
      items.forEach(function (el) { el.classList.add('is-in'); onRevealed(el); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      var k = 0;
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target, delay = k++ * 80;
        el.style.setProperty('--d', delay + 'ms');
        el.classList.add('is-in');
        io.unobserve(el);
        setTimeout(function () { onRevealed(el); }, delay + 120);
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });
    items.forEach(function (el) { io.observe(el); });
  }

  initTabs();
  initTilt();
  initReveal();
})();
