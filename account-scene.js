// Sign-in page: the home page's debit card floats in front of a matte padlock while a few
// Indian-script letters drift around them. Typing makes the shackle pulse, a successful
// sign-in clicks it open and slides the card forward, a wrong password shakes the lock.
// Loaded on demand by account-ui.js only when WebGL works and motion is allowed.
import * as THREE from '/three.module.min.js';

const LETTERS = ['अ', 'ক', 'த', 'ગ', 'ਪ'];
const GLYPH_FONT = '"Nirmala UI","Noto Sans","Noto Sans Devanagari","Noto Sans Bengali","Noto Sans Tamil",system-ui,sans-serif';

function textTexture(draw, width = 128, height = 128) {
  const canvas = document.createElement('canvas');
  canvas.width = width; canvas.height = height;
  draw(canvas.getContext('2d'), width, height);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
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
const clamp01 = x => Math.min(Math.max(x, 0), 1);
const ease = x => { const t = clamp01(x); return t * t * (3 - 2 * t); };
const easeOutBack = x => { const t = clamp01(x) - 1; return 1 + 2.2 * t * t * t + 1.2 * t * t; };

export function start({canvas, container, lite}) {
  const renderer = new THREE.WebGLRenderer({canvas, antialias: !lite, alpha: true, powerPreference: 'low-power'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, lite ? 1.5 : 2));
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 60);
  camera.position.set(0, 0, 12);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x9a8a78, 1.45));
  const key = new THREE.DirectionalLight(0xffffff, 1.5);
  key.position.set(-3, 5, 7);
  scene.add(key);

  const rig = new THREE.Group();
  scene.add(rig);
  const curve = lite ? 8 : 16;

  // Padlock: a rounded matte body with a keyhole, and a U-shaped shackle that can lift and swing.
  const lock = new THREE.Group();
  lock.position.set(-0.55, 0.15, -0.9);
  rig.add(lock);
  const lockMaterial = new THREE.MeshStandardMaterial({roughness: 0.88, metalness: 0});
  const LW = 2.7, LH = 2.2, LD = 1.0;
  const lockBody = new THREE.Mesh(new THREE.ExtrudeGeometry(roundedRect(LW, LH, 0.38), {
    depth: LD, bevelEnabled: true, bevelThickness: 0.08, bevelSize: 0.08, bevelSegments: lite ? 2 : 4, curveSegments: curve,
  }).center(), lockMaterial);
  lockBody.position.y = -0.55;
  lock.add(lockBody);
  const holeMaterial = new THREE.MeshStandardMaterial({roughness: 0.95, metalness: 0});
  const holeTop = new THREE.Mesh(new THREE.CircleGeometry(0.2, curve * 2), holeMaterial);
  holeTop.position.set(0, -0.4, LD / 2 + 0.085);
  const holeSlot = new THREE.Mesh(new THREE.PlaneGeometry(0.16, 0.5), holeMaterial);
  holeSlot.position.set(0, -0.68, LD / 2 + 0.085);
  lock.add(holeTop, holeSlot);

  // The shackle pivots around its left leg, so opening lifts it and swings the right leg out.
  const shackleMaterial = new THREE.MeshStandardMaterial({roughness: 0.6, metalness: 0.15});
  const R = 0.82, T = 0.17, LEG = 0.62;
  const pivot = new THREE.Group();
  pivot.position.set(-R, 0.55, 0);
  lock.add(pivot);
  const shackle = new THREE.Group();
  shackle.position.x = R;
  pivot.add(shackle);
  const arch = new THREE.Mesh(new THREE.TorusGeometry(R, T, lite ? 8 : 14, lite ? 18 : 36, Math.PI), shackleMaterial);
  arch.position.y = LEG;
  shackle.add(arch);
  for (const x of [-R, R]) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(T, T, LEG + 0.2, lite ? 8 : 14), shackleMaterial);
    leg.position.set(x, LEG / 2 - 0.1, 0);
    shackle.add(leg);
  }

  // Debit card: the same matte accent card as the home page.
  const W = 3.3, H = W / 1.586, DEPTH = 0.07;
  const card = new THREE.Group();
  card.position.set(0.75, -0.75, 0.9);
  rig.add(card);
  const cardMaterial = new THREE.MeshStandardMaterial({roughness: 0.82, metalness: 0});
  card.add(new THREE.Mesh(new THREE.ExtrudeGeometry(roundedRect(W, H, 0.22), {
    depth: DEPTH, bevelEnabled: true, bevelThickness: 0.02, bevelSize: 0.02, bevelSegments: lite ? 1 : 3, curveSegments: lite ? 6 : 14,
  }).center(), cardMaterial));
  const face = DEPTH / 2 + 0.025;
  const chip = new THREE.Mesh(
    new THREE.ExtrudeGeometry(roundedRect(0.52, 0.4, 0.07), {depth: 0.015, bevelEnabled: false, curveSegments: 6}).center(),
    new THREE.MeshStandardMaterial({color: 0xd8b878, roughness: 0.55, metalness: 0.3}),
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

  // Letters drifting slowly on wide, tilted orbits around the lock and card.
  const letters = LETTERS.slice(0, lite ? 3 : LETTERS.length).map((letter, i, all) => {
    const material = new THREE.SpriteMaterial({transparent: true, depthWrite: false, opacity: 0.55});
    const sprite = new THREE.Sprite(material);
    rig.add(sprite);
    return {letter, sprite, material, phase: (i / all.length) * Math.PI * 2, rx: 3.1 + (i % 2) * 0.4, ry: 1.9 + (i % 3) * 0.25};
  });

  function applyTheme() {
    const css = getComputedStyle(document.body);
    const read = (name, fallback) => (css.getPropertyValue(name).trim() || fallback);
    const ink = read('--ink', '#141414');
    const muted = read('--muted', '#5E574D'), paper = read('--card-mark', '#F6E7D6'), bg = read('--bg', '#F6F2EA');
    cardMaterial.color.set(read('--brand-card', '#42265E'));
    lockMaterial.color.set(muted);
    shackleMaterial.color.set(ink);
    holeMaterial.color.set(bg);
    markMaterial.color.set(paper);
    if (detailMaterial.map) detailMaterial.map.dispose();
    detailMaterial.map = textTexture((ctx, w, h) => {
      ctx.fillStyle = paper; ctx.globalAlpha = 0.85;
      for (let g = 0; g < 4; g++) for (let d = 0; d < 4; d++) {
        ctx.beginPath(); ctx.arc(28 + g * 124 + d * 22, h / 2, 6.5, 0, Math.PI * 2); ctx.fill();
      }
    }, 512, 64);
    detailMaterial.needsUpdate = true;
    for (const item of letters) {
      if (item.material.map) item.material.map.dispose();
      item.material.map = textTexture((ctx, w, h) => {
        ctx.fillStyle = ink; ctx.font = `500 86px ${GLYPH_FONT}`;
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(item.letter, w / 2, h / 2 + 4);
      });
      item.material.needsUpdate = true;
    }
  }
  applyTheme();

  function resize() {
    const {width, height} = container.getBoundingClientRect();
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    rig.scale.setScalar(Math.min(1, camera.aspect / 1.05) * (camera.aspect < 1.3 ? 1 : 0.95));
  }
  resize();
  new ResizeObserver(resize).observe(container);

  const tilt = {x: 0, y: 0}, eased = {x: 0, y: 0};
  if (matchMedia('(pointer: fine)').matches) {
    window.addEventListener('pointermove', event => {
      tilt.y = (event.clientX / innerWidth - 0.5) * 0.6;
      tilt.x = (event.clientY / innerHeight - 0.5) * 0.4;
    }, {passive: true});
  }

  // State the page can drive.
  let pulse = 0, shakeAt = -1, openAt = -1, time = 0, running = false, onScreen = true, frame = 0, last = 0;
  let opened = null;

  function frameAt(dt) {
    time += dt;
    eased.x += (tilt.x - eased.x) * Math.min(1, dt * 4);
    eased.y += (tilt.y - eased.y) * Math.min(1, dt * 4);

    // Gentle float and mouse tilt.
    rig.rotation.y = -0.18 + eased.y * 0.35;
    rig.rotation.x = 0.06 + eased.x * 0.25;
    card.rotation.y = -0.32 + Math.sin(time * 0.5) * 0.08 + eased.y * 0.9;
    card.rotation.x = 0.1 + Math.sin(time * 0.4) * 0.04 + eased.x * 0.7;
    card.rotation.z = 0.06;
    card.position.y = -0.75 + Math.sin(time * 0.9) * 0.08;
    lock.position.y = 0.15 + Math.sin(time * 0.7 + 1.3) * 0.04;

    // Typing: the shackle breathes up and down a little, fading out when typing stops.
    pulse *= Math.exp(-dt * 2.2);
    const breathe = Math.sin(time * 7) * 0.5 + 0.5;

    // Unlock: lift and swing the shackle, then slide the card forward.
    const sinceOpen = openAt < 0 ? 0 : time - openAt;
    const lift = openAt < 0 ? 0 : easeOutBack(sinceOpen / 0.28);
    const swing = openAt < 0 ? 0 : ease((sinceOpen - 0.18) / 0.3);
    pivot.position.y = 0.55 + lift * 0.42 + pulse * breathe * 0.06;
    pivot.rotation.y = -swing * 0.9;
    const slide = openAt < 0 ? 0 : ease((sinceOpen - 0.3) / 0.45);
    card.position.z = 0.9 + slide * 2.6;
    card.position.x = 0.75 - slide * 0.6;
    card.rotation.y += slide * 0.32;
    if (opened && sinceOpen > 0.8) { opened(); opened = null; }

    // Wrong password: a short, damped side-to-side shake of the lock.
    const sinceShake = shakeAt < 0 ? 9 : time - shakeAt;
    const shake = sinceShake < 0.5 ? Math.sin(sinceShake * 46) * Math.exp(-sinceShake * 7) : 0;
    lock.position.x = -0.55 + shake * 0.16;
    lock.rotation.z = shake * 0.05;

    for (const item of letters) {
      const a = item.phase + time * 0.12;
      item.sprite.position.set(Math.cos(a) * item.rx, Math.sin(a * 1.3) * item.ry * 0.6 + 0.1, Math.sin(a) * 1.6 - 0.4);
      const size = 0.42 + Math.sin(a) * 0.06;
      item.sprite.scale.set(size, size, 1);
      item.material.opacity = 0.3 + 0.25 * (Math.sin(a) * 0.5 + 0.5);
    }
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
  return {
    pulse() { pulse = Math.min(1, pulse + 0.6); },
    shake() { shakeAt = time; },
    // Resolves once the shackle is open and the card has slid forward (about 0.8s).
    unlock() {
      if (openAt >= 0) return Promise.resolve();
      openAt = time;
      // A hidden tab does not render, so do not wait for the animation there.
      if (!running) return Promise.resolve();
      return new Promise(resolve => { opened = resolve; });
    },
  };
}
