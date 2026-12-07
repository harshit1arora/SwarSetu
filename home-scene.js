// Home hero: a phone handset speaks a stream of Indian-script letters that zigzag
// into a floating debit card; when the phrase lands the card warms and a ₹ appears.
// "Your voice, in your language, becomes banking." Loaded on demand by home.js.
import * as THREE from '/three.module.min.js';

const LETTERS = ['अ', 'ক', 'த', 'ગ', 'ਪ', 'ಕ', 'ఒ', 'ମ', 'ह'];
const GLYPH_FONT = '"Nirmala UI","Noto Sans","Noto Sans Devanagari","Noto Sans Bengali","Noto Sans Tamil",system-ui,sans-serif';

function textTexture(draw, width = 128, height = 128) {
  const canvas = document.createElement('canvas');
  canvas.width = width; canvas.height = height;
  draw(canvas.getContext('2d'), width, height);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}
function glyph(letter, color) {
  return textTexture((ctx, w, h) => {
    ctx.fillStyle = color; ctx.font = `500 86px ${GLYPH_FONT}`;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(letter, w / 2, h / 2 + 4);
  });
}
function roundedRect(width, height, radius) {
  const shape = new THREE.Shape();
  const x = -width / 2, y = -height / 2;
  shape.moveTo(x + radius, y);
  shape.lineTo(x + width - radius, y); shape.quadraticCurveTo(x + width, y, x + width, y + radius);
  shape.lineTo(x + width, y + height - radius); shape.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
  shape.lineTo(x + radius, y + height); shape.quadraticCurveTo(x, y + height, x, y + height - radius);
  shape.lineTo(x, y + radius); shape.quadraticCurveTo(x, y, x + radius, y);
  return shape;
}
const smooth = (a, b, x) => { const t = Math.min(Math.max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t); };
const triangle = x => (2 / Math.PI) * Math.asin(Math.sin(x));

export async function start({canvas, container, lite}) {
  const renderer = new THREE.WebGLRenderer({canvas, antialias: !lite, alpha: true, powerPreference: 'low-power'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, lite ? 1.5 : 2));
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1.4, 0.1, 60);
  camera.position.set(0, 0, 11);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x9a8a78, 1.5));
  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  key.position.set(-3, 4, 7);
  scene.add(key);

  const rig = new THREE.Group();
  scene.add(rig);

  // Debit card: matte brand-purple body, chip, contactless mark, a row of dots and a hidden ₹.
  const W = 3.4, H = W / 1.586, DEPTH = 0.07;
  const card = new THREE.Group();
  card.position.set(1.45, 0.15, 0);
  rig.add(card);
  const cardMaterial = new THREE.MeshStandardMaterial({roughness: 0.82, metalness: 0, emissiveIntensity: 0});
  const body = new THREE.Mesh(new THREE.ExtrudeGeometry(roundedRect(W, H, 0.22), {
    depth: DEPTH, bevelEnabled: true, bevelThickness: 0.02, bevelSize: 0.02,
    bevelSegments: lite ? 1 : 3, curveSegments: lite ? 6 : 14
  }).center(), cardMaterial);
  card.add(body);
  const face = DEPTH / 2 + 0.025;
  const chip = new THREE.Mesh(
    new THREE.ExtrudeGeometry(roundedRect(0.52, 0.4, 0.07), {depth: 0.015, bevelEnabled: false, curveSegments: 6}).center(),
    new THREE.MeshStandardMaterial({color: 0xd8b878, roughness: 0.5, metalness: 0.35})
  );
  chip.position.set(-W / 2 + 0.68, 0.18, face);
  card.add(chip);
  const markMaterial = new THREE.MeshStandardMaterial({roughness: 0.9, transparent: true, opacity: 0.85});
  for (let i = 0; i < 3; i++) {
    const arc = new THREE.Mesh(new THREE.TorusGeometry(0.1 + i * 0.075, 0.016, 6, lite ? 12 : 20, Math.PI * 0.55), markMaterial);
    arc.rotation.z = -Math.PI * 0.275;
    arc.position.set(-W / 2 + 1.12, 0.18, face);
    card.add(arc);
  }
  const detailMaterial = new THREE.MeshBasicMaterial({transparent: true});
  const details = new THREE.Mesh(new THREE.PlaneGeometry(W * 0.84, 0.42), detailMaterial);
  details.position.set(0, -0.5, face + 0.001);
  card.add(details);
  const rupeeMaterial = new THREE.MeshBasicMaterial({transparent: true, opacity: 0, depthWrite: false});
  const rupee = new THREE.Mesh(new THREE.PlaneGeometry(0.95, 0.95), rupeeMaterial);
  rupee.position.set(W / 2 - 0.72, 0.28, face + 0.002);
  card.add(rupee);
  const target = new THREE.Object3D();
  target.position.set(-0.2, 0.05, face + 0.1);
  card.add(target);

  // Phone handset: a curved grip with ear and mouth cups.
  const handset = new THREE.Group();
  handset.position.set(-3.05, -0.25, 0.4);
  handset.rotation.set(0.15, 0.45, -0.55);
  rig.add(handset);
  const handsetMaterial = new THREE.MeshStandardMaterial({roughness: 0.72, metalness: 0});
  const grip = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0.18, 0.95, 0), new THREE.Vector3(-0.12, 0.5, 0),
    new THREE.Vector3(-0.2, 0, 0), new THREE.Vector3(-0.12, -0.5, 0), new THREE.Vector3(0.18, -0.95, 0)
  ]);
  handset.add(new THREE.Mesh(new THREE.TubeGeometry(grip, lite ? 16 : 32, 0.16, lite ? 8 : 14), handsetMaterial));
  for (const y of [0.98, -0.98]) {
    const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.24, 0.24, lite ? 14 : 24), handsetMaterial);
    cup.rotation.z = Math.PI / 2;
    cup.position.set(0.28, y, 0);
    handset.add(cup);
  }
  const emitter = new THREE.Object3D();
  emitter.position.set(0.5, -0.98, 0);
  handset.add(emitter);

  // Thin sound arcs that pulse from the mouthpiece while it is speaking.
  const waveMaterials = [];
  const waves = [0, 1, 2].map(i => {
    const material = new THREE.MeshBasicMaterial({transparent: true, opacity: 0, depthWrite: false});
    waveMaterials.push(material);
    const arc = new THREE.Mesh(new THREE.TorusGeometry(0.28, 0.014, 6, 24, Math.PI * 0.6), material);
    arc.rotation.z = -Math.PI * 0.3;
    rig.add(arc);
    return {arc, material, offset: i / 3};
  });

  // The letter stream.
  const letterCount = lite ? 5 : LETTERS.length;
  const letters = LETTERS.slice(0, letterCount).map((letter, i) => {
    const material = new THREE.SpriteMaterial({transparent: true, depthWrite: false, opacity: 0});
    const sprite = new THREE.Sprite(material);
    rig.add(sprite);
    return {letter, sprite, material, phase: i * 1.3, landed: false};
  });
  const SPACING = lite ? 0.45 : 0.32, TRAVEL = 2.8;
  const ARRIVE = (letterCount - 1) * SPACING + TRAVEL;
  const CYCLE = ARRIVE + 3.4;

  function applyTheme() {
    const css = getComputedStyle(document.body);
    const read = (name, fallback) => (css.getPropertyValue(name).trim() || fallback);
    const accent = read('--accent', '#B5531B'), ink = read('--ink', '#141414'), paper = read('--card-mark', '#F6E7D6');
    cardMaterial.color.set(read('--brand-card', '#42265E'));
    cardMaterial.emissive.set(read('--orb-light', '#E9A06A'));
    handsetMaterial.color.set(ink);
    markMaterial.color.set(paper);
    for (const w of waves) w.material.color.set(accent);
    if (detailMaterial.map) detailMaterial.map.dispose();
    detailMaterial.map = textTexture((ctx, w, h) => {
      ctx.fillStyle = paper; ctx.globalAlpha = 0.85;
      for (let g = 0; g < 4; g++) for (let d = 0; d < 4; d++) {
        ctx.beginPath(); ctx.arc(28 + g * 124 + d * 22, h / 2, 6.5, 0, Math.PI * 2); ctx.fill();
      }
    }, 512, 64);
    if (rupeeMaterial.map) rupeeMaterial.map.dispose();
    rupeeMaterial.map = textTexture((ctx, w, h) => {
      ctx.fillStyle = paper; ctx.font = `600 104px ${GLYPH_FONT}`;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('₹', w / 2, h / 2 + 6);
    });
    for (const item of letters) {
      if (item.material.map) item.material.map.dispose();
      item.material.map = glyph(item.letter, ink);
      item.material.needsUpdate = true;
    }
    detailMaterial.needsUpdate = rupeeMaterial.needsUpdate = true;
  }
  applyTheme();

  function resize() {
    const {width, height} = container.getBoundingClientRect();
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    rig.scale.setScalar(Math.min(1, camera.aspect / 1.45));
  }
  resize();
  new ResizeObserver(resize).observe(container);

  const tilt = {x: 0, y: 0};
  if (matchMedia('(pointer: fine)').matches) {
    window.addEventListener('pointermove', event => {
      tilt.y = (event.clientX / innerWidth - 0.5) * 0.5;
      tilt.x = (event.clientY / innerHeight - 0.5) * 0.3;
    }, {passive: true});
  }

  const from = new THREE.Vector3(), to = new THREE.Vector3(), mid = new THREE.Vector3();
  const dir = new THREE.Vector3(), perp = new THREE.Vector3(), point = new THREE.Vector3();
  let glow = 0, bloomed = false, running = false, onScreen = true, frame = 0, last = 0, time = 0;

  // The whole loop runs at double speed: letters, glow, the ₹ moment and the card's sway.
  const SPEED = 2;
  function frameAt(dt) {
    time += dt * SPEED;
    const t = time % CYCLE;

    card.rotation.y = -0.38 + Math.sin(time * 0.32) * 0.2 + tilt.y * 0.8;
    card.rotation.x = 0.12 + Math.sin(time * 0.25) * 0.06 + tilt.x * 0.6;
    card.position.y = 0.15 + Math.sin(time * 0.6) * 0.08;
    handset.position.y = -0.25 + Math.sin(time * 0.8 + 1) * 0.06;
    rig.rotation.y += (tilt.y * 0.25 - rig.rotation.y) * 0.05;
    rig.rotation.x += (tilt.x * 0.2 - rig.rotation.x) * 0.05;
    rig.position.y = -Math.min(window.scrollY, 900) * 0.0012;
    rig.updateMatrixWorld(true);

    emitter.getWorldPosition(from); rig.worldToLocal(from);
    target.getWorldPosition(to); rig.worldToLocal(to);
    dir.subVectors(to, from);
    const length = dir.length();
    dir.normalize();
    perp.set(-dir.y, dir.x, 0).normalize();
    mid.lerpVectors(from, to, 0.5).add(perp.clone().multiplyScalar(length * 0.18));

    const speaking = t < (letterCount - 1) * SPACING + 0.6;
    for (const w of waves) {
      const p = ((time * 0.9 + w.offset) % 1);
      w.arc.position.copy(from);
      w.arc.scale.setScalar(0.6 + p * 1.4);
      w.material.opacity = speaking ? (1 - p) * 0.55 : w.material.opacity * 0.9;
    }

    letters.forEach((item, i) => {
      const raw = (t - i * SPACING) / TRAVEL;
      if (raw <= 0 || raw >= 1.05) {
        item.material.opacity = 0;
        if (raw <= 0) item.landed = false;
        return;
      }
      const u = Math.min(raw, 1);
      const e = u * u * (3 - 2 * u) * 0.35 + u * 0.65;
      const a = 1 - e;
      point.set(0, 0, 0)
        .addScaledVector(from, a * a).addScaledVector(mid, 2 * a * e).addScaledVector(to, e * e);
      const envelope = Math.sin(Math.PI * e);
      point.addScaledVector(perp, triangle(e * Math.PI * 6 + item.phase) * 0.32 * envelope);
      point.z += Math.sin(e * Math.PI * 4 + item.phase) * 0.35 * envelope;
      item.sprite.position.copy(point);
      const size = 0.5 * (1 - 0.55 * smooth(0.7, 1, e));
      item.sprite.scale.set(size, size, 1);
      item.material.opacity = smooth(0, 0.08, e) * (1 - smooth(0.88, 1, u));
      if (raw >= 1 && !item.landed) { item.landed = true; glow = Math.max(glow, 0.12); }
    });

    if (t < ARRIVE) bloomed = false;
    else if (!bloomed) { bloomed = true; glow = 0.55; }
    glow *= Math.exp(-dt * 2.4);
    cardMaterial.emissiveIntensity = glow;
    const shown = smooth(ARRIVE, ARRIVE + 0.35, t) * (1 - smooth(ARRIVE + 2.4, ARRIVE + 3.1, t));
    rupeeMaterial.opacity = shown;
    rupee.scale.setScalar(0.85 + 0.15 * shown);
    renderer.render(scene, camera);
  }
  function tick(now) {
    frame = 0;
    if (!running) return;
    const dt = Math.min((now - (last || now)) / 1000, 0.05);
    last = now;
    frameAt(dt);
    frame = requestAnimationFrame(tick);
  }
  function update() {
    const shouldRun = onScreen && !document.hidden;
    if (shouldRun === running) return;
    running = shouldRun;
    last = 0;
    if (running && !frame) frame = requestAnimationFrame(tick);
  }
  new MutationObserver(() => { applyTheme(); if (!running) frameAt(0); })
    .observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
  new IntersectionObserver(([entry]) => { onScreen = entry.isIntersecting; update(); }).observe(container);
  document.addEventListener('visibilitychange', update);
  canvas.addEventListener('webglcontextlost', () => container.classList.remove('scene-ready'));

  frameAt(0);
  update();
  return true;
}
