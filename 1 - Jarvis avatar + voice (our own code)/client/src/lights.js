// Theatre lighting for reactions: spotlight, colour washes, party lights, fades.
// Two layers, both eased in and out:
//   * 3D: her real lights get dimmed / tinted, and a SpotLight aimed at her head fades up.
//   * screen: a vignette (dark edges, bright circle following her head) + a colour wash, so the
//     whole stage changes mood, not just her body.
// Server sends {type: "light", preset, ms}; app.js calls stageLight(preset, ms).
import * as THREE from 'three';

const PRESETS = {
  //          dim: stage darkness 0-1, tint: wash colour + strength, spot: spotlight colour + power,
  //          keyTint: colour her own lights take on, party: cycle hues
  spotlight: { dim: 0.6, tint: null, spot: [0xffffff, 6], keyTint: null },
  gold:      { dim: 0.25, tint: ['#ffc94d', 0.22], spot: [0xffd27a, 5], keyTint: 0xffe2a8 },
  pink:      { dim: 0.15, tint: ['#ff7eb6', 0.2], spot: [0xffb3d1, 3], keyTint: 0xffd6e7 },
  blue:      { dim: 0.55, tint: ['#3b6fd8', 0.28], spot: [0x9cc3ff, 4], keyTint: 0xa9c4ff },
  sleepy:    { dim: 0.5, tint: ['#5b3fa6', 0.25], spot: [0xc8b6ff, 2.5], keyTint: 0xc9bdf2 },
  party:     { dim: 0.45, tint: ['#ff4fa3', 0.3], spot: [0xffffff, 6], keyTint: null, party: true },
  angry:     { dim: 0.45, tint: ['#e0262b', 0.32], spot: [0xff5a4a, 5], keyTint: 0xff9a8a },
  flash:     { dim: 0, tint: ['#ffffff', 0.7], spot: null, keyTint: null, fadeIn: 40, fadeOut: 500 },
};

let ctx = null;          // { scene, camera, renderer, getHead }
let lights = [];         // [{ light, color, intensity }] originals of her own lights
let spot = null;
let vignette = null, wash = null;
let active = null;       // { p, t0, ms, fadeIn, fadeOut }

export function initStageLights(scene, camera, renderer, getHead) {
  ctx = { scene, camera, renderer, getHead };
  scene.traverse((o) => {
    if (o.isLight && !o.userData.stage) lights.push({ light: o, color: o.color.clone(), intensity: o.intensity });
  });
  spot = new THREE.SpotLight(0xffffff, 0, 6, Math.PI / 9, 0.6, 1.2);
  spot.userData.stage = true;
  spot.position.set(0.4, 3.2, 1.6);
  scene.add(spot, spot.target);

  const layer = (z, blend) => {
    const d = document.createElement('div');
    Object.assign(d.style, { position: 'fixed', inset: '0', pointerEvents: 'none', zIndex: z,
      opacity: '0', mixBlendMode: blend || 'normal', transition: 'none' });
    document.body.appendChild(d);
    return d;
  };
  vignette = layer(850);
  wash = layer(851, 'soft-light');
  requestAnimationFrame(tick);
}

export function stageLight(preset, ms = 4000) {
  const p = PRESETS[preset];
  if (!p || !ctx) return;
  active = { p, preset, t0: performance.now(), ms, fadeIn: p.fadeIn ?? 450, fadeOut: p.fadeOut ?? 900 };
}

const _c = new THREE.Color();
function tick(now) {
  requestAnimationFrame(tick);
  if (!active) return;
  const { p, t0, ms, fadeIn, fadeOut } = active;
  const t = now - t0;
  // envelope: ease in, hold, ease out
  let k = t < fadeIn ? t / fadeIn : t < fadeIn + ms ? 1 : 1 - (t - fadeIn - ms) / fadeOut;
  if (k <= 0) { k = 0; active = null; }
  k = k * k * (3 - 2 * k);

  // her own lights: dim + tint
  for (const { light, color, intensity } of lights) {
    light.intensity = intensity * (1 - p.dim * 0.7 * k);
    if (p.keyTint != null) light.color.copy(color).lerp(_c.set(p.keyTint), 0.6 * k);
    else light.color.copy(color);
  }

  // where her head is on screen (for the spotlight circle) and in 3D (for the SpotLight)
  const head = ctx.getHead?.();
  let sx = innerWidth / 2, sy = innerHeight * 0.3, r = Math.min(innerWidth, innerHeight) * 0.35;
  if (head) {
    const pos = head.getWorldPosition(new THREE.Vector3());
    spot.target.position.copy(pos).add(new THREE.Vector3(0, -0.35, 0));
    const c = pos.clone().project(ctx.camera);
    const rect = ctx.renderer.domElement.getBoundingClientRect();
    sx = rect.left + (c.x + 1) / 2 * rect.width;
    sy = rect.top + (1 - c.y) / 2 * rect.height;
    const below = pos.clone().add(new THREE.Vector3(0, -0.9, 0)).project(ctx.camera);
    r = Math.max(120, Math.abs((1 - below.y) / 2 * rect.height + rect.top - sy) * 0.95);
  }

  // party: cycle hues on the wash and the spotlight
  let washColor = p.tint?.[0];
  let spotColor = p.spot?.[0];
  if (p.party) {
    const hue = ((now - t0) / 700) % 1;
    washColor = `hsl(${Math.round(hue * 360)}, 95%, 60%)`;
    spotColor = _c.setHSL((hue + 0.5) % 1, 0.9, 0.65).getHex();
  }

  if (p.spot) {
    spot.color.set(spotColor);
    spot.intensity = p.spot[1] * k;
  } else spot.intensity = 0;

  vignette.style.opacity = String(p.dim * k);
  vignette.style.background =
    `radial-gradient(circle ${Math.round(r)}px at ${Math.round(sx)}px ${Math.round(sy + r * 0.55)}px, ` +
    `rgba(0,0,0,0) 0%, rgba(0,0,0,0) 55%, rgba(5,5,15,0.92) 100%)`;
  if (p.tint) {
    wash.style.background = washColor;
    wash.style.opacity = String(p.tint[1] * k * 2.2);
  } else wash.style.opacity = '0';

  if (!active) {   // finished: restore exactly
    for (const { light, color, intensity } of lights) { light.intensity = intensity; light.color.copy(color); }
    spot.intensity = 0;
    vignette.style.opacity = wash.style.opacity = '0';
  }
}
