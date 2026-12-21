import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

/**
 * Exact normalized [0..1] cut/fold coordinates measured from the A0 PDF renders
 * (2898 x 4096 px exported by prepare_3d_assets.py).
 *
 * vx: [leftOuter, leftInner, rightInner, rightOuter]
 * hy: [backTop, topTop, frontTop, frontBot, botFrontEnd, botBackStart]
 */
const PACK_SPECS = {
  m: {
    label: 'Wellfulcare Adult Briefs — Medium (M)',
    subtitle: '18 × 22 × 17 cm · 10 PCS · Waist 81–112 cm',
    dims: [1.8, 2.2, 1.7], // W, H, D (decimeters)
    canvas: { fw: 1024, fh: 1252, td: 967, rw: 967 },
    vx: [0.29171, 0.39278, 0.60681, 0.70789],
    hy: [0.25675, 0.44175, 0.58474, 0.76974, 0.82443, 0.20206],
    accent: '#3f4652',
    ink: '#254c8d',
    patches: {
      heading: { x0: 0.10, x1: 0.90, y0: 0.048, y1: 0.084, cx: 0.500, cy: 0.0665 },
      email:   { x0: 0.13, x1: 0.87, y0: 0.360, y1: 0.388, cx: 0.503, cy: 0.3740 },
      barcode: { x0: 0.28, x1: 0.72, y0: 0.808, y1: 0.933 },
    },
  },
  l: {
    label: 'Wellfulcare Adult Briefs — Large (L)',
    subtitle: '22 × 25 × 16 cm · 10 PCS · Waist 101–142 cm',
    dims: [2.2, 2.5, 1.6],
    canvas: { fw: 1024, fh: 1164, td: 745, rw: 745 },
    vx: [0.27399, 0.36914, 0.63071, 0.72571],
    hy: [0.23700, 0.44723, 0.58183, 0.79216, 0.84258, 0.18658],
    accent: '#14366e',
    ink: '#284f8f',
    patches: {
      heading: { x0: 0.09, x1: 0.91, y0: 0.102, y1: 0.135, cx: 0.498, cy: 0.1185 },
      email:   { x0: 0.13, x1: 0.88, y0: 0.376, y1: 0.402, cx: 0.504, cy: 0.3890 },
      barcode: { x0: 0.26, x1: 0.72, y0: 0.768, y1: 0.880 },
    },
  },
  xl: {
    label: 'Wellfulcare Adult Briefs — Extra Large (XL)',
    subtitle: '22 × 25 × 16 cm · 10 PCS · Waist 132–172 cm',
    dims: [2.2, 2.5, 1.6],
    canvas: { fw: 1024, fh: 1164, td: 745, rw: 745 },
    vx: [0.27399, 0.36914, 0.63071, 0.72571],
    hy: [0.23700, 0.44723, 0.58183, 0.79216, 0.84258, 0.18658],
    accent: '#047857',
    ink: '#284f8f',
    patches: {
      heading: { x0: 0.09, x1: 0.91, y0: 0.102, y1: 0.135, cx: 0.498, cy: 0.1185 },
      email:   { x0: 0.13, x1: 0.88, y0: 0.376, y1: 0.402, cx: 0.504, cy: 0.3890 },
      barcode: { x0: 0.26, x1: 0.72, y0: 0.768, y1: 0.880 },
    },
  },
};

function injectScopedStyles() {
  if (document.getElementById('wf3d-styles')) return;
  const style = document.createElement('style');
  style.id = 'wf3d-styles';
  style.textContent = `
    .wf3d-root, .wf3d-root * { box-sizing: border-box; }
    .wf3d-root {
      position: relative; width: 100%; height: 100%; overflow: hidden;
      display: flex; flex-direction: column;
      background: radial-gradient(circle at 50% 48%, #f8faf9 0%, #e4ebe8 100%);
      font-family: "Plus Jakarta Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
      user-select: none; -webkit-user-select: none;
    }
    .wf3d-root.wf3d-fs {
      position: fixed !important; inset: 0 !important; z-index: 9999 !important;
      width: 100vw !important; height: 100dvh !important; border-radius: 0 !important;
      border: 0 !important;
      padding-top: env(safe-area-inset-top, 0px);
      padding-bottom: env(safe-area-inset-bottom, 0px);
    }
    .wf3d-topbar {
      order: 1; position: relative; z-index: 10; flex-shrink: 0;
      display: flex; align-items: center; justify-content: space-between;
      gap: 8px; padding: 10px 10px 6px;
      background: rgba(255, 255, 255, 0.88);
      border-bottom: 1px solid rgba(6, 78, 59, 0.10);
      backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
    }
    .wf3d-meta { min-width: 0; flex: 1; }
    .wf3d-title {
      font-size: 12px; font-weight: 800; color: #022c22; line-height: 1.2;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .wf3d-sub {
      font-size: 10px; font-weight: 600; color: #475569; margin-top: 2px;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .wf3d-actions {
      display: flex; align-items: center; gap: 6px; flex-shrink: 0;
    }
    .wf3d-pill {
      display: none;
      font-size: 10px; font-weight: 700; color: #064e3b;
      background: rgba(255, 255, 255, 0.90); border: 1px solid rgba(6, 78, 59, 0.16);
      padding: 6px 10px; border-radius: 999px; white-space: nowrap;
      box-shadow: 0 4px 12px rgba(15, 27, 45, 0.08);
    }
    .wf3d-btn-icon {
      border: 1px solid rgba(6, 78, 59, 0.20); background: #fff;
      color: #022c22; font-size: 11px; font-weight: 800; padding: 7px 12px;
      min-height: 34px; border-radius: 999px; cursor: pointer;
      transition: 0.15s ease; white-space: nowrap;
      box-shadow: 0 2px 8px rgba(15, 27, 45, 0.08);
    }
    .wf3d-btn-icon:hover { background: #047857; color: #fff; border-color: #047857; }
    .wf3d-stage {
      order: 2; position: relative; flex: 1 1 auto; min-height: 260px;
      width: 100%; touch-action: none; cursor: grab;
    }
    .wf3d-stage:active { cursor: grabbing; }
    .wf3d-zoom {
      position: absolute; right: 12px; bottom: 12px; z-index: 12;
      display: flex; flex-direction: column; align-items: center;
      background: rgba(255, 255, 255, 0.92);
      border: 1px solid rgba(6, 78, 59, 0.16);
      border-radius: 999px; padding: 4px;
      backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
      box-shadow: 0 8px 20px rgba(15, 27, 45, 0.14);
    }
    .wf3d-zoom button {
      border: 0; background: transparent; color: #022c22;
      width: 34px; height: 34px; border-radius: 999px;
      font-size: 18px; font-weight: 800; line-height: 1;
      display: flex; align-items: center; justify-content: center;
      cursor: pointer; transition: 0.15s ease;
    }
    .wf3d-zoom button:hover:not(:disabled) {
      background: var(--wf3d-accent, #047857); color: #fff;
    }
    .wf3d-zoom button:disabled {
      opacity: 0.35; cursor: not-allowed;
    }
    .wf3d-zoom-sep {
      width: 18px; height: 1px; background: rgba(15, 27, 45, 0.14);
      margin: 2px 0;
    }
    .wf3d-dock {
      order: 3; position: relative; z-index: 10; flex-shrink: 0;
      display: flex; align-items: center; gap: 4px; padding: 8px 10px;
      width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch;
      scrollbar-width: none; background: rgba(255, 255, 255, 0.94);
      border-top: 1px solid rgba(15, 27, 45, 0.10);
    }
    .wf3d-dock::-webkit-scrollbar { display: none; }
    .wf3d-dock button {
      border: 0; background: #f1f5f4; color: #334155;
      font-size: 11px; font-weight: 700; padding: 8px 12px; min-height: 36px;
      border-radius: 999px; cursor: pointer; white-space: nowrap;
      transition: 0.15s ease; flex-shrink: 0;
    }
    .wf3d-dock button:hover { background: rgba(15, 27, 45, 0.10); color: #022c22; }
    .wf3d-dock button.active { background: var(--wf3d-accent, #047857); color: #fff; }
    .wf3d-sep {
      width: 1px; height: 18px; background: rgba(15, 27, 45, 0.16);
      margin: 0 3px; flex-shrink: 0;
    }
    .wf3d-fallback {
      position: absolute; inset: 0; display: flex; flex-direction: column;
      align-items: center; justify-content: center; text-align: center;
      padding: 24px; gap: 10px; color: #334155; font-size: 13px; font-weight: 600;
    }
    @media (min-width: 640px) {
      .wf3d-root { display: block; }
      .wf3d-stage { position: absolute; inset: 0; width: 100%; height: 100%; min-height: 0; }
      .wf3d-topbar {
        position: absolute; top: 12px; left: 12px; right: 12px;
        padding: 0; background: transparent; border: 0;
        backdrop-filter: none; -webkit-backdrop-filter: none;
        align-items: flex-start; pointer-events: none;
      }
      .wf3d-meta {
        flex: 0 1 auto; max-width: 64%;
        background: rgba(255, 255, 255, 0.88); border: 1px solid rgba(6, 78, 59, 0.14);
        border-radius: 14px; padding: 7px 12px;
        backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
        box-shadow: 0 6px 18px rgba(15, 27, 45, 0.08);
      }
      .wf3d-actions { pointer-events: auto; }
      .wf3d-pill { display: inline-flex; align-items: center; }
      .wf3d-dock {
        position: absolute; bottom: 12px; left: 50%; transform: translateX(-50%);
        width: auto; max-width: calc(100% - 20px); padding: 5px;
        border: 1px solid rgba(15, 27, 45, 0.12); border-radius: 999px;
        background: rgba(255, 255, 255, 0.88);
        backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
        box-shadow: 0 10px 26px rgba(15, 27, 45, 0.14);
      }
      .wf3d-dock button { background: transparent; padding: 6px 10px; min-height: 30px; }
      .wf3d-zoom { right: 14px; bottom: 64px; }
    }
  `;
  document.head.appendChild(style);
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function makeCanvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return c;
}

function applyRightGussetPatches(ctx, halfW, fh, spec, maskBarcode) {
  const { heading, email, barcode } = spec.patches;
  ctx.save();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';

  // 1. "Quality Assureance" -> "Quality Assurance"
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(
    heading.x0 * halfW,
    heading.y0 * fh,
    (heading.x1 - heading.x0) * halfW,
    (heading.y1 - heading.y0) * fh
  );
  const headFontPx = Math.round((heading.y1 - heading.y0) * fh * 0.66);
  ctx.fillStyle = spec.ink;
  ctx.font = `800 ${headFontPx}px "Plus Jakarta Sans", Arial, sans-serif`;
  ctx.fillText('Quality Assurance', heading.cx * halfW, heading.cy * fh, halfW * 0.78);

  // 2. "mike.awuah@wellfulhome.com" -> "wellfulhome@gmail.com"
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(
    email.x0 * halfW,
    email.y0 * fh,
    (email.x1 - email.x0) * halfW,
    (email.y1 - email.y0) * fh
  );
  const emailFontPx = Math.max(11, Math.round((email.y1 - email.y0) * fh * 0.54));
  ctx.fillStyle = spec.ink;
  ctx.font = `600 ${emailFontPx}px "Plus Jakarta Sans", Arial, sans-serif`;
  ctx.fillText('wellfulhome@gmail.com', email.cx * halfW, email.cy * fh, halfW * 0.74);

  // 3. Optional barcode mask (off by default — set maskBarcode: true to hide)
  if (maskBarcode && barcode) {
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(
      barcode.x0 * halfW,
      barcode.y0 * fh,
      (barcode.x1 - barcode.x0) * halfW,
      (barcode.y1 - barcode.y0) * fh
    );
  }
  ctx.restore();
}

function buildFaceTextures(img, spec, maxAnisotropy, maskBarcode) {
  const iw = img.naturalWidth;
  const ih = img.naturalHeight;
  const [L0, L1, R0, R1] = spec.vx;
  const [B_TOP, T_TOP, F_TOP, F_BOT, BOT_F_END, BOT_B_START] = spec.hy;
  const insX = 0.0008;
  const insY = 0.0005;

  const blit = (ctx, x0, y0, x1, y1, dx, dy, dw, dh, rot180 = false) => {
    const sx = (x0 + insX) * iw;
    const sy = (y0 + insY) * ih;
    const sw = Math.max(1, (x1 - insX) * iw - sx);
    const sh = Math.max(1, (y1 - insY) * ih - sy);
    ctx.save();
    if (rot180) {
      ctx.translate(dx + dw / 2, dy + dh / 2);
      ctx.rotate(Math.PI);
      ctx.drawImage(img, sx, sy, sw, sh, -dw / 2, -dh / 2, dw, dh);
    } else {
      ctx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);
    }
    ctx.restore();
  };

  const { fw, fh, td, rw } = spec.canvas;
  const halfRW = Math.floor(rw / 2);
  const halfTD = Math.floor(td / 2);

  // +Z Front
  const cFront = makeCanvas(fw, fh);
  blit(cFront.getContext('2d'), L1, F_TOP, R0, F_BOT, 0, 0, fw, fh, false);

  // -Z Back (printed upside-down above top flap)
  const cBack = makeCanvas(fw, fh);
  blit(cBack.getContext('2d'), L1, B_TOP, R0, T_TOP, 0, 0, fw, fh, true);

  // +Y Top
  const cTop = makeCanvas(fw, td);
  blit(cTop.getContext('2d'), L1, T_TOP, R0, F_TOP, 0, 0, fw, td, false);

  // -Y Bottom (front flap on top half, back flap rotated 180 on bottom half)
  const cBot = makeCanvas(fw, td);
  const bc = cBot.getContext('2d');
  blit(bc, L1, F_BOT, R0, BOT_F_END, 0, 0, fw, halfTD, false);
  blit(bc, L1, BOT_B_START, R0, B_TOP, 0, halfTD, fw, td - halfTD, true);

  // -X Left gusset (back-left on left half, front-left on right half)
  const cLeft = makeCanvas(rw, fh);
  const lc = cLeft.getContext('2d');
  blit(lc, L0, B_TOP, L1, T_TOP, 0, 0, halfRW, fh, true);
  blit(lc, L0, F_TOP, L1, F_BOT, halfRW, 0, rw - halfRW, fh, false);

  // +X Right gusset (front-right Quality Assurance on left half, back-right Size Guide on right half)
  const cRight = makeCanvas(rw, fh);
  const rc = cRight.getContext('2d');
  blit(rc, R0, F_TOP, R1, F_BOT, 0, 0, halfRW, fh, false);
  blit(rc, R0, B_TOP, R1, T_TOP, halfRW, 0, rw - halfRW, fh, true);
  applyRightGussetPatches(rc, halfRW, fh, spec, maskBarcode);

  // Three.js BoxGeometry material order: [+X, -X, +Y, -Y, +Z, -Z]
  return [cRight, cLeft, cTop, cBot, cFront, cBack].map((c) => {
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = Math.min(8, maxAnisotropy);
    tex.needsUpdate = true;
    return tex;
  });
}

/**
 * Mounts an interactive, rotatable 3D Wellfulcare pack inside `container`.
 * @param {HTMLElement} container
 * @param {{ size: 'm'|'l'|'xl', textures: Record<string, string>, maskBarcode?: boolean, onFallback?: Function }} config
 */
export function mountWellfulPack3D(container, config) {
  injectScopedStyles();
  container.textContent = '';

  const initialSize = PACK_SPECS[config?.size] ? config.size : 'm';
  const maskBarcode = Boolean(config?.maskBarcode);
  const root = el('div', 'wf3d-root');
  container.appendChild(root);

  const stage = el('div', 'wf3d-stage');
  const zoomWrap = el('div', 'wf3d-zoom');
  zoomWrap.setAttribute('aria-label', '3D zoom controls');

  const zoomInBtn = el('button', '', '+');
  zoomInBtn.type = 'button';
  zoomInBtn.title = 'Zoom in';
  zoomInBtn.setAttribute('aria-label', 'Zoom in on 3D pack');

  const zoomOutBtn = el('button', '', '−');
  zoomOutBtn.type = 'button';
  zoomOutBtn.title = 'Zoom out';
  zoomOutBtn.setAttribute('aria-label', 'Zoom out of 3D pack');

  zoomWrap.append(zoomInBtn, el('span', 'wf3d-zoom-sep'), zoomOutBtn);
  zoomWrap.addEventListener('pointerdown', (e) => e.stopPropagation());
  zoomWrap.addEventListener('dblclick', (e) => e.stopPropagation());
  stage.appendChild(zoomWrap);
  root.appendChild(stage);

  // Top bar
  const topbar = el('div', 'wf3d-topbar');
  const meta = el('div', 'wf3d-meta');
  const titleEl = el('div', 'wf3d-title');
  const subEl = el('div', 'wf3d-sub');
  meta.append(titleEl, subEl);

  const actions = el('div', 'wf3d-actions');
  const statusEl = el('span', 'wf3d-pill', 'Loading 3D…');
  const fsBtn = el('button', 'wf3d-btn-icon', 'Expand');
  fsBtn.type = 'button';
  fsBtn.setAttribute('aria-label', 'Toggle fullscreen 3D view');
  actions.append(statusEl, fsBtn);

  topbar.append(meta, actions);
  root.appendChild(topbar);

  // Bottom dock
  const dock = el('nav', 'wf3d-dock');
  dock.setAttribute('aria-label', '3D pack camera angles');
  const viewNames = [
    ['hero', 'Hero'],
    ['front', 'Front'],
    ['back', 'Back'],
    ['left', 'Left'],
    ['right', 'Right'],
    ['top', 'Top'],
    ['bottom', 'Bottom'],
  ];
  const viewButtons = new Map();
  for (const [key, label] of viewNames) {
    const btn = el('button', key === 'hero' ? 'active' : '', label);
    btn.type = 'button';
    btn.dataset.view = key;
    dock.appendChild(btn);
    viewButtons.set(key, btn);
  }
  dock.appendChild(el('span', 'wf3d-sep'));
  const spinBtn = el('button', '', 'Spin');
  spinBtn.type = 'button';
  dock.appendChild(spinBtn);
  root.appendChild(dock);

  // Initialize WebGL safely
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  } catch (err) {
    statusEl.textContent = '3D unavailable';
    const fb = el('div', 'wf3d-fallback');
    fb.appendChild(el('p', '', 'Interactive 3D view is not supported by this browser or device.'));
    if (typeof config?.onFallback === 'function') {
      const backBtn = el('button', 'wf3d-btn-icon', 'Back to Photos');
      backBtn.type = 'button';
      backBtn.addEventListener('click', () => config.onFallback());
      fb.appendChild(backBtn);
    }
    root.appendChild(fb);
    return { resize() {}, loadSize() {}, destroy() {} };
  }

  const getSize = () => ({
    w: Math.max(1, stage.clientWidth || root.clientWidth),
    h: Math.max(1, stage.clientHeight || root.clientHeight),
  });

  const { w: initW, h: initH } = getSize();
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, initW / initH, 0.1, 100);

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(initW, initH);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.03;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  stage.appendChild(renderer.domElement);

  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  pmrem.dispose();

  scene.add(new THREE.HemisphereLight(0xffffff, 0xcbd5e1, 0.65));

  const key = new THREE.DirectionalLight(0xfffaf2, 1.45);
  key.position.set(4.5, 6.5, 5.0);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.near = 1;
  key.shadow.camera.far = 20;
  key.shadow.bias = -0.0005;
  scene.add(key);

  const fill = new THREE.DirectionalLight(0xdce9ff, 0.55);
  fill.position.set(-5.0, 2.5, 3.0);
  scene.add(fill);

  const rim = new THREE.DirectionalLight(0xffffff, 0.7);
  rim.position.set(-2.0, 4.0, -5.0);
  scene.add(rim);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.07;
  controls.enablePan = false;
  controls.minDistance = 2.4;
  controls.maxDistance = 9.0;
  controls.autoRotateSpeed = 1.3;

  const materials = Array.from({ length: 6 }, () => new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    roughness: 0.40,
    clearcoat: 0.28,
    clearcoatRoughness: 0.32,
  }));

  const mesh = new THREE.Mesh(new THREE.BoxGeometry(1.8, 2.2, 1.7), materials);
  mesh.castShadow = true;
  scene.add(mesh);

  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(12, 12),
    new THREE.ShadowMaterial({ color: 0x0f1b2d, opacity: 0.16 })
  );
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const VIEWS = {
    hero:   new THREE.Vector3(3.1, 1.35, 4.1),
    front:  new THREE.Vector3(0, 0, 5.0),
    back:   new THREE.Vector3(0, 0, -5.0),
    left:   new THREE.Vector3(-4.8, 0, 0),
    right:  new THREE.Vector3(4.8, 0, 0),
    top:    new THREE.Vector3(0, 5.0, 0.15),
    bottom: new THREE.Vector3(0, -5.0, 0.15),
  };

  // Spherical orbit interpolation so opposite flips glide around the pack
  let camAnim = null;
  function goTo(name, instant = false) {
    const target = VIEWS[name];
    if (!target) return;
    for (const [k, btn] of viewButtons.entries()) {
      btn.classList.toggle('active', k === name);
    }
    if (instant) {
      camAnim = null;
      camera.position.copy(target);
      controls.update();
      return;
    }
    const fromSph = new THREE.Spherical().setFromVector3(camera.position);
    const toSph = new THREE.Spherical().setFromVector3(target);
    let dTheta = toSph.theta - fromSph.theta;
    while (dTheta > Math.PI) dTheta -= Math.PI * 2;
    while (dTheta < -Math.PI) dTheta += Math.PI * 2;
    camAnim = {
      t0: performance.now(),
      duration: 580,
      fromSph,
      toSph,
      dTheta,
    };
  }

  for (const [key, btn] of viewButtons.entries()) {
    btn.addEventListener('click', () => goTo(key));
  }
  controls.addEventListener('start', () => { camAnim = null; });
  renderer.domElement.addEventListener('dblclick', () => goTo('hero'));

  function syncZoomButtons() {
    const dist = camera.position.distanceTo(controls.target);
    zoomInBtn.disabled = dist <= controls.minDistance + 0.05;
    zoomOutBtn.disabled = dist >= controls.maxDistance - 0.05;
  }

  function zoomBy(factor) {
    const offset = camera.position.clone().sub(controls.target);
    const currentDist = offset.length();
    const nextDist = THREE.MathUtils.clamp(
      currentDist * factor,
      controls.minDistance,
      controls.maxDistance
    );
    if (Math.abs(nextDist - currentDist) < 0.005) {
      syncZoomButtons();
      return;
    }
    const fromSph = new THREE.Spherical().setFromVector3(offset);
    const toSph = fromSph.clone();
    toSph.radius = nextDist;
    camAnim = {
      t0: performance.now(),
      duration: 240,
      fromSph,
      toSph,
      dTheta: 0,
    };
  }

  zoomInBtn.addEventListener('click', () => zoomBy(0.8));
  zoomOutBtn.addEventListener('click', () => zoomBy(1.25));
  controls.addEventListener('change', syncZoomButtons);

  spinBtn.addEventListener('click', () => {
    controls.autoRotate = !controls.autoRotate;
    spinBtn.classList.toggle('active', controls.autoRotate);
  });

  // Fullscreen toggle (overlay fallback works reliably on iOS Safari too)
  let isFs = false;
  function setFs(next) {
    isFs = next;
    root.classList.toggle('wf3d-fs', isFs);
    document.body.style.overflow = isFs ? 'hidden' : '';
    fsBtn.textContent = isFs ? 'Close' : 'Expand';
    resize();
  }
  fsBtn.addEventListener('click', () => setFs(!isFs));
  const onKeyDown = (e) => {
    if (e.key === 'Escape' && isFs) setFs(false);
  };
  document.addEventListener('keydown', onKeyDown);

  let loadToken = 0;
  function disposeCurrentMaps() {
    for (const mat of materials) {
      if (mat.map) {
        mat.map.dispose();
        mat.map = null;
      }
    }
  }

  function loadSize(sizeKey) {
    const spec = PACK_SPECS[sizeKey] || PACK_SPECS.m;
    const url = config?.textures?.[sizeKey];
    if (!url) {
      statusEl.textContent = 'Texture missing';
      return;
    }

    const token = ++loadToken;
    root.style.setProperty('--wf3d-accent', spec.accent);
    titleEl.textContent = spec.label;
    subEl.textContent = spec.subtitle;
    statusEl.textContent = 'Loading…';

    const [W, H, D] = spec.dims;
    mesh.geometry.dispose();
    mesh.geometry = new THREE.BoxGeometry(W, H, D);
    floor.position.y = -H / 2 - 0.015;
    goTo('hero', true);

    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      if (token !== loadToken) return;
      disposeCurrentMaps();
      const maps = buildFaceTextures(img, spec, renderer.capabilities.getMaxAnisotropy(), maskBarcode);
      maps.forEach((m, i) => {
        materials[i].map = m;
        materials[i].needsUpdate = true;
      });
      statusEl.textContent = 'Drag to rotate · +/- to zoom';
      syncZoomButtons();
    };
    img.onerror = () => {
      if (token !== loadToken) return;
      statusEl.textContent = 'Image failed to load';
    };
    img.src = url;
  }

  function resize() {
    const { w, h } = getSize();
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  }

  const ro = new ResizeObserver(() => resize());
  ro.observe(stage);

  let rafId = 0;
  let destroyed = false;
  function loop(now) {
    if (destroyed) return;
    rafId = requestAnimationFrame(loop);
    if (camAnim) {
      const k = Math.min((now - camAnim.t0) / camAnim.duration, 1);
      const e = 1 - Math.pow(1 - k, 3);
      const r = camAnim.fromSph.radius + (camAnim.toSph.radius - camAnim.fromSph.radius) * e;
      const phi = camAnim.fromSph.phi + (camAnim.toSph.phi - camAnim.fromSph.phi) * e;
      const theta = camAnim.fromSph.theta + camAnim.dTheta * e;
      camera.position.setFromSphericalCoords(r, Math.max(0.05, Math.min(Math.PI - 0.05, phi)), theta);
      if (k >= 1) camAnim = null;
    }
    controls.update();
    renderer.render(scene, camera);
  }

  loadSize(initialSize);
  rafId = requestAnimationFrame(loop);

  return {
    resize,
    loadSize,
    destroy() {
      destroyed = true;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      document.removeEventListener('keydown', onKeyDown);
      if (isFs) document.body.style.overflow = '';
      disposeCurrentMaps();
      materials.forEach((m) => m.dispose());
      mesh.geometry.dispose();
      floor.geometry.dispose();
      floor.material.dispose();
      envTex.dispose();
      controls.dispose();
      renderer.dispose();
      container.textContent = '';
    },
  };
}