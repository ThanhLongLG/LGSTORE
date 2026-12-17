/* =====================================================================
   login3d.js · Cảnh kho 3D động Isometric cho KHO.CTRL (Three.js)
   - Góc nhìn isometric: 4 dãy kệ khung mảnh + thùng hàng dán tem mã vạch
   - Chuyển động chậm, êm, lặp vô hạn:
     + Thỉnh thoảng thùng hàng trượt nhẹ ra / vào kệ
     + Xe nâng nhỏ chạy vòng êm dọc lối đi giữa các dãy kệ
     + Tia laser cam quét ngang chu kỳ 4 giây -> viền thùng sáng cam &
       hiện mã SKU nhỏ trong ~1 giây
     + Camera nghiêng nhẹ theo chuột (parallax)
   - Bảng màu lấy trực tiếp từ biến CSS theme (tự cập nhật khi đổi sáng/tối):
     kệ & thùng chỉ dùng sắc độ trung tính, cam chỉ dùng cho tia laser &
     điểm nhấn nhỏ trên tem (~10%), bóng đổ mềm độ trong suốt thấp.
   ===================================================================== */
import * as THREE from './three.module.min.js';

(function () {
  'use strict';

  var canvas = document.getElementById('scene');
  if (!canvas) return;
  var skuLayer = document.getElementById('sku-layer');
  var hudCountEls = document.querySelectorAll('[data-hud-count], [data-hud-count-m]');
  var hudSkuEls = document.querySelectorAll('[data-hud-sku], [data-hud-sku-m]');
  function setHudCount(val) { hudCountEls.forEach(function (el) { el.textContent = String(val); }); }
  function setHudSku(val) { hudSkuEls.forEach(function (el) { el.textContent = String(val); }); }
  var reduceMQ = window.matchMedia('(prefers-reduced-motion: reduce)');
  var still = reduceMQ.matches;

  /* ---------- 1. Đọc trực tiếp bảng màu từ biến CSS theme ---------- */
  function cssVar(styles, name, fallback) {
    var v = styles.getPropertyValue(name).trim();
    return v || fallback;
  }

  function readThemePalette() {
    var root = document.documentElement;
    var styles = getComputedStyle(root);
    var isDark = root.getAttribute('data-theme') === 'dark';

    var field = new THREE.Color(cssVar(styles, '--field', isDark ? '#121211' : '#EAEAE7'));
    var surface = new THREE.Color(cssVar(styles, '--surface', isDark ? '#191918' : '#FFFFFF'));
    var surface2 = new THREE.Color(cssVar(styles, '--surface-2', isDark ? '#222220' : '#F4F4F2'));
    var line = new THREE.Color(cssVar(styles, '--line', isDark ? '#272725' : '#E6E6E3'));
    var lineStrong = new THREE.Color(cssVar(styles, '--line-strong', isDark ? '#363633' : '#D4D4CF'));
    var ink = new THREE.Color(cssVar(styles, '--ink', isDark ? '#E5E5E0' : '#0B0B0B'));
    var ink2 = new THREE.Color(cssVar(styles, '--ink-2', isDark ? '#A3A39D' : '#52524E'));
    var ink3 = new THREE.Color(cssVar(styles, '--ink-3', isDark ? '#80807A' : '#888883'));
    var orange = new THREE.Color(cssVar(styles, '--signal', isDark ? '#E05A32' : '#E5481A'));

    // Chỉ dùng các sắc độ trung tính nội suy từ biến CSS hiện có
    var boxLight = isDark
      ? surface2.clone().lerp(ink2, 0.24)
      : surface.clone().lerp(line, 0.18);
    var boxMid = isDark
      ? surface2.clone().lerp(lineStrong, 0.65)
      : surface2.clone().lerp(lineStrong, 0.42);
    var boxDeep = isDark
      ? surface.clone().lerp(line, 0.45)
      : line.clone().lerp(ink3, 0.26);

    var rackFrame = isDark
      ? lineStrong.clone().lerp(ink3, 0.38)
      : ink3.clone().lerp(lineStrong, 0.32);
    var rackDeck = isDark
      ? line.clone().lerp(lineStrong, 0.45)
      : line.clone().lerp(lineStrong, 0.55);

    var liftBody = isDark
      ? lineStrong.clone().lerp(ink2, 0.35)
      : ink2.clone().lerp(ink, 0.35);
    var liftDark = isDark
      ? field.clone().lerp(surface, 0.3)
      : ink.clone();

    return {
      isDark: isDark,
      field: field,
      surface: surface,
      surface2: surface2,
      line: line,
      lineStrong: lineStrong,
      ink: ink,
      ink2: ink2,
      ink3: ink3,
      orange: orange,
      boxTones: [boxLight, boxMid, boxDeep],
      rackFrame: rackFrame,
      rackDeck: rackDeck,
      liftBody: liftBody,
      liftDark: liftDark
    };
  }

  /* ---------- 2. Khởi tạo Renderer, Scene, Camera & Ánh sáng dịu ---------- */
  var renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance'
    });
  } catch (e) {
    return;
  }

  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  var scene = new THREE.Scene();
  var camera = new THREE.OrthographicCamera(-10, 10, 10, -10, 0.5, 120);

  var pal = readThemePalette();
  scene.background = pal.field.clone();
  scene.fog = new THREE.Fog(pal.field.clone(), 34, 58);

  // Ánh sáng dịu ấm 3 hướng, tự hạ cường độ trong Dark Mode để mặt thùng 3D không bị lóa trắng
  var hemiLight = new THREE.HemisphereLight(0xfcfbf7, 0xdedbd2, pal.isDark ? 1.02 : 1.28);
  scene.add(hemiLight);

  var keyLight = new THREE.DirectionalLight(0xfffdf8, pal.isDark ? 0.78 : 0.92);
  keyLight.position.set(-9, 17, 11);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(1024, 1024);
  keyLight.shadow.camera.near = 2;
  keyLight.shadow.camera.far = 46;
  keyLight.shadow.camera.left = -12;
  keyLight.shadow.camera.right = 12;
  keyLight.shadow.camera.top = 12;
  keyLight.shadow.camera.bottom = -12;
  keyLight.shadow.bias = -0.0008;
  keyLight.shadow.radius = 4.5; // Bóng đổ mềm
  scene.add(keyLight);

  var fillLight = new THREE.DirectionalLight(0xffffff, 0.34);
  fillLight.position.set(12, 7, -8);
  scene.add(fillLight);

  // Mặt sàn chỉ nhận bóng đổ mềm, độ trong suốt rất thấp
  var shadowMat = new THREE.ShadowMaterial({
    color: pal.ink.clone(),
    opacity: pal.isDark ? 0.17 : 0.075
  });
  var floorMesh = new THREE.Mesh(new THREE.PlaneGeometry(50, 50), shadowMat);
  floorMesh.rotation.x = -Math.PI / 2;
  floorMesh.position.y = 0;
  floorMesh.receiveShadow = true;
  scene.add(floorMesh);

  /* ---------- 3. Sinh Texture mặt thùng dán tem mã vạch ---------- */
  var stickerTextures = [];

  function hexCss(c) {
    return '#' + c.getHexString();
  }

  function createBoxFaceTexture(baseColor, palObj, hasOrangeAccent, variant) {
    var S = 256;
    var cv = document.createElement('canvas');
    cv.width = cv.height = S;
    var g = cv.getContext('2d');

    // Nền mặt thùng trung tính
    g.fillStyle = hexCss(baseColor);
    g.fillRect(0, 0, S, S);

    // Đường khe nắp thùng rất mảnh
    var seamColor = baseColor.clone().lerp(palObj.ink3, 0.22);
    g.strokeStyle = hexCss(seamColor);
    g.lineWidth = 2;
    g.beginPath();
    g.moveTo(0, 26);
    g.lineTo(S, 26);
    g.stroke();

    // Tem mã vạch dán ở góc dưới bên trái hoặc phải
    var lx = variant % 2 === 0 ? 24 : 114;
    var ly = 132;
    var lw = 116;
    var lh = 86;

    var labelBg = palObj.isDark
      ? palObj.surface2.clone().lerp(palObj.ink, 0.72)
      : palObj.surface.clone();
    var barInk = palObj.isDark
      ? palObj.field.clone()
      : palObj.ink.clone();

    // Bóng nhẹ dưới mép tem
    g.fillStyle = 'rgba(0,0,0,0.08)';
    g.fillRect(lx + 2, ly + 3, lw, lh);

    // Thân tem
    g.fillStyle = hexCss(labelBg);
    g.fillRect(lx, ly, lw, lh);

    // Điểm nhấn nhỏ màu cam trên ~1/3 số tem (giữ tổng sắc cam ~10% toàn khung)
    if (hasOrangeAccent) {
      g.fillStyle = hexCss(palObj.orange);
      g.fillRect(lx, ly, lw, 11);
    } else {
      g.fillStyle = hexCss(barInk);
      g.globalAlpha = 0.16;
      g.fillRect(lx + 8, ly + 8, lw - 16, 4);
      g.globalAlpha = 1;
    }

    // Các vạch mã vạch sắc nét
    g.fillStyle = hexCss(barInk);
    var bx = lx + 10;
    var endX = lx + lw - 10;
    var seed = 17 + variant * 31;
    while (bx < endX) {
      seed = (seed * 1103515245 + 12345) & 0x7fffffff;
      var bw = 2 + (seed % 3) * 2;
      var gap = 2 + ((seed >> 3) % 3) * 1.5;
      if (bx + bw > endX) break;
      g.fillRect(bx, ly + 22, bw, 40);
      bx += bw + gap;
    }

    // Dòng mã nhỏ dưới mã vạch
    g.globalAlpha = 0.65;
    g.fillRect(lx + 10, ly + 69, 42, 4);
    if (hasOrangeAccent) {
      g.globalAlpha = 1;
      g.fillStyle = hexCss(palObj.orange);
      g.fillRect(lx + lw - 22, ly + 68, 12, 6);
    }
    g.globalAlpha = 1;

    var tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
    return tex;
  }

  /* ---------- 4. Vật liệu dùng chung (tự đồng bộ khi đổi theme) ---------- */
  var rackMat = new THREE.MeshLambertMaterial({ color: pal.rackFrame });
  var deckMat = new THREE.MeshLambertMaterial({ color: pal.rackDeck });
  var liftBodyMat = new THREE.MeshLambertMaterial({ color: pal.liftBody });
  var liftDarkMat = new THREE.MeshLambertMaterial({ color: pal.liftDark });
  var orangeSolidMat = new THREE.MeshBasicMaterial({ color: pal.orange });

  var aisleLineMat = new THREE.LineDashedMaterial({
    color: pal.lineStrong,
    dashSize: 0.36,
    gapSize: 0.24,
    transparent: true,
    opacity: 0.55
  });

  var baseEdgeMat = new THREE.LineBasicMaterial({
    color: pal.lineStrong,
    transparent: true,
    opacity: pal.isDark ? 0.22 : 0.28
  });

  // 3 cấp sắc độ trung tính cho thân thùng + mặt có tem mã vạch
  var boxPlainMats = [
    new THREE.MeshLambertMaterial({ color: pal.boxTones[0] }),
    new THREE.MeshLambertMaterial({ color: pal.boxTones[1] }),
    new THREE.MeshLambertMaterial({ color: pal.boxTones[2] })
  ];
  var boxStickerMats = []; // 6 biến thể: 3 sắc độ × (trung tính / chấm cam nhỏ)

  function rebuildStickerMaterials(palObj) {
    stickerTextures.forEach(function (t) { t.dispose(); });
    stickerTextures = [];
    for (var i = 0; i < 3; i++) {
      for (var acc = 0; acc < 2; acc++) {
        var idx = i * 2 + acc;
        var tex = createBoxFaceTexture(palObj.boxTones[i], palObj, acc === 1, idx);
        stickerTextures.push(tex);
        if (!boxStickerMats[idx]) {
          boxStickerMats[idx] = new THREE.MeshLambertMaterial({ map: tex });
        } else {
          boxStickerMats[idx].map = tex;
          boxStickerMats[idx].needsUpdate = true;
        }
      }
    }
  }
  rebuildStickerMaterials(pal);

  /* ---------- 5. Dựng 4 dãy kệ khung mảnh & các thùng hàng ---------- */
  var world = new THREE.Group();
  scene.add(world);

  // 4 dãy kệ song song theo trục X; giữa dãy 2 và 3 là lối đi chính rộng thoáng cho xe nâng
  var RACK_Z = [-4.15, -2.35, 2.05, 3.85];
  var BAYS = 5;
  var BAY_W = 1.65;
  var RACK_D = 0.96;
  var LEVELS = [0.14, 1.26, 2.38];
  var POST_H = 3.56;
  var TOTAL_W = BAYS * BAY_W;
  var X0 = -TOTAL_W / 2;

  var postGeo = new THREE.BoxGeometry(0.055, POST_H, 0.055);
  var beamXGeo = new THREE.BoxGeometry(TOTAL_W, 0.046, 0.046);
  var tieZGeo = new THREE.BoxGeometry(0.038, 0.038, RACK_D);
  var slatGeo = new THREE.BoxGeometry(0.03, 0.018, RACK_D - 0.06);
  var braceLen = Math.hypot(RACK_D, 1.12);
  var braceGeo = new THREE.BoxGeometry(0.026, braceLen, 0.026);
  var braceAngle = Math.atan2(RACK_D, 1.12);

  function buildRackRow(rz) {
    var g = new THREE.Group();
    g.position.z = rz;

    // Cột đứng mảnh + thanh giằng ngang + thanh chéo X đầu kệ
    for (var b = 0; b <= BAYS; b++) {
      var px = X0 + b * BAY_W;
      [-RACK_D / 2, RACK_D / 2].forEach(function (dz) {
        var post = new THREE.Mesh(postGeo, rackMat);
        post.position.set(px, POST_H / 2, dz);
        post.castShadow = true;
        post.receiveShadow = true;
        g.add(post);
      });

      LEVELS.concat([POST_H - 0.06]).forEach(function (ly) {
        var tie = new THREE.Mesh(tieZGeo, rackMat);
        tie.position.set(px, ly, 0);
        g.add(tie);
      });

      // Giằng chéo mảnh ở 2 đầu hồi kệ
      if (b === 0 || b === BAYS) {
        for (var lv = 0; lv < LEVELS.length; lv++) {
          var by = LEVELS[lv] + 0.56;
          var br = new THREE.Mesh(braceGeo, deckMat);
          br.position.set(px, by, 0);
          br.rotation.x = lv % 2 === 0 ? braceAngle : -braceAngle;
          g.add(br);
        }
      }
    }

    // Dầm dọc & thanh đỡ sàn kệ mảnh
    LEVELS.concat([POST_H - 0.06]).forEach(function (ly, idx) {
      [-RACK_D / 2, RACK_D / 2].forEach(function (dz) {
        var beam = new THREE.Mesh(beamXGeo, rackMat);
        beam.position.set(0, ly, dz);
        beam.castShadow = true;
        g.add(beam);
      });

      if (idx < LEVELS.length) {
        for (var s = 0; s < BAYS * 3; s++) {
          var sx = X0 + (s + 0.5) * (TOTAL_W / (BAYS * 3));
          var slat = new THREE.Mesh(slatGeo, deckMat);
          slat.position.set(sx, ly + 0.015, 0);
          g.add(slat);
        }
      }
    });

    world.add(g);
  }

  RACK_Z.forEach(buildRackRow);

  // Vạch kẻ mảnh dẫn hướng lối đi trên sàn
  (function buildFloorLines() {
    var pts = [
      new THREE.Vector3(-5.2, 0.006, -0.82), new THREE.Vector3(5.2, 0.006, -0.82),
      new THREE.Vector3(-5.2, 0.006, 0.62),  new THREE.Vector3(5.2, 0.006, 0.62),
      new THREE.Vector3(-5.2, 0.006, 4.95),  new THREE.Vector3(5.2, 0.006, 4.95)
    ];
    var geo = new THREE.BufferGeometry().setFromPoints(pts);
    var lines = new THREE.LineSegments(geo, aisleLineMat);
    lines.computeLineDistances();
    world.add(lines);
  })();

  // Thùng hàng dạng hộp trên kệ
  var SKU_PREFIX = ['TP', 'GV', 'DG', 'VS', 'BK', 'LK', 'HC'];
  var cartons = [];
  var prng = (function (s) {
    return function () { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
  })(202612);

  function addCarton(x, y, z, w, h, d, toneIdx, hasAccent, faceFront, skuCode, slideDir) {
    var holder = new THREE.Group();
    holder.position.set(x, y + h / 2, z);

    var plain = boxPlainMats[toneIdx];
    var sticker = boxStickerMats[toneIdx * 2 + (hasAccent ? 1 : 0)];
    // BoxGeometry material order: [ +x, -x, +y, -y, +z, -z ]
    var mats = faceFront
      ? [plain, plain, plain, plain, sticker, plain]
      : [plain, plain, plain, plain, plain, sticker];

    var geo = new THREE.BoxGeometry(w, h, d);
    var mesh = new THREE.Mesh(geo, mats);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    holder.add(mesh);

    var edgeGeo = new THREE.EdgesGeometry(geo);
    var baseEdges = new THREE.LineSegments(edgeGeo, baseEdgeMat);
    holder.add(baseEdges);

    var scanEdgeMat = new THREE.LineBasicMaterial({
      color: pal.orange.clone(),
      transparent: true,
      opacity: 0
    });
    var scanEdges = new THREE.LineSegments(edgeGeo, scanEdgeMat);
    scanEdges.scale.setScalar(1.006);
    holder.add(scanEdges);

    world.add(holder);

    var cartonObj = {
      group: holder,
      mesh: mesh,
      baseX: x,
      baseY: y + h / 2,
      baseZ: z,
      h: h,
      sku: skuCode,
      scanEdgeMat: scanEdgeMat,
      scanAge: -1,
      slideDir: slideDir,
      slideOffset: 0,
      slideFrom: 0,
      slideTo: 0,
      slideT: 1,
      slideDur: 1.5
    };
    mesh.userData.carton = cartonObj;
    cartons.push(cartonObj);
  }

  var skuCounter = 104;
  RACK_Z.forEach(function (rz, rIdx) {
    // Hướng mặt tem quay ra lối đi chính hoặc hướng camera (+Z)
    var faceFront = rIdx !== 2 ? true : false;
    var slideDir = rIdx === 1 ? 1 : rIdx === 2 ? -1 : rIdx === 3 ? 1 : -1;

    for (var lv = 0; lv < LEVELS.length; lv++) {
      var ly = LEVELS[lv] + 0.025;
      for (var b = 0; b < BAYS; b++) {
        if (prng() < 0.16) continue; // Chừa vài khoang trống tự nhiên

        var bayCenter = X0 + (b + 0.5) * BAY_W;
        var twoBoxes = prng() < 0.62;

        if (twoBoxes) {
          for (var sub = 0; sub < 2; sub++) {
            if (prng() < 0.12) continue;
            var bw = 0.58 + prng() * 0.12;
            var bh = 0.52 + prng() * 0.34;
            var bd = 0.66 + prng() * 0.14;
            var bx = bayCenter + (sub === 0 ? -0.37 : 0.37);
            var tone = Math.floor(prng() * 3);
            var accent = prng() < 0.28; // ~28% tem có điểm nhấn cam nhỏ
            skuCounter += 7 + Math.floor(prng() * 19);
            var code = 'SKU-' + SKU_PREFIX[(rIdx + b + sub) % SKU_PREFIX.length] + '-' + String(skuCounter).padStart(4, '0');
            addCarton(bx, ly, rz, bw, bh, bd, tone, accent, true, code, slideDir);
          }
        } else {
          var w1 = 0.92 + prng() * 0.24;
          var h1 = 0.58 + prng() * 0.32;
          var d1 = 0.70 + prng() * 0.14;
          var t1 = Math.floor(prng() * 3);
          var acc1 = prng() < 0.30;
          skuCounter += 11 + Math.floor(prng() * 23);
          var code1 = 'SKU-' + SKU_PREFIX[(rIdx + lv + b) % SKU_PREFIX.length] + '-' + String(skuCounter).padStart(4, '0');
          addCarton(bayCenter + (prng() - 0.5) * 0.14, ly, rz, w1, h1, d1, t1, acc1, faceFront || true, code1, slideDir);
        }
      }
    }
  });
  setHudCount(cartons.length);

  /* ---------- 6. Xe nâng nhỏ (Miniature Forklift) ---------- */
  var forklift = new THREE.Group();
  (function buildForklift() {
    // Thân xe & đối trọng sau
    var chassis = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.34, 0.66), liftBodyMat);
    chassis.position.set(-0.1, 0.24, 0);
    chassis.castShadow = true;
    chassis.receiveShadow = true;
    forklift.add(chassis);

    var rearWeight = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.44, 0.64), liftDarkMat);
    rearWeight.position.set(-0.44, 0.30, 0);
    rearWeight.castShadow = true;
    forklift.add(rearWeight);

    // 4 bánh xe
    var wheelGeo = new THREE.CylinderGeometry(0.11, 0.11, 0.09, 14);
    wheelGeo.rotateX(Math.PI / 2);
    [[-0.34, -0.31], [-0.34, 0.31], [0.22, -0.31], [0.22, 0.31]].forEach(function (w) {
      var wh = new THREE.Mesh(wheelGeo, liftDarkMat);
      wh.position.set(w[0], 0.11, w[1]);
      forklift.add(wh);
    });

    // Khung bảo vệ cabin mảnh + mái + đèn tín hiệu cam nhỏ
    var pillarGeo = new THREE.BoxGeometry(0.032, 0.62, 0.032);
    [[-0.30, -0.26], [-0.30, 0.26], [0.16, -0.26], [0.16, 0.26]].forEach(function (p) {
      var pil = new THREE.Mesh(pillarGeo, rackMat);
      pil.position.set(p[0], 0.70, p[1]);
      forklift.add(pil);
    });
    var roof = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.036, 0.58), liftDarkMat);
    roof.position.set(-0.07, 1.02, 0);
    roof.castShadow = true;
    forklift.add(roof);

    var beacon = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.06, 0.08), orangeSolidMat);
    beacon.position.set(-0.18, 1.07, 0);
    forklift.add(beacon);

    // Khung nâng trước (mast) & càng nâng chở 1 thùng hàng
    var mastGeo = new THREE.BoxGeometry(0.042, 1.18, 0.042);
    [-0.20, 0.20].forEach(function (mz) {
      var mast = new THREE.Mesh(mastGeo, liftDarkMat);
      mast.position.set(0.39, 0.64, mz);
      mast.castShadow = true;
      forklift.add(mast);
    });

    var carriage = new THREE.Group();
    carriage.position.set(0.42, 0.24, 0);
    [-0.17, 0.17].forEach(function (fz) {
      var fork = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.03, 0.07), rackMat);
      fork.position.set(0.26, 0, fz);
      carriage.add(fork);
    });

    var cargoGeo = new THREE.BoxGeometry(0.50, 0.46, 0.52);
    var cargoMats = [
      boxPlainMats[0], boxPlainMats[0], boxPlainMats[0],
      boxPlainMats[0], boxStickerMats[1], boxPlainMats[0]
    ];
    var cargo = new THREE.Mesh(cargoGeo, cargoMats);
    cargo.position.set(0.28, 0.25, 0);
    cargo.castShadow = true;
    carriage.add(cargo);
    carriage.add(new THREE.LineSegments(new THREE.EdgesGeometry(cargoGeo), baseEdgeMat)).position.copy(cargo.position);

    forklift.add(carriage);
    forklift.userData.carriage = carriage;
  })();
  world.add(forklift);

  // Quỹ đạo khép kín chữ nhật bo tròn (stadium loop) qua lối đi chính (z = -0.1) và lối ngoài (z = 5.5)
  var LOOP_STRAIGHT = 9.2; // x từ -4.6 tới +4.6
  var LOOP_R = 2.95;       // bán kính cua 2 đầu (tâm z = 2.85 -> đi dọc lối đi chính z = -0.10 và lối ngoài z = 5.80)
  var LOOP_ARC = Math.PI * LOOP_R;
  var LOOP_LEN = 2 * LOOP_STRAIGHT + 2 * LOOP_ARC;

  function updateForklift(time) {
    var d = (((time * 1.35 + 3.8) % LOOP_LEN) + LOOP_LEN) % LOOP_LEN;
    var x, z, yaw;
    var halfX = LOOP_STRAIGHT / 2;
    var cz = 2.85;

    if (d < LOOP_STRAIGHT) {
      // Đi dọc lối đi chính giữa các dãy kệ (-X -> +X)
      x = -halfX + d;
      z = cz - LOOP_R;
      yaw = 0;
    } else if (d < LOOP_STRAIGHT + LOOP_ARC) {
      // Bo cua mượt đầu phải
      var a1 = (d - LOOP_STRAIGHT) / LOOP_R - Math.PI / 2;
      x = halfX + Math.cos(a1) * LOOP_R;
      z = cz + Math.sin(a1) * LOOP_R;
      yaw = -(a1 + Math.PI / 2);
    } else if (d < 2 * LOOP_STRAIGHT + LOOP_ARC) {
      // Đi dọc lối ngoài (+X -> -X)
      var s2 = d - (LOOP_STRAIGHT + LOOP_ARC);
      x = halfX - s2;
      z = cz + LOOP_R;
      yaw = Math.PI;
    } else {
      // Bo cua mượt đầu trái quay lại lối đi chính
      var a2 = (d - (2 * LOOP_STRAIGHT + LOOP_ARC)) / LOOP_R + Math.PI / 2;
      x = -halfX + Math.cos(a2) * LOOP_R;
      z = cz + Math.sin(a2) * LOOP_R;
      yaw = -(a2 + Math.PI / 2);
    }

    forklift.position.set(x, 0, z);
    forklift.rotation.y = yaw;
    if (forklift.userData.carriage) {
      forklift.userData.carriage.position.y = 0.23 + Math.sin(time * 1.6) * 0.04;
    }
  }

  /* ---------- 7. Tia Laser màu cam quét ngang cảnh (chu kỳ 4 giây) ---------- */
  var laserGroup = new THREE.Group();
  var LASER_MIN_X = -6.2;
  var LASER_MAX_X = 6.2;
  var LASER_Z_CENTER = 0.6;
  var LASER_Z_SPAN = 11.4;

  function makeLaserCurtainTexture(orangeColor) {
    var cv = document.createElement('canvas');
    cv.width = 64;
    cv.height = 256;
    var g = cv.getContext('2d');
    var rgb = Math.round(orangeColor.r * 255) + ',' + Math.round(orangeColor.g * 255) + ',' + Math.round(orangeColor.b * 255);
    var grad = g.createLinearGradient(0, 256, 0, 0);
    grad.addColorStop(0.0, 'rgba(' + rgb + ', 0.24)');
    grad.addColorStop(0.45, 'rgba(' + rgb + ', 0.11)');
    grad.addColorStop(1.0, 'rgba(' + rgb + ', 0.0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, 64, 256);
    var tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  var laserTex = makeLaserCurtainTexture(pal.orange);
  var laserCurtainMat = new THREE.MeshBasicMaterial({
    map: laserTex,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide
  });
  var laserCurtain = new THREE.Mesh(new THREE.PlaneGeometry(LASER_Z_SPAN, 4.1), laserCurtainMat);
  laserCurtain.rotation.y = Math.PI / 2;
  laserCurtain.position.set(0, 2.05, LASER_Z_CENTER);
  laserGroup.add(laserCurtain);

  var laserFloorLineMat = new THREE.MeshBasicMaterial({
    color: pal.orange.clone(),
    transparent: true,
    opacity: 0.88,
    depthWrite: false
  });
  var laserFloorLine = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.018, LASER_Z_SPAN), laserFloorLineMat);
  laserFloorLine.position.set(0, 0.012, LASER_Z_CENTER);
  laserGroup.add(laserFloorLine);

  var laserTopLineMat = new THREE.MeshBasicMaterial({
    color: pal.orange.clone(),
    transparent: true,
    opacity: 0.35,
    depthWrite: false
  });
  var laserTopLine = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.02, LASER_Z_SPAN), laserTopLineMat);
  laserTopLine.position.set(0, 3.62, LASER_Z_CENTER);
  laserGroup.add(laserTopLine);

  world.add(laserGroup);

  /* ---------- 8. Nhãn mã SKU nhỏ nổi lên ~1 giây khi thùng bị quét ---------- */
  var SKU_POOL_SIZE = 5;
  var skuPool = [];
  if (skuLayer) {
    for (var sp = 0; sp < SKU_POOL_SIZE; sp++) {
      var tagEl = document.createElement('span');
      tagEl.className = 'sku-tag';
      skuLayer.appendChild(tagEl);
      skuPool.push({ el: tagEl, active: false, age: 0, carton: null, sx: -999, sy: -999 });
    }
  }

  var projVec = new THREE.Vector3();

  function projectToScreen(wx, wy, wz) {
    projVec.set(wx, wy, wz).project(camera);
    return {
      x: (projVec.x * 0.5 + 0.5) * W,
      y: (-projVec.y * 0.5 + 0.5) * H
    };
  }

  function trySpawnSkuTag(carton) {
    if (!skuPool.length || W < 520) return;
    var pos = projectToScreen(carton.group.position.x, carton.baseY + carton.h * 0.5 + 0.25, carton.group.position.z);
    var maxX = W >= 1024 ? W - 495 : W - 56;
    var minY = W >= 1024 ? 170 : 126;
    var maxY = W >= 1024 ? H - 78 : H - 56;
    if (pos.x < 48 || pos.x > maxX || pos.y < minY || pos.y > maxY) return;

    // Tránh các nhãn SKU đè chồng lên nhau
    for (var i = 0; i < skuPool.length; i++) {
      var item = skuPool[i];
      if (item.active && Math.hypot(item.sx - pos.x, item.sy - pos.y) < 115) return;
    }

    for (var j = 0; j < skuPool.length; j++) {
      var slot = skuPool[j];
      if (!slot.active) {
        slot.active = true;
        slot.age = 0;
        slot.carton = carton;
        slot.sx = pos.x;
        slot.sy = pos.y;
        slot.el.textContent = carton.sku;
        setHudSku(carton.sku);
        return;
      }
    }
  }

  function updateSkuTags(dt) {
    for (var i = 0; i < skuPool.length; i++) {
      var s = skuPool[i];
      if (!s.active) continue;
      s.age += dt;
      if (s.age >= 1.02) {
        s.active = false;
        s.el.style.opacity = '0';
        continue;
      }
      var c = s.carton;
      var p = projectToScreen(c.group.position.x, c.baseY + c.h * 0.5 + 0.24, c.group.position.z);
      s.sx = p.x;
      s.sy = p.y;
      var alpha = s.age < 0.14 ? s.age / 0.14 : s.age > 0.74 ? (1.02 - s.age) / 0.28 : 1;
      var lift = Math.min(1, s.age / 1.02) * 9;
      s.el.style.opacity = alpha.toFixed(3);
      s.el.style.transform = 'translate3d(' + (p.x - 42).toFixed(1) + 'px,' + (p.y - 22 - lift).toFixed(1) + 'px,0)';
    }
  }

  /* ---------- 9. Thùng hàng trượt nhẹ ra / vào kệ ---------- */
  var nextSlideAt = 1.2;

  function easeInOutCubic(x) {
    return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  }

  function updateSlidingCartons(time, dt) {
    if (time >= nextSlideAt) {
      nextSlideAt = time + 2.2 + Math.random() * 1.3;
      // Ưu tiên kéo một thùng đang nhô ra trở vào kệ, hoặc đẩy nhẹ một thùng mới ra
      var extended = cartons.filter(function (c) { return c.slideT >= 1 && Math.abs(c.slideOffset) > 0.05; });
      var pick = null;
      if (extended.length >= 2 || (extended.length === 1 && Math.random() < 0.55)) {
        pick = extended[Math.floor(Math.random() * extended.length)];
        pick.slideFrom = pick.slideOffset;
        pick.slideTo = 0;
      } else {
        var idle = cartons.filter(function (c) { return c.slideT >= 1 && Math.abs(c.slideOffset) < 0.01; });
        if (idle.length) {
          pick = idle[Math.floor(Math.random() * idle.length)];
          pick.slideFrom = 0;
          pick.slideTo = pick.slideDir * 0.42;
        }
      }
      if (pick) {
        pick.slideT = 0;
        pick.slideDur = 1.45;
      }
    }

    for (var i = 0; i < cartons.length; i++) {
      var c = cartons[i];
      if (c.slideT < 1) {
        c.slideT = Math.min(1, c.slideT + dt / c.slideDur);
        c.slideOffset = c.slideFrom + (c.slideTo - c.slideFrom) * easeInOutCubic(c.slideT);
        c.group.position.z = c.baseZ + c.slideOffset;
      }
    }
  }

  /* ---------- 10. Đồng bộ trực tiếp khi đổi Theme Sáng / Tối ---------- */
  function applyThemeToScene() {
    pal = readThemePalette();
    scene.background.copy(pal.field);
    scene.fog.color.copy(pal.field);

    shadowMat.color.copy(pal.ink);
    shadowMat.opacity = pal.isDark ? 0.17 : 0.075;
    hemiLight.intensity = pal.isDark ? 1.02 : 1.28;
    keyLight.intensity = pal.isDark ? 0.78 : 0.92;

    rackMat.color.copy(pal.rackFrame);
    deckMat.color.copy(pal.rackDeck);
    liftBodyMat.color.copy(pal.liftBody);
    liftDarkMat.color.copy(pal.liftDark);
    orangeSolidMat.color.copy(pal.orange);

    aisleLineMat.color.copy(pal.lineStrong);
    baseEdgeMat.color.copy(pal.lineStrong);
    baseEdgeMat.opacity = pal.isDark ? 0.22 : 0.28;

    for (var i = 0; i < 3; i++) boxPlainMats[i].color.copy(pal.boxTones[i]);
    rebuildStickerMaterials(pal);

    laserTex.dispose();
    laserTex = makeLaserCurtainTexture(pal.orange);
    laserCurtainMat.map = laserTex;
    laserCurtainMat.needsUpdate = true;
    laserFloorLineMat.color.copy(pal.orange);
    laserTopLineMat.color.copy(pal.orange);

    for (var j = 0; j < cartons.length; j++) {
      cartons[j].scanEdgeMat.color.copy(pal.orange);
    }

    // Vẽ ngay tức thì để View Transition chụp đúng frame 3D của theme mới mà không trễ 1 nhịp rAF
    renderFrame();
  }

  window.addEventListener('kho:theme', applyThemeToScene);

  new MutationObserver(function () {
    var nowDark = document.documentElement.getAttribute('data-theme') === 'dark';
    if (nowDark === pal.isDark) return;
    requestAnimationFrame(applyThemeToScene);
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  /* ---------- 11. Camera Isometric, Parallax chuột & Vòng lặp ---------- */
  var W = 0, H = 0;
  var mx = 0, my = 0, px = 0, py = 0;
  var enterZoom = 0, entering = false;
  var scanBoostOffset = 0;
  var prevLaserX = LASER_MIN_X;

  function resize() {
    W = canvas.clientWidth || window.innerWidth;
    H = canvas.clientHeight || window.innerHeight;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.85));
    renderer.setSize(W, H, false);
    if (still) renderFrame();
  }

  function updateCamera() {
    var narrow = W < 1024;
    var tablet = narrow && W >= 768;

    // Góc nhìn isometric chuẩn + nghiêng nhẹ theo chuột (parallax êm)
    var yaw = -0.72 + px * 0.055 + enterZoom * 0.14;
    var pitch = 0.56 - py * 0.035 - enterZoom * 0.08;
    var dist = 34;

    var lookTarget = new THREE.Vector3(0, 1.35, 0.45);
    camera.position.set(
      lookTarget.x + Math.sin(yaw) * Math.cos(pitch) * dist,
      lookTarget.y + Math.sin(pitch) * dist,
      lookTarget.z + Math.cos(yaw) * Math.cos(pitch) * dist
    );
    camera.lookAt(lookTarget);

    // Khung chiếu vừa khít bên trái form trên Laptop, hoặc toàn ngang trên iPad / Điện thoại
    var freeW = narrow ? W : Math.max(420, W - 486);
    var zoomScale = 1 - enterZoom * 0.36;
    var unitsPerPx = Math.max((narrow ? 14.2 : 16.0) / freeW, (narrow ? 9.2 : 11.8) / H) * zoomScale;

    var cx = (tablet ? W * 0.54 : narrow ? W * 0.5 : freeW * 0.51) + (W - freeW) * 0.5 * enterZoom;
    var cy = H * (tablet ? 0.61 : narrow ? 0.57 : 0.61);

    camera.left = -cx * unitsPerPx;
    camera.right = (W - cx) * unitsPerPx;
    camera.top = cy * unitsPerPx;
    camera.bottom = -(H - cy) * unitsPerPx;
    camera.updateProjectionMatrix();
  }

  if (!still) {
    window.addEventListener('pointermove', function (e) {
      mx = (e.clientX / Math.max(1, window.innerWidth)) * 2 - 1;
      my = (e.clientY / Math.max(1, window.innerHeight)) * 2 - 1;
    }, { passive: true });
  }

  // Khi bấm "Đăng nhập": kích hoạt đợt tia laser đồng bộ
  window.addEventListener('kho:scan', function () {
    prevLaserX = LASER_MIN_X - 0.1;
    scanBoostOffset = -((clockTime % 4.0));
  });
  window.addEventListener('kho:enter', function () {
    entering = true;
  });

  // Gợn quét SKU theo phím gõ biểu mẫu (kho:type) & click trực tiếp vào kiện hàng 3D
  var lastTypePulse = 0;
  function pulseCarton(c, forceTag) {
    if (!c) return;
    c.scanAge = 0.001;
    setHudSku(c.sku);
    if (forceTag) {
      // Nếu bể tag đầy thì tái sử dụng tag già nhất cho thao tác chủ động của người dùng
      var hasFree = skuPool.some(function (s) { return !s.active; });
      if (!hasFree && skuPool.length) {
        var oldest = skuPool[0];
        for (var i = 1; i < skuPool.length; i++) {
          if (skuPool[i].age > oldest.age) oldest = skuPool[i];
        }
        oldest.active = false;
      }
    }
    trySpawnSkuTag(c);
    if (still) {
      c.scanEdgeMat.opacity = 0.9;
      renderFrame();
    }
  }

  window.addEventListener('kho:type', function () {
    var now = performance.now();
    if (now - lastTypePulse < 110 || !cartons.length) return;
    lastTypePulse = now;
    var pick = cartons[Math.floor(Math.random() * cartons.length)];
    pulseCarton(pick, false);
  });

  var raycaster = new THREE.Raycaster();
  var pointerNDC = new THREE.Vector2();
  var cartonMeshes = cartons.map(function (c) { return c.mesh; });

  canvas.addEventListener('pointerdown', function (e) {
    if (!W || !H || !cartonMeshes.length) return;
    var rect = canvas.getBoundingClientRect();
    pointerNDC.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    pointerNDC.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointerNDC, camera);
    var hits = raycaster.intersectObjects(cartonMeshes, false);
    if (hits.length && hits[0].object && hits[0].object.userData.carton) {
      var hitCarton = hits[0].object.userData.carton;
      pulseCarton(hitCarton, true);
      if (!still && hitCarton.slideT >= 1) {
        var isOut = Math.abs(hitCarton.slideOffset) > 0.05;
        hitCarton.slideFrom = hitCarton.slideOffset;
        hitCarton.slideTo = isOut ? 0 : hitCarton.slideDir * 0.44;
        hitCarton.slideT = 0;
        hitCarton.slideDur = 0.85;
      }
    }
  });

  var clockTime = still ? 1.8 : 0;
  var lastNow = 0;
  var rafId = 0;

  function updateLaserAndScans(time, dt) {
    // Chu kỳ quét 4 giây lặp vô hạn
    var cycle = (((time + scanBoostOffset) % 4.0) + 4.0) % 4.0;
    var p = cycle / 4.0;
    // Quét êm qua kho trong 82% đầu chu kỳ, 18% cuối mờ nhẹ chuẩn bị lượt mới
    var activePhase = Math.min(1, p / 0.84);
    var laserX = LASER_MIN_X + (LASER_MAX_X - LASER_MIN_X) * activePhase;
    var fadeEdge = p > 0.84 ? Math.max(0, 1 - (p - 0.84) / 0.16) : Math.min(1, p / 0.06);

    laserGroup.position.x = laserX;
    laserCurtainMat.opacity = fadeEdge;
    laserFloorLineMat.opacity = 0.88 * fadeEdge;
    laserTopLineMat.opacity = 0.35 * fadeEdge;

    var wrapped = laserX < prevLaserX - 2;

    for (var i = 0; i < cartons.length; i++) {
      var c = cartons[i];
      if (!wrapped && p <= 0.85 && prevLaserX < c.baseX && laserX >= c.baseX) {
        c.scanAge = 0.001;
        if (Math.random() < 0.42) trySpawnSkuTag(c);
      }

      if (c.scanAge >= 0) {
        c.scanAge += dt;
        if (c.scanAge >= 1.05) {
          c.scanAge = -1;
          c.scanEdgeMat.opacity = 0;
        } else {
          // Viền thùng sáng cam rõ rồi dịu dần trong ~1 giây
          var k = c.scanAge < 0.12 ? c.scanAge / 0.12 : 1 - (c.scanAge - 0.12) / 0.93;
          c.scanEdgeMat.opacity = Math.max(0, Math.min(1, k)) * 0.95;
        }
      }
    }

    prevLaserX = laserX;
  }

  function renderFrame() {
    if (!W || !H) return;
    updateForklift(clockTime);
    updateCamera();
    renderer.render(scene, camera);
  }

  function tick(now) {
    var dt = Math.min((now - (lastNow || now)) / 1000, 0.05);
    lastNow = now;
    clockTime += dt;

    var smooth = 1 - Math.exp(-dt * 4.2);
    px += (mx - px) * smooth;
    py += (my - py) * smooth;
    if (entering) enterZoom += (1 - enterZoom) * (1 - Math.exp(-dt * 2.4));

    updateSlidingCartons(clockTime, dt);
    updateLaserAndScans(clockTime, dt);
    updateSkuTags(dt);
    renderFrame();

    rafId = requestAnimationFrame(tick);
  }

  function startLoop() {
    cancelAnimationFrame(rafId);
    lastNow = 0;
    if (!still && !document.hidden) {
      rafId = requestAnimationFrame(tick);
    }
  }

  document.addEventListener('visibilitychange', startLoop);
  window.addEventListener('resize', resize);

  resize();
  updateLaserAndScans(clockTime, 0.016);
  renderFrame();
  startLoop();
  canvas.parentNode.classList.add('is-ready');
})();
