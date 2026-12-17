// Ported from our Riko-build add-on (seasonal_hat.js, written by Claude for Alex, Nov-Dec 2026). Own code.
// 🎩 A little seasonal hat on Jarvis's head (Alex 2026-10-29: "can you get little hats? That'd be adorable").
// Built from three.js shapes (no downloads), parented to the head bone so it follows every nod. Season comes from seasonal.js:
// 🎃 witch hat · 🦃 pilgrim hat · 🎄 Santa hat · 🎆 party hat. Off with ?hat=off (localStorage jarvis.hat), back on with ?hat=on.
// Fine-tune the fit live with ?hatY=0.15&hatZ=0&hatS=1 (meters / scale) if it floats or sinks.
import * as THREE from 'three';
import { currentSeason } from './seasonal.js';

const mat = (color, extra = {}) => new THREE.MeshToonMaterial({ color, ...extra });
// 🧶 soft wool / knit look (Alex 11/5): tiny knit "V" stitches in rows + soft fuzz, painted lightly over whatever cloth is there.
// Works on any 2D canvas context; k = texture pixels per 1024. Only touches existing cloth pixels ('source-atop').
// 📏 texture pixels per METER of her body, per clothing part [along u, along v] (measured from Yuzuki.vrm's mesh + UVs, 11/5).
// Patterns are sized in real-world meters and scaled per part with this, so stitches/dots look the same size everywhere (Alex 11/5).
const PPM = [[/Onepiece_00_CLOTH_01/, [908, 908]], [/Onepiece_00_CLOTH_03/, [1896, 1877]], [/Bottoms_01_CLOTH/, [1192, 1177]], [/Body_00_SKIN/, [1642, 1316]]];
const ppmOf = m => (PPM.find(([re]) => re.test(m?.name || '')) || [0, null])[1];
const STITCH_M = 0.011, DOT_R_M = 0.0036, DOTS_PER_M2 = 850;   // knit stitch ≈ 11 mm, dot ≈ 7 mm wide
const _woolTiles = {};
function woolTile(k, strength) {   // one small seamless knit patch (drawn + blurred ONCE), then tiled: fast even on 2048² textures / the iPad
  const key = k.toFixed(2) + '|' + strength; if (_woolTiles[key]) return _woolTiles[key];
  const step = Math.round(15 * k), cols = 6, rows = 8, TW = step * cols, TH = Math.round(step * 0.8) * rows;
  const c = document.createElement('canvas'); c.width = TW; c.height = TH; const x = c.getContext('2d');
  let seed = 11; const rnd = () => (seed = (seed * 9301 + 49297) % 233280) / 233280;
  const rx = step * 0.34, ry = step * 0.2, dy = Math.round(step * 0.8);
  const st = document.createElement('canvas'); st.width = TW; st.height = TH; const y = st.getContext('2d');
  for (let r = -1; r <= rows; r++) for (let q = -1; q <= cols; q++) for (const sd of [-1, 1]) {   // V stitches (drawn past the edges so the tile wraps)
    const cx = q * step + step / 2 + sd * step * 0.24, cy = r * dy + dy / 2, a = sd * 0.62;   // (no jitter: keeps the knit symmetric)
    y.fillStyle = `rgba(0,0,0,${0.16 * strength})`; y.beginPath(); y.ellipse(cx + 0.9 * k, cy + 1.4 * k, rx, ry, a, 0, 7); y.fill();   // gap/shadow between loops
    y.fillStyle = `rgba(255,255,255,${0.30 * strength})`; y.beginPath(); y.ellipse(cx - 0.3 * k, cy - 0.5 * k, rx * 0.82, ry * 0.7, a, 0, 7); y.fill();   // the plump lit loop
  }
  x.filter = `blur(${Math.max(0.4, 0.55 * k)}px)`; x.drawImage(st, 0, 0); x.filter = 'none';   // one blur for the whole patch
  x.lineCap = 'round';
  for (let i = 0; i < TW * TH / (45 * k * k); i++) {                // fuzzy halo: fine stray fibers
    const fx = rnd() * TW, fy = rnd() * TH, len = (2 + rnd() * 5) * k, ang = rnd() * 6.28;
    x.strokeStyle = `rgba(255,255,255,${(0.08 + rnd() * 0.10) * strength})`; x.lineWidth = 0.55 * k;
    for (const m of [1, -1]) { const ox = m > 0 ? fx : TW - fx;   // fibers mirrored across the tile's middle = symmetric fuzz
      x.beginPath(); x.moveTo(ox, fy); x.quadraticCurveTo(ox + m * Math.cos(ang + 0.6) * len * 0.6, fy + Math.sin(ang + 0.6) * len * 0.6, ox + m * Math.cos(ang) * len, fy + Math.sin(ang) * len); x.stroke(); }
  }
  return (_woolTiles[key] = c);
}
export function woolOn(x, W, H, k = W / 1024, strength = 1, ppm = null) {
  // v2 (Alex 11/5, from his photo of soft cream knit): chunky rounded stitches + soft light/shadow + slight blur + fuzzy fibers.
  // ppm [u, v] given = size the stitches in meters (same real size on every part); else the old pixel scale k.
  x.save(); x.globalCompositeOperation = 'source-atop';
  const pat = x.createPattern(woolTile(ppm ? 1 : k, strength), 'repeat');
  if (ppm && pat.setTransform) { const sx = ppm[0] * STITCH_M / 15, sy = ppm[1] * STITCH_M / 15;   // a stitch column centred on u = 0.5, so the knit is mirror-symmetric too
    pat.setTransform(new DOMMatrix().translate(W / 2 - sx * 45, 0).scale(sx, sy)); }   // tile (90 px wide at k=1) is mirror-symmetric about its middle
  x.fillStyle = pat; x.fillRect(0, 0, W, H);
  x.restore();
}
function dotsOn(y, W, H, ppm, color, y0 = 0, y1 = 1, seed0 = 7) {   // polka dots with a real-world size + spacing (ellipses undo the stretch)
  let seed = seed0; const rnd = () => (seed = (seed * 9301 + 49297) % 233280) / 233280;
  const n = Math.round(W * H * (y1 - y0) / (ppm[0] * ppm[1]) * DOTS_PER_M2), rx = ppm[0] * DOT_R_M, ry = ppm[1] * DOT_R_M;
  y.fillStyle = color || '#fffaf0';
  for (let i = 0; i < n; i++) { y.beginPath(); y.ellipse(rnd() * W, (y0 + rnd() * (y1 - y0)) * H, rx, ry, 0, 0, 7); y.fill(); }   // random (Alex liked them random)
}
// 🧶 knit laid out ON HER BODY, not on the flat image (Alex 11/5: "the wool at her chest looks very different than on her skirt").
// For every triangle of the part, map its texture pixels to body coordinates (around-the-body arc length, height) and fill that
// triangle with the knit tile at a fixed real size. Curves (chest, hips) no longer squeeze or bend the stitches.
function worldWool(x, W, H, o, m, keep = null, strength = 1, legs = false) {
  const g = o?.geometry, pos = g?.attributes.position, uv = g?.attributes.uv; if (!pos || !uv) return false;
  const mats = Array.isArray(o.material) ? o.material : [o.material], mi = mats.indexOf(m); if (mi < 0) return false;
  const idx = g.index ? g.index.array : null, groups = g.groups.length ? g.groups.filter(gr => gr.materialIndex === mi) : [{ start: 0, count: idx ? idx.length : pos.count }];
  const tile = woolTile(1, strength), R = 0.13, px = STITCH_M / 15;      // 1 tile pixel = px meters
  // body coords per vertex: torso/skirt = one cylinder around the body; legs = one per leg; ARMS (T-pose: sticking out sideways at
  // y≈1.27) = a cylinder around each arm, so the rows wrap around the sleeve instead of running down it as stripes.
  const S = (vi, arm) => { const X = pos.getX(vi), Y = pos.getY(vi), Z = pos.getZ(vi);
    if (arm) return [Math.atan2(Y - 1.27, Z - 0.02) * 0.045, 1.27 - (Math.abs(X) - 0.1)];
    const cx = legs ? Math.sign(X || 1) * 0.085 : 0; return [Math.atan2(X - cx, Z) * R, Y]; };
  x.save(); x.globalCompositeOperation = 'source-atop';
  const pat = x.createPattern(tile, 'repeat');
  for (const gr of groups) for (let t = gr.start; t < gr.start + gr.count; t += 3) {
    const a = idx ? idx[t] : t, b = idx ? idx[t + 1] : t + 1, c = idx ? idx[t + 2] : t + 2;
    const ua = [uv.getX(a) * W, uv.getY(a) * H], ub = [uv.getX(b) * W, uv.getY(b) * H], uc = [uv.getX(c) * W, uv.getY(c) * H];
    if (keep && !keep((ua[0] + ub[0] + uc[0]) / 3 / W, (ua[1] + ub[1] + uc[1]) / 3 / H)) continue;
    // raglan seam (Alex 11/5: "switch obliquely at her shoulder like a real shirt"): sleeve = outside the diagonal line from the
    // collar (|x| 0.055, y 1.40) down to the armpit (|x| 0.135, y 1.17), judged at the triangle's centre
    const mx = (Math.abs(pos.getX(a)) + Math.abs(pos.getX(b)) + Math.abs(pos.getX(c))) / 3, my = (pos.getY(a) + pos.getY(b) + pos.getY(c)) / 3;
    const arm = !legs && my > 1.15 && mx > 0.055 + (1.40 - my) * (0.08 / 0.23);
    let sa = S(a, arm), sb = S(b, arm), sc = S(c, arm);
    const span = Math.PI * (arm ? 0.045 : R); for (const q of [sb, sc]) { if (q[0] - sa[0] > span) q[0] -= 2 * span; if (sa[0] - q[0] > span) q[0] += 2 * span; }   // wrap seam
    // affine from body coords (s, h) → texture px: [u v] = M · [s/px, -h/px] + o
    const s1 = [(sb[0] - sa[0]) / px, -(sb[1] - sa[1]) / px], s2 = [(sc[0] - sa[0]) / px, -(sc[1] - sa[1]) / px];
    const det = s1[0] * s2[1] - s2[0] * s1[1]; if (Math.abs(det) < 1e-9) continue;
    const d1 = [ub[0] - ua[0], ub[1] - ua[1]], d2 = [uc[0] - ua[0], uc[1] - ua[1]];
    const ma = (d1[0] * s2[1] - d2[0] * s1[1]) / det, mc = (d2[0] * s1[0] - d1[0] * s2[0]) / det;
    const mb = (d1[1] * s2[1] - d2[1] * s1[1]) / det, md = (d2[1] * s1[0] - d1[1] * s2[0]) / det;
    const p0 = [sa[0] / px, -sa[1] / px], e = ua[0] - (ma * p0[0] + mc * p0[1]), f = ua[1] - (mb * p0[0] + md * p0[1]);
    x.save(); x.beginPath(); x.moveTo(ua[0], ua[1]); x.lineTo(ub[0], ub[1]); x.lineTo(uc[0], uc[1]); x.closePath();
    x.lineWidth = 1.5; x.clip();                                           // (clip slightly generous via stroke-free path; seams are hidden by the blur)
    x.setTransform(ma, mb, mc, md, e, f); x.fillStyle = pat;
    const xs = [p0[0], s1[0] + p0[0], s2[0] + p0[0]], ys = [p0[1], s1[1] + p0[1], s2[1] + p0[1]];
    x.fillRect(Math.min(...xs) - 2, Math.min(...ys) - 2, Math.max(...xs) - Math.min(...xs) + 4, Math.max(...ys) - Math.min(...ys) + 4);
    x.restore();
  }
  x.restore(); return true;
}
function woolCloth(m, o) {
  const src = m.map && m.map.image; if (!src) return;
  const c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
  const x = c.getContext('2d'); x.drawImage(src, 0, 0);
  if (!worldWool(x, c.width, c.height, o, m)) woolOn(x, c.width, c.height, c.width / 1024, 1, ppmOf(m));
  const t = new THREE.CanvasTexture(c);
  for (const key of ['flipY', 'colorSpace', 'wrapS', 'wrapT', 'magFilter', 'minFilter', 'anisotropy', 'channel']) if (key in m.map) t[key] = m.map[key];
  t.needsUpdate = true; m.map = t;
  if ('shadeMultiplyTexture' in m && m.shadeMultiplyTexture) m.shadeMultiplyTexture = t;
}

function witch() {
  const g = new THREE.Group();
  const violet = () => mat(0x9a4fe8, { emissive: 0x3a1066 });              // bright violet + a soft glow: pops on the dark Halloween sky (Alex 10/29)
  const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.012, 40), violet());
  const cone = new THREE.Mesh(new THREE.ConeGeometry(0.085, 0.24, 40), violet());
  cone.position.y = 0.12; cone.rotation.z = -0.18; cone.position.x = 0.012;
  const band = new THREE.Mesh(new THREE.CylinderGeometry(0.087, 0.09, 0.03, 40, 1, true), mat(0xffa21e, { side: THREE.DoubleSide, emissive: 0x5a2a00 }));
  band.position.y = 0.02;
  const star = new THREE.Mesh(new THREE.OctahedronGeometry(0.018), mat(0xffe066, { emissive: 0x806000 }));
  star.position.set(0, 0.022, 0.09);
  g.add(brim, cone, band, star); return g;
}
function santa() {
  const g = new THREE.Group();
  const cone = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.2, 40), mat(0xd62828));
  cone.position.y = 0.1; cone.rotation.z = -0.35; cone.position.x = 0.03;
  const rim = new THREE.Mesh(new THREE.TorusGeometry(0.1, 0.028, 16, 40), mat(0xffffff));
  rim.rotation.x = Math.PI / 2;
  const pom = new THREE.Mesh(new THREE.SphereGeometry(0.032, 20, 16), mat(0xffffff));
  pom.position.set(0.1, 0.18, 0);
  g.add(cone, rim, pom); return g;
}
function pilgrim() {      // 🦃 capotain / pilgrim hat (v2, 11/15): fitted with the nightcap lessons (oval base, full crown, sits low + tilted)
  const g = new THREE.Group(), OVAL = 0.26, lathe = (pts, seg = 64) => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), seg);
  // espresso-brown felt (goes with the chocolate skirt, still reads as a pilgrim hat): a soft painted gradient + speckle so it isn't one flat brown
  const fc = document.createElement('canvas'); fc.width = 64; fc.height = 128; const fx = fc.getContext('2d');
  const gr = fx.createLinearGradient(0, 128, 0, 0); gr.addColorStop(0, '#2c1f19'); gr.addColorStop(0.55, '#3d2c23'); gr.addColorStop(0.86, '#4a372c'); gr.addColorStop(1, '#3f2e25');
  fx.fillStyle = gr; fx.fillRect(0, 0, 64, 128);
  let sd = 5; const rnd = () => (sd = (sd * 9301 + 49297) % 233280) / 233280;
  for (let i = 0; i < 700; i++) { fx.fillStyle = `rgba(${rnd() < 0.5 ? '255,235,210' : '0,0,0'},${0.02 + rnd() * 0.025})`; fx.fillRect(rnd() * 64, rnd() * 128, 1, 1 + rnd() * 2); }
  const ftex = new THREE.CanvasTexture(fc); ftex.colorSpace = THREE.SRGBColorSpace; ftex.wrapS = THREE.RepeatWrapping;
  const felt = () => mat(0xffffff, { map: ftex, emissive: 0x0c0604 });
  const ink = new THREE.MeshBasicMaterial({ color: 0x140c08, side: THREE.BackSide });   // thin dark outline like her own anime outlines
  const offset = (P, w) => P.map(([r, y], i) => { const a = P[Math.max(0, i - 1)], b = P[Math.min(P.length - 1, i + 1)]; let tr = b[0] - a[0], ty = b[1] - a[1]; const L = Math.hypot(tr, ty) || 1;
    return [Math.max(0, r + w * ty / L), y - w * tr / L]; });                    // push a lathe profile out along its 2D normal (seamless outline shell)
  const shell = (P, w, sx, side = THREE.BackSide) => { const m = new THREE.Mesh(lathe(offset(P, w)), side === ink.side ? ink : Object.assign(ink.clone(), { side })); m.scale.x = sx; return m; };
  // crown: oval like her head (narrower side to side), gently tapered, soft rounded top edge, slightly domed top (one lathe = no seams)
  const C = [[0.122, -0.004], [0.12, 0.03], [0.111, 0.08], [0.099, 0.125], [0.095, 0.136], [0.09, 0.141], [0.066, 0.143], [0.0, 0.144]];   // tall, tapered, nearly flat top = capotain
  const rAt = y => { for (let i = 1; i < C.length; i++) if (y <= C[i][1]) { const [r0, y0] = C[i - 1], [r1, y1] = C[i]; return r0 + (r1 - r0) * (y - y0) / (y1 - y0); } return 0; };
  g.userData.crownR = rAt; g.userData.oval = OVAL;                     // (used by the fit test: is any hair outside the crown?)
  const cg = lathe(C); cg.scale(1 - OVAL, 1, 1); cg.computeVertexNormals();
  const crown = new THREE.Mesh(cg, felt()); crown.material.side = THREE.DoubleSide;
  // brim: a closed profile spun round = a solid brim with thickness and a slightly upturned edge; oval, a bit rounder than the crown
  const B = [[0.1, 0.004], [0.13, 0.004], [0.148, 0.007], [0.16, 0.013], [0.165, 0.018], [0.167, 0.015], [0.159, 0.005], [0.145, -0.002], [0.13, -0.004], [0.1, -0.004], [0.1, 0.004]];
  const bg = lathe(B); bg.scale(1 - OVAL * 0.6, 1, 1); bg.computeVertexNormals();
  const brim = new THREE.Mesh(bg, felt());
  g.add(shell(C.slice(0, -1).concat([[0, C[C.length - 1][1]]]), 0.0016, 1 - OVAL), shell(B.slice(2, 8), -0.0016, 1 - OVAL * 0.6, THREE.FrontSide));   // (the brim profile winds the other way)   // outlines: crown + brim rim
  // band: burgundy (her autumn blouse color) ribbon hugging the crown just above the brim
  const b0 = 0.014, b1 = 0.05, bR = y => rAt(y) + 0.0022;
  const bdg = lathe([[bR(b0) - 0.002, b0], [bR(b0), b0], [bR(b1), b1], [bR(b1) - 0.002, b1]]); bdg.scale(1 - OVAL, 1, 1); bdg.computeVertexNormals();
  const band = new THREE.Mesh(bdg, mat(0x8c2b3e, { emissive: 0x1a0508 }));
  // buckle: a real square frame with a hole (mustard gold, like her collar) + the little prong bar
  const gold = mat(0xf0bf4c, { emissive: 0x3a2400 });
  const sq = (w, h) => { const s = new THREE.Shape(); s.moveTo(-w, -h); s.lineTo(w, -h); s.lineTo(w, h); s.lineTo(-w, h); s.lineTo(-w, -h); return s; };
  const frame = sq(0.022, 0.018); frame.holes.push(sq(0.013, 0.0095));
  const bk = new THREE.Mesh(new THREE.ExtrudeGeometry(frame, { depth: 0.003, bevelEnabled: true, bevelThickness: 0.0012, bevelSize: 0.0012, bevelSegments: 2 }), gold);
  const prong = new THREE.Mesh(new THREE.BoxGeometry(0.004, 0.022, 0.003), gold); prong.position.z = 0.002;
  const buckle = new THREE.Group(); buckle.add(bk, prong);
  const bm = (b0 + b1) / 2 + 0.004; buckle.position.set(0, bm, bR(bm) + 0.0005); buckle.rotation.x = -Math.atan((rAt(b0) - rAt(b1)) / (b1 - b0));   // flat on the tapered crown, a touch above centre so the brim edge never hides its bottom
  // 🍁 a little autumn leaf sprig tucked in the band on her left side (orange, mustard, burgundy): the cute touch
  const leaf = (color, emissive) => { const s = new THREE.Shape(); s.moveTo(0, 0);
    s.bezierCurveTo(0.014, 0.005, 0.019, 0.021, 0, 0.04); s.bezierCurveTo(-0.019, 0.021, -0.014, 0.005, 0, 0);
    return new THREE.Mesh(new THREE.ShapeGeometry(s, 10), mat(color, { emissive, side: THREE.DoubleSide })); };
  const sprig = new THREE.Group();
  const l1 = leaf(0xd9642a, 0x2a0e00), l2 = leaf(0xe8a93a, 0x2a1800), l3 = leaf(0xa8323f, 0x1a0408);
  l1.rotation.z = 0.6; l2.rotation.z = -0.2; l3.rotation.z = 1.3; l2.position.z = 0.001; l3.position.z = -0.001;
  sprig.add(l1, l2, l3); sprig.scale.setScalar(1.25);
  const ang = 0.72, sy = 0.022, rr = bR(sy) + 0.002, ex = Math.sin(ang) * rr * (1 - OVAL), ez = Math.cos(ang) * rr;   // ~40° round from the front, on her left (shows from the front)
  sprig.position.set(ex, sy, ez); sprig.rotation.y = Math.atan2(ex / (1 - OVAL) ** 2, ez);   // facing out of the oval
  g.add(crown, brim, band, buckle, sprig);
  g.userData.fit = { s: 1, y: 0.105, z: -0.006, rot: [-0.2, 0, 0.07], ponytail: false };   // snug like the nightcap (guide 🎩 head shape)
  return g;
}
function party() {
  const g = new THREE.Group();
  const c = document.createElement('canvas'); c.width = 64; c.height = 64; const x = c.getContext('2d');
  for (let i = 0; i < 8; i++) { x.fillStyle = i % 2 ? '#ffd166' : '#7b5cff'; x.fillRect(0, i * 8, 64, 8); }
  const cone = new THREE.Mesh(new THREE.ConeGeometry(0.07, 0.19, 32), mat(0xffffff, { map: new THREE.CanvasTexture(c) }));
  cone.position.y = 0.095; cone.rotation.z = -0.15;
  const pom = new THREE.Mesh(new THREE.SphereGeometry(0.022, 16, 12), mat(0xff4f8b)); pom.position.set(0.014, 0.19, 0);
  g.add(cone, pom); return g;
}
function nightcap() {      // 😴 floppy sleeping cap (Alex 2026-11-05): matches the pajamas, sky blue with cream dots, droops to one side, fluffy pom-pom
  const g = new THREE.Group();
  const c = document.createElement('canvas'); c.width = 128; c.height = 128; const x = c.getContext('2d');
  x.fillStyle = '#8dbcff'; x.fillRect(0, 0, 128, 128);   /* colour-matched to the gown top by measuring a render (11/5) */ x.fillStyle = '#fffaf0';
  for (let i = 0; i < 9; i++) for (let j = 0; j < 9; j++) { x.beginPath(); x.arc(i * 14.2 + (j % 2) * 7, j * 14.2 + 7, 2.6, 0, 7); x.fill(); }
  woolOn(x, 128, 128, 0.35);
  const tex = new THREE.CanvasTexture(c); tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(2, 1); tex.colorSpace = THREE.SRGBColorSpace;
  const cloth = () => { const mm = mat(0xffffff, { map: tex }); mm.color.multiplyScalar(1.05); return mm; };   // sRGB + no glow = the same blue as the gown (Alex 11/5)
  // one seamless tapered tube swept along a curve (no gaps at the bends, Alex 11/5): up from the cuff, then flopping over to the side
  const curve = new THREE.CubicBezierCurve3(new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 0.12, 0), new THREE.Vector3(0.06, 0.19, -0.03), new THREE.Vector3(0.14, 0.09, -0.07));   // up, then flops over to her left and a bit back
  const N = 48, R = 24, pos = [], uv = [], idx = [], r0 = 0.11, OVAL = 0.26;   // Alex 11/5: 'more oval to fit her head'
  const frames = curve.computeFrenetFrames(N, false);
  for (let i = 0; i <= N; i++) {
    const t = i / N, c0 = curve.getPointAt(t), rad = r0 * Math.pow(1 - t, 0.6) + 0.007;   // full and soft (a dome over her hair), tapering to the tip
    const nrm = frames.normals[i], bin = frames.binormals[i];
    for (let j = 0; j <= R; j++) { const a = j / R * Math.PI * 2, cx = Math.cos(a), cy = Math.sin(a);
      const ox = rad * (cx * nrm.x + cy * bin.x), oy = rad * (cx * nrm.y + cy * bin.y), oz = rad * (cx * nrm.z + cy * bin.z);
      const ex = 1 - OVAL * Math.max(0, 1 - t * 2.2);                 // oval at the base like her head (narrower side-to-side), round further up
      pos.push(c0.x + ox * ex, c0.y + oy, c0.z + oz); uv.push(j / R, t); }
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < R; j++) { const a = i * (R + 1) + j, b2 = a + R + 1; idx.push(a, b2, a + 1, b2, b2 + 1, a + 1); }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx); geo.computeVertexNormals();
  const tube = new THREE.Mesh(geo, cloth()); tube.material.side = THREE.DoubleSide; g.add(tube);
  const pom = new THREE.Mesh(new THREE.SphereGeometry(0.026, 20, 16), mat(0xfffaf0, { emissive: 0x302820 }));
  const tip = curve.getPointAt(1); pom.position.copy(tip).add(new THREE.Vector3(0.008, -0.012, 0)); g.add(pom);
  const rim = new THREE.Mesh(new THREE.TorusGeometry(0.11, 0.019, 16, 48), mat(0xfffaf0, { emissive: 0x302820 })); rim.rotation.x = Math.PI / 2; rim.scale.x = 1 - OVAL;   // fluffy cuff, oval like the base
  g.add(rim); return g;
}
const HATS = { halloween: witch, thanksgiving: pilgrim, christmas: santa, newyear: party };

// 🎀 ponytail on/off (Alex 11/5). Her ponytail = the 3 long hair chains J_Sec_Hair1_10/11/12 on the head bone; shrinking their roots
// folds the strands away cleanly (short-hair look). Auto-off under the nightcap. Live: window.jarvisPonytail(false/true). URL: ?ponytail=off
const PONY = ['J_Sec_Hair1_10', 'J_Sec_Hair1_11', 'J_Sec_Hair1_12'];
export function setPonytail(vrm, on) {
  const head = vrm?.humanoid?.getRawBoneNode('head'); if (!head) return;
  for (const n of PONY) { const b = head.children.find(c => c.name === n); if (b) b.scale.setScalar(on ? 1 : 0.001); }
}
// 😴 Sleepy mode (Alex 11/5: "in sleep mode have her yawn, squinty eyes, z z stuff coming from her head every so often").
// On at bedtime (with the pajamas + nightcap). Drowsy half-closed eyes, a big yawn every ~25-45 s, floating "Z z z" every ~7-11 s.
// Hooks window.__preVrmUpdate (app.js calls it after the animation manager, before vrm.update), so it wins over blinking/neck.
export function startSleepy(vrm) {
  const em = vrm.expressionManager, neck = vrm.humanoid?.getNormalizedBoneNode('neck'), head = vrm.humanoid?.getRawBoneNode('head');
  if (!em || !head) return;
  const world = vrm.scene.parent || vrm.scene;
  // 🌙 night lighting (Alex 11/5: "for night mode can you dim her lighting"): a soft moonlit-blue dimmer over her scene (under the
  // buttons, like the stage-light vignette). A CSS layer, because stage-light reactions restore her real lights after each effect.
  let dim = document.getElementById('nightDim');
  if (!dim) { dim = document.createElement('div'); dim.id = 'nightDim';
    Object.assign(dim.style, { position: 'fixed', inset: '0', pointerEvents: 'none', zIndex: '849', mixBlendMode: 'multiply',
      background: 'radial-gradient(ellipse 70% 60% at 50% 38%, rgba(150,165,215,1) 0%, rgba(95,110,170,1) 60%, rgba(45,55,105,1) 100%)', opacity: '0.85', transition: 'opacity 2s' });
    document.body.appendChild(dim); }
  const zTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d');
    x.font = 'bold 104px "Comic Sans MS", "Segoe UI", sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle';
    x.shadowColor = '#9cc6ff'; x.shadowBlur = 18; x.lineWidth = 9; x.strokeStyle = '#3d5ea8'; x.strokeText('Z', 64, 68); x.fillStyle = '#ffffff'; x.fillText('Z', 64, 68);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; })();
  const zs = [];
  const puff = () => {            // three Z's, small → big, drifting up and to her left, fading out
    head.updateWorldMatrix(true, false); const p = new THREE.Vector3(); head.getWorldPosition(p);
    [0, 0.55, 1.1].forEach((delay, i) => {
      const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: zTex, transparent: true, depthWrite: false, opacity: 0 }));
      s.userData = { t: -delay, size: 0.06 + i * 0.026, x0: p.x - 0.12, y0: p.y + 0.06, z0: p.z + 0.05 }; s.renderOrder = 999; world.add(s); zs.push(s);   // start beside her head (in view), drift up-outward
    });
  };
  let yawnT = -1, nextYawn = 8 + Math.random() * 10, nextZ = 2, clock = 0, bigYawnUntil = 0, nYawn = 0;
  const bigYawn = () => {        // the real full-body Yawn move (same as the "take a break" yawn): sleepy squint, hand to mouth, stretch
    if (!window.__avatarMsg) return false;
    window.__avatarMsg({ type: 'start_mixamo', animation_url: '/animations/mixamo/Yawn.fbx', play_once: true, lock_position: true, track_position: false });
    window.__avatarMsg({ type: 'set_expression', expression: 'sleepy', hold_ms: 3700 });
    window.__avatarMsg({ type: 'set_expression', expression: 'yawn', hold_ms: 3800, delay_ms: 3600 });
    bigYawnUntil = clock + 8; return true;
  };
  window.__preVrmUpdate = (dt) => {
    clock += dt;
    const busy = clock < bigYawnUntil;                                   // the real Yawn move owns the face right now
    const talking = ['aa', 'oh', 'ih', 'ee', 'ou'].some(k => (em.getValue(k) || 0) > 0.05) && yawnT < 0;
    // 💤 drowsy, squinty eyes (her own tuned "sleepy" face, light), softer while she talks
    if (!busy) em.setValue('sleepy', talking ? 0.3 : 0.8 + 0.1 * Math.sin(clock * 0.7));
    // 🥱 yawns every ~25-45 s, alternating: the full-body Yawn move, then a quick face-only yawn
    if (!talking && !busy && yawnT < 0 && clock > nextYawn) {
      nextYawn = clock + 25 + Math.random() * 20;
      if (nYawn++ % 2 || !bigYawn()) yawnT = 0;
    }
    if (yawnT >= 0) {
      yawnT += dt; const T = 3.4, u = Math.min(1, yawnT / T);
      const open = u < 0.25 ? u / 0.25 : u < 0.7 ? 1 : Math.max(0, 1 - (u - 0.7) / 0.3);
      const e = open * open * (3 - 2 * open);
      em.setValue('aa', 0.95 * e); em.setValue('oh', 0.25 * e);           // set (not max), so it really closes again
      em.setValue('blink', Math.max(em.getValue('blink') || 0, 0.5 * e));
      if (neck) { neck.rotation.x -= 0.18 * e; neck.rotation.z += 0.05 * e; }
      if (u >= 1) { yawnT = -1; em.setValue('aa', 0); em.setValue('oh', 0); }
    }
    // 💭 Z z z
    if (clock > nextZ) { puff(); nextZ = clock + 7 + Math.random() * 4; }
    for (let i = zs.length - 1; i >= 0; i--) { const s = zs[i], d = s.userData; d.t += dt;
      if (d.t < 0) continue; const k = d.t / 3.2;
      if (k >= 1) { world.remove(s); s.material.dispose(); zs.splice(i, 1); continue; }
      s.position.set(d.x0 - 0.06 * k + 0.012 * Math.sin(d.t * 3), d.y0 + 0.12 * k, d.z0);
      const sc = d.size * (0.6 + 0.6 * k); s.scale.set(sc, sc, sc);
      s.material.opacity = k < 0.15 ? k / 0.15 : k > 0.7 ? (1 - k) / 0.3 : 1; s.material.rotation = -0.25 + 0.1 * Math.sin(d.t * 2);
    }
  };
  window.jarvisSleepy = { vrm, zs, get world() { return world; }, yawn: () => { yawnT = 0; }, bigYawn, z: puff, off: () => { window.__preVrmUpdate = null; zs.forEach(s => world.remove(s)); dim.remove(); }, dim: (o = 0.85) => { dim.style.opacity = String(o); } };
}
export function addSeasonHat(vrm) {
  window.jarvisPonytail = on => setPonytail(vrm, on);
  const q = new URLSearchParams(location.search);
  // 😴 sleepy mode at bedtime (with the pajamas) or ?sleepy=on. Runs BEFORE the hat check: since hats went off (11/30)
  // the early return below was also skipping sleepy mode. Alex 12/17: "turn sleepy mode back on".
  { const oq = q.get('outfit'), bed = oq === 'pajamas' || (!oq && pajamaTime());
    if ((bed && q.get('sleepy') !== 'off') || q.get('sleepy') === 'on') { try { startSleepy(vrm); } catch (e) {} } }
  // 🎩 Alex 11/30 "take off the hat her plz": hats are now OFF by default on every device. ?hat=on brings them back (saved per device).
  try { if (q.get('hat') === 'off') localStorage.setItem('jarvis.hat', 'off'); if (q.get('hat') === 'on') localStorage.setItem('jarvis.hat', 'on');
        if (localStorage.getItem('jarvis.hat') !== 'on') return null; } catch (e) { return null; }
  const hr = new Date().getHours(), outfitQ = q.get('outfit');
  const bedtime = outfitQ === 'pajamas' || (!outfitQ && pajamaTime());   // 😴 nightcap goes with the pajamas (10 PM-6 AM)
  const pq = q.get('ponytail'); if (pq === 'off' || (bedtime && pq !== 'on')) setPonytail(vrm, false);   // the nightcap hides it (Alex: "while this hat is on hide the ponytail")
  let _office = false; vrm.scene.traverse(o => { if (o.isMesh && (Array.isArray(o.material) ? o.material : [o.material]).some(m => /^Part_office/.test(m.name || ''))) _office = true; }); if (_office && !bedtime) return null;   // 💼 no seasonal hat with the blazer (11/19)
  const make = bedtime ? nightcap : HATS[currentSeason]; if (!make) return null;
  const head = vrm?.humanoid?.getRawBoneNode('head'); if (!head) return null;
  const hat = make(); hat.name = 'seasonHat';
  const fit = bedtime ? { s: 1.0, y: 0.108, z: -0.004 } : hat.userData.fit || { s: 1, y: 0.155, z: -0.005 };   // the nightcap sits snug, down over the crown; a hat can bring its own fit (pilgrim 11/15)
  if (hat.userData.fit && hat.userData.fit.ponytail === false && pq !== 'on') setPonytail(vrm, false);   // snug hats tuck the ponytail away too
  const s = +(q.get('hatS') || fit.s), y = +(q.get('hatY') || fit.y), z = +(q.get('hatZ') || fit.z);
  hat.scale.setScalar(s);
  // place it upright in WORLD space at the top of the head, then hand it to the head bone so it rides along with every move
  head.updateWorldMatrix(true, false);
  const top = new THREE.Vector3(); head.getWorldPosition(top);
  const fwd = new THREE.Vector3(0, 0, 1);   // VRM faces +Z after the loader's turn; small backward lean so it sits on the crown
  top.add(new THREE.Vector3(0, y, 0)).add(fwd.multiplyScalar(z));
  hat.position.copy(top); if (bedtime) hat.rotation.set(-0.16, 0, 0.06); else if (fit.rot) hat.rotation.set(...fit.rot); else hat.rotation.set(-0.12, 0, 0.12);   // a little tilt = cute; the nightcap leans back so its cuff hugs the forehead hairline
  hat.updateMatrixWorld(true); head.attach(hat);
  window.jarvisHat = hat;   // tweak live from the console: jarvisHat.position / .scale
  return hat;
}


// 👓 Cute glasses (Alex 2026-11-03: "can we get jarvis cute glasses?"). Round rose-gold frames, faint pink lenses, on the head bone.
// Off with ?glasses=off (localStorage jarvis.glasses), back with ?glasses=on. Fit live: ?glY=0.065&glZ=0.085&glS=1 (or window.jarvisGlasses).
export function addGlasses(vrm) {
  const q = new URLSearchParams(location.search);
  try { if (q.get('glasses') === 'off') localStorage.setItem('jarvis.glasses', 'off'); if (q.get('glasses') === 'on') localStorage.removeItem('jarvis.glasses');
        if (localStorage.getItem('jarvis.glasses') === 'off') return null; } catch (e) {}
  const head = vrm?.humanoid?.getRawBoneNode('head'); if (!head) return null;
  const frame = mat(0xe8a0a8, { emissive: 0x3a1a20 }), g = new THREE.Group(); g.name = 'jarvisGlasses'; g.userData.frame = frame; g.userData.lenses = [];
  const R = 0.026, gap = 0.032;                                    // lens radius, half the distance between lens centers
  for (const sx of [-1, 1]) {
    const rim = new THREE.Mesh(new THREE.TorusGeometry(R, 0.0028, 10, 40), frame); rim.position.x = sx * gap; g.add(rim);
    const lens = new THREE.Mesh(new THREE.CircleGeometry(R, 32), new THREE.MeshBasicMaterial({ color: 0xffc8dc, transparent: true, opacity: 0.18, depthWrite: false }));
    lens.position.set(sx * gap, 0, -0.001); g.add(lens); g.userData.lenses.push(lens.material);
    const arm = new THREE.Mesh(new THREE.BoxGeometry(0.003, 0.003, 0.115), frame);     // temple arm back toward the ear
    arm.position.set(sx * (gap + R + 0.004), 0.004, -0.058); g.add(arm);
  }
  const bridge = new THREE.Mesh(new THREE.TorusGeometry(0.008, 0.0025, 8, 16, Math.PI), frame); bridge.position.y = 0.004; g.add(bridge);
  const s = +(q.get('glS') || 1), y = +(q.get('glY') || 0.052), z = +(q.get('glZ') || 0.092);
  g.scale.setScalar(s);
  head.updateWorldMatrix(true, false);
  const p = new THREE.Vector3(); head.getWorldPosition(p); p.add(new THREE.Vector3(0, y, z));
  g.position.copy(p); g.updateMatrixWorld(true); head.attach(g);
  window.jarvisGlasses = g;
  return g;
}

// 👗 OUTFITS (Alex 2026-10-30: "so in the future we could just make outfits really quick"). Each outfit maps a part of her
// clothes to { color, shade } (multiplies the texture: turns WHITE cloth that color) and/or { dark } (repaints the BLACK pixels
// of that part's texture, e.g. the skirt). Parts of Yuzuki (checked by screenshot 2026-10-30): collar = Tops_01_CLOTH,
// white blouse = Onepiece_00_CLOTH_0[13], black skirt (+ belt) = Bottoms_01_CLOTH, shoes = Shoes_01_CLOTH.
// Which outfit: ?outfit=<name> (test) / ?outfit=off, else OUTFIT_DAYS by date (MM-DD), else OUTFIT_SEASONS by season.
// Guide: client/OUTFITS - how to dress Jarvis.md
export const OUTFITS = {
  // 🧙‍♀️ Halloween witch preset (Alex 2026-10-30: "very Halloween-y, keep it as long as you keep this costume on"):
  // purple collar + blouse + skirt, worn with the purple witch hat for the whole Halloween season.
  halloweenWitch: { 'Tops_01_CLOTH': { color: 0xb07cf0, shade: 0x5b3399 }, 'Onepiece_00_CLOTH_0[13]': { color: 0x8a5cd0, shade: 0x3c1f66 }, 'Bottoms_01_CLOTH': { dark: 0x5a2a99 } },
  // 🎃 pumpkin (Alex 2026-10-31: "just for fun, try a different Halloween costume"): green stem collar, orange blouse, black skirt
  pumpkin: { 'Tops_01_CLOTH': { color: 0x5fbf4a, shade: 0x1f5a17 }, 'Onepiece_00_CLOTH_0[13]': { color: 0xff8c1a, shade: 0x8a3a00 } },
  // 🍂 autumn (Alex 2026-11-01: "Halloween is over... feel free to mix it up"): mustard collar, burgundy blouse, chocolate skirt
  autumn: { 'Tops_01_CLOTH': { color: 0xf0c060, shade: 0x8a5a14 }, 'Onepiece_00_CLOTH_0[13]': { color: 0xb8384f, shade: 0x4f1020 }, 'Bottoms_01_CLOTH': { dark: 0x5a3420 } },
  // 🪩 disco (Alex 2026-11-05, the night his room lights got disco mode: "mix up Jarvis outfit"): hot pink blouse, electric-cyan collar, midnight-violet skirt
  disco: { glasses: { frame: 0x3fe0ff, glow: 0x0a4a66, lens: 0xff9ad8 }, 'Tops_01_CLOTH': { color: 0x3fe0ff, shade: 0x0a6a8a }, 'Onepiece_00_CLOTH_0[13]': { color: 0xff4fb8, shade: 0x8a1458 }, 'Bottoms_01_CLOTH': { dark: 0x3a1a7a }, 'Shoes_01_CLOTH': { dark: 0xff3fb0, color: 0xffffff } },
  // 🌙 pajamas (Alex 2026-11-05: "give Jarvis pajamas"): soft sky-blue top with little cream polka dots, cream collar, navy bottoms, fuzzy lavender slippers; glasses off. Worn 10 PM-6 AM.
  pajamas: { glasses: 'off', 'Tops_01_CLOTH': { hide: true },   /* no collar on pajamas (Alex 11/5) */ 'Onepiece_00_CLOTH_0[13]': { color: 0xffffff, shade: 0x8090b0, dots: { base: '#9cc6ff', color: '#fffaf0', n: 900, r: 5 }, placket: { x: 0.5, y0: 0.12, y1: 0.37, n: 4 }, wool: true },
             'Bottoms_01_CLOTH': { boost: 1.15, dark: 0x92c1ff, dots: { color: '#fffaf0', n: 330, r: 6.5 }, placket: { x: 0.5, y0: 0.0, y1: 0.53, b1: 0.36, n: 3 }, wool: true },   /* same blue + dots + buttons = one nightgown */
             'Shoes_01_CLOTH': { hide: true }, slippers: 0xd9c6ff, 'Body_00_SKIN': { pants: { color: '#88beff', wool: true, dots: { n: 900, r: 3.2 } } } },   /* stockings → matching pajama pants */
  // 💜 lavender (Alex 11/5 morning, after pajama buddy: "change into a different outfit"): lilac top, crisp white collar, charcoal skirt, glasses on
  lavender: { 'Tops_01_CLOTH': { color: 0xffffff, shade: 0xc8c8d8 }, 'Onepiece_00_CLOTH_0[13]': { color: 0xc9a6ff, shade: 0x6a4e9a }, 'Bottoms_01_CLOTH': { dark: 0x3a3a46 } },
  // 🌿 sage (Alex 11/7: "mix up the outfit a bit"): sage-green blouse, cream collar, chocolate skirt, glasses on
  sage: { 'Tops_01_CLOTH': { color: 0xfff4e0, shade: 0xb9a888 }, 'Onepiece_00_CLOTH_0[13]': { color: 0xa9d6a0, shade: 0x46774a }, 'Bottoms_01_CLOTH': { dark: 0x4a2e1f } },
  // 🏋️ gym (Alex 11/11, ?outfit=gym only for now): blouse restyled as a fitted charcoal athletic top with teal trim (underbust band,
  // hem band, cuffs), no collar, no lace; skirt off → black athletic shorts (addGymShorts); white shoes; red underlayer at the chest painted over.
  gym: { 'Tops_01_CLOTH': { hide: true }, 'Bottoms_01_CLOTH': { hide: true }, 'Onepiece_00_CLOTH_0[13]': { color: 0xffffff, shade: 0xa0a4b0, sport: { base: '#3a3d46', accent: '#2fd0c0', band: [1.105, 1.13], hem: 0.006, cuff: [0.47, 0.52] } },
         'Body_00_SKIN': { under: 0x3a3d46 }, 'Shoes_01_CLOTH': { dark: 0xf2f2f2 }, shorts: 0x2a2c33 },
  witch: { 'Tops_01_CLOTH': { color: 0xb07cf0, shade: 0x5b3399 }, 'Onepiece_00_CLOTH_0[13]': { color: 0x8a5cd0, shade: 0x3c1f66 } },   // purple top, black skirt
};
OUTFITS.witchFull = OUTFITS.halloweenWitch;              // old test name still works
// 🏋️ worn automatically by the baked gym model (Yuzuki_v2_gym2.vrm): OPP-lab painted shorts, no face glasses (Alex 11/11)
OUTFITS.gymBlue = { glasses: 'off', wearGlasses: { pos: [0, 0.06, 0.008], rot: [-0.55, 0, 0] }, 'Part_training_wear_bustfit_Onepiece': { dark: 0x2a2c33, pinArms: 0.006 }, 'Part_training_wear_Shoes': { blackTo: 0x2563eb }, 'Part_casual_crop_denim_Accessory_GlassesLow': { swapRB: true }, 'Body_00_SKIN': { blackTo: 0x2a2c33, band: { y0: 1.098, y1: 1.116, color: '#3b82f6' }, tattoo: { src: '/models/tattoo_ironman.png', cx: -0.055, cy: 1.279, h: 0.032, side: 1, zMin: 0 } }, shorts: 0x2a2c33, shortsOpt: { waistUp: 0.125, cleft: 0, stripe: 0x3b82f6, stripeW: 0.012 } };   // waistband ~7.5 cm above the hip joint (midriff shows)
// 💾 Alex 11/11: "save this outfit" → gymBlue above is the saved charcoal + blue set. 🇺🇸 gymFlag = the same set in flag colors (worn on Veterans Day).
OUTFITS.office = { 'Onepiece_00_CLOTH_0[13]': { officeBlouse: true } };   // 💼 (11/19) blazer model: her blouse showed through the blazer at the waist, so paint it dark below the V
OUTFITS.gymFlag = { ...OUTFITS.gymBlue, 'Part_training_wear_bustfit_Onepiece': { dark: 0x1b2a5c, pinArms: 0.006 }, 'Body_00_SKIN': { ...OUTFITS.gymBlue['Body_00_SKIN'], blackTo: 0x1b2a5c, band: { y0: 1.098, y1: 1.116, color: '#b22234' } },
  shorts: 0xb22234, shortsOpt: { ...OUTFITS.gymBlue.shortsOpt, stripe: 0xf5f5f5 } };
OUTFITS.gymLive = OUTFITS.gymBlue;   // the default look on the gym model
const OUTFIT_DAYS = { '10-31': 'pumpkin', '11-05': 'lavender', '11-07': 'sage' };                                   // one-day outfits, e.g. { '12-25': 'santa' }
const OUTFIT_SEASONS = { halloween: 'halloweenWitch', thanksgiving: 'autumn' };
const OUTFIT_MONTHS = { 11: 'autumn' };                    // 🍂 the rest of November too   // whole-season outfits (same dates as the hats in seasonal.js)

function recolorDark(m, hex, buckle = true) {   // buckle=false: the silver buckle (the light pixels) gets the skirt color too = camouflaged (Alex 11/5)                        // paint the near-black pixels of this material's texture `hex`, keeping the folds' shading
  const src = m.map && m.map.image; if (!src) return;
  const c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
  const x = c.getContext('2d'); x.drawImage(src, 0, 0);
  const img = x.getImageData(0, 0, c.width, c.height), d = img.data, tr = (hex >> 16) & 255, tg = (hex >> 8) & 255, tb = hex & 255;
  for (let i = 0; i < d.length; i += 4) {
    const lum = (0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]) / 255;
    if (lum < 0.3) { const k = 0.55 + lum * 2.2; d[i] = Math.min(255, tr * k); d[i + 1] = Math.min(255, tg * k); d[i + 2] = Math.min(255, tb * k); }
    else if (!buckle) { const k = 0.7 + (lum - 0.3) * 0.5; d[i] = Math.min(255, tr * k); d[i + 1] = Math.min(255, tg * k); d[i + 2] = Math.min(255, tb * k); }
  }
  x.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(c);
  for (const k of ['flipY', 'colorSpace', 'wrapS', 'wrapT', 'magFilter', 'minFilter', 'anisotropy', 'channel']) if (k in m.map) t[k] = m.map[k];
  t.needsUpdate = true; m.map = t;
  if ('shadeMultiplyTexture' in m && m.shadeMultiplyTexture) m.shadeMultiplyTexture = t;
}

function plainCloth(m, hex) {                    // 🧵 lace OFF (Alex 11/5): paint the cloth one flat color (keeps the see-through edges), so no floral base pattern
  const src = m.map && m.map.image; if (!src) return;
  const c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
  const x = c.getContext('2d'); x.drawImage(src, 0, 0); x.globalCompositeOperation = 'source-atop'; x.fillStyle = hex; x.fillRect(0, 0, c.width, c.height);
  const t = new THREE.CanvasTexture(c);
  for (const k of ['flipY', 'colorSpace', 'wrapS', 'wrapT', 'magFilter', 'minFilter', 'anisotropy', 'channel']) if (k in m.map) t[k] = m.map[k];
  t.needsUpdate = true; m.map = t;
  if ('shadeMultiplyTexture' in m && m.shadeMultiplyTexture) m.shadeMultiplyTexture = t;
}
// Lace toggle: ?lace=off / ?lace=on (remembered per device), or live window.jarvisLace(false) then reload. Default: lace OFF on every outfit.
function laceOn() { const q = new URLSearchParams(location.search).get('lace');
  try { if (q === 'off' || q === 'on') localStorage.setItem('jarvis.lace', q); const v = localStorage.getItem('jarvis.lace'); return v ? v === 'on' : STYLE.lace; } catch (e) { return q ? q === 'on' : STYLE.lace; } }
// 🎛️ Jarvis's style switches for EVERY device (Claude edits these; a device can still override with ?lace= / ?collar= or the window.jarvis* helpers)
export const STYLE = { lace: false, collar: true, buckle: false };
// 🛌 pajama-buddy override: pajamas + nightcap + sleepy mode stay on until this time (Alex 11/5 6:55 AM: "have Jarvis wear her pajamas, I want a pajama buddy")
export const PAJAMAS_UNTIL = '';   // (11/14 9:16 AM Alex is up)
// ☕ stay-awake override: no pajamas/sleepy mode before this time (Alex 11/11 10:35 PM: "I need to stay up, put her model back how it was")
export const AWAKE_UNTIL = '';   // stay-awake override (empty = off). 11/28 2:25 AM bedtime: back on
const pajamaTime = () => { if (AWAKE_UNTIL && new Date() < new Date(AWAKE_UNTIL)) return false; const h = new Date().getHours(); return h >= 22 || h < 6 || (PAJAMAS_UNTIL && new Date() < new Date(PAJAMAS_UNTIL)); };
function collarOn() { const q = new URLSearchParams(location.search).get('collar');   // 👔 collar toggle (Alex 11/5): ?collar=off / on (remembered per device), window.jarvisCollar(false)
  try { if (q === 'off' || q === 'on') localStorage.setItem('jarvis.collar', q); const v = localStorage.getItem('jarvis.collar'); return v ? v === 'on' : STYLE.collar; } catch (e) { return q ? q !== 'off' : STYLE.collar; } }
window.jarvisCollar = on => { try { localStorage.setItem('jarvis.collar', on ? 'on' : 'off'); } catch (e) {} location.reload(); };
window.jarvisLace = on => { try { localStorage.setItem('jarvis.lace', on ? 'on' : 'off'); } catch (e) {} location.reload(); };
function paintPlacket(m, pk) {                  // 🔘 a button strip down the front (nightgown look, Alex 11/5): a seam line + round buttons at texture column pk.x, rows pk.y0..pk.y1
  const src = m.map && m.map.image; if (!src) return;
  const c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
  const x = c.getContext('2d'); x.drawImage(src, 0, 0); x.globalCompositeOperation = 'source-atop';
  const W = c.width, H = c.height, cx = pk.x * W, k = W / 1024;
  x.fillStyle = pk.line || '#6f95cc'; x.fillRect(cx - 2.2 * k, pk.y0 * H, 4.4 * k, (pk.y1 - pk.y0) * H);              // seam
  if (pk.edges) { x.fillStyle = pk.edge || '#8fb6ec'; x.fillRect(cx - 9 * k, pk.y0 * H, 2 * k, (pk.y1 - pk.y0) * H); x.fillRect(cx + 7 * k, pk.y0 * H, 2 * k, (pk.y1 - pk.y0) * H); }   // optional side lines (off: the skirt stretch made 3 lines look weird, Alex 11/5)
  const n = pk.n || 5, b1 = pk.b1 ?? pk.y1;   // buttons can stop above the hem (b1) while the seam runs to y1
  for (let i = 0; i < n; i++) { const by = (pk.y0 + (b1 - pk.y0) * (i + 0.5) / n) * H;
    x.fillStyle = pk.ring || '#c9b99a'; x.beginPath(); x.arc(cx, by, 7.5 * k, 0, 7); x.fill();
    x.fillStyle = pk.button || '#fffaf0'; x.beginPath(); x.arc(cx, by, 6 * k, 0, 7); x.fill();
    x.fillStyle = pk.ring || '#c9b99a'; for (const [dx, dy] of [[-1.6, -1.6], [1.6, -1.6], [-1.6, 1.6], [1.6, 1.6]]) { x.beginPath(); x.arc(cx + dx * k, by + dy * k, 0.9 * k, 0, 7); x.fill(); } }
  const t = new THREE.CanvasTexture(c);
  for (const key of ['flipY', 'colorSpace', 'wrapS', 'wrapT', 'magFilter', 'minFilter', 'anisotropy', 'channel']) if (key in m.map) t[key] = m.map[key];
  t.needsUpdate = true; m.map = t;
  if ('shadeMultiplyTexture' in m && m.shadeMultiplyTexture) m.shadeMultiplyTexture = t;
}
// 🥿 fuzzy slippers (Alex 11/5: "hide the shoes and make her slippers"). Built from shapes, one per foot, attached to the foot bone
// so they walk with her. Aimed from the foot bone toward the toes bone, sitting on the ground under the toes.
export function addSlippers(vrm, color = 0xd9c6ff) {
  const h = vrm?.humanoid; if (!h) return;
  const fuzz = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d');
    x.fillStyle = '#ffffff'; x.fillRect(0, 0, 128, 128); woolOn(x, 128, 128, 0.3, 1.6);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(3, 2); return t; })();
  for (const side of ['left', 'right']) {
    const foot = h.getRawBoneNode(side + 'Foot'), toes = h.getRawBoneNode(side + 'Toes'); if (!foot) continue;
    foot.updateWorldMatrix(true, false); const P = new THREE.Vector3(), T = new THREE.Vector3(); foot.getWorldPosition(P);
    if (toes) toes.getWorldPosition(T); else T.copy(P).add(new THREE.Vector3(0, -0.06, 0.1));
    const ground = T.y - 0.036, dir = new THREE.Vector3(T.x - P.x, 0, T.z - P.z).normalize();
    const g = new THREE.Group(); g.name = 'jarvisSlipper';
    const body = new THREE.Mesh(new THREE.SphereGeometry(1, 28, 18), mat(color, { map: fuzz }));   // the puffy slipper
    body.scale.set(0.052, 0.04, 0.118); body.position.set(0, 0.034, 0.0); g.add(body);
    const sole = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 1, 28), mat(0xf4ecff));         // soft cream sole
    sole.scale.set(0.05, 0.012, 0.112); sole.position.set(0, 0.006, 0); g.add(sole);
    const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.034, 0.012, 12, 28), mat(0xfffaf0, { map: fuzz }));   // fluffy rim around the ankle opening
    cuff.rotation.x = Math.PI / 2 - 0.25; cuff.scale.set(1, 1.35, 1); cuff.position.set(0, 0.058, -0.04); g.add(cuff);
    const pom = new THREE.Mesh(new THREE.SphereGeometry(0.019, 16, 12), mat(0xfffaf0, { map: fuzz })); pom.position.set(0, 0.07, 0.072); g.add(pom);
    const mid = new THREE.Vector3((P.x + T.x) / 2, ground, (P.z + T.z) / 2).add(dir.clone().multiplyScalar(0.012));
    g.position.copy(mid); g.lookAt(mid.clone().add(dir)); g.updateMatrixWorld(true); foot.attach(g);
  }
}
function legsToPants(m, pt, o) {                     // 👖 stockings → pajama pants (Alex 11/5). Her tights are painted into the body skin texture:
  // legs = the outer strips (u<0.245 or u>0.755, v>0.54) and the thigh panel (0.24<u<0.76, 0.56<v<0.8). Only the darker stocking
  // pixels there are repainted (skin stays skin); shading kept from the original brightness; optional dots + knit inside the pants only.
  const src = m.map && m.map.image; if (!src) return;
  const c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
  const x = c.getContext('2d'); x.drawImage(src, 0, 0);
  const W = c.width, H = c.height, img = x.getImageData(0, 0, W, H), d = img.data;
  const hex = parseInt((pt.color || '#9cc6ff').slice(1), 16), tr = (hex >> 16) & 255, tg = (hex >> 8) & 255, tb = hex & 255;
  const mask = new Uint8Array(W * H);
  const sk = (() => { const i = (Math.floor(H * 0.4) * W + Math.floor(W * 0.36)) * 4; return [d[i], d[i + 1], d[i + 2]]; })();   // her skin tone (belly, sampled)
  for (let py = Math.floor(H * 0.2); py < H; py++) for (let px = 0; px < W; px++) {
    const u = px / W, v = py / H;
    const leg = v > 0.54 && (u < 0.245 || u > 0.755);   // outer strips = legs down to the ankle (the middle panel v 0.59-0.78 is her FEET: left bare, checked by vertex UVs 11/5)
    const under = u > 0.23 && u < 0.77 && ((v > 0.2 && v < 0.36) || (v > 0.44 && v < 0.585));   // stop above the feet panel   // the underlayer under the gown: it pokes through at the chest, so it gets the gown color too
    const feet = pt.bareFeet !== false && u > 0.235 && u < 0.765 && v > 0.585 && v < 0.79;   // 🦶 the feet panel: stocking feet → bare skin (slippers on top)
    if (feet) { const i = (py * W + px) * 4; if (d[i + 3] < 10) continue; const lum = (0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]) / 255;
      if (lum < 0.72) { const k = 0.9 + (lum - 0.45) * 0.4; d[i] = Math.min(255, sk[0] * k); d[i + 1] = Math.min(255, sk[1] * k); d[i + 2] = Math.min(255, sk[2] * k); } continue; }
    if (!leg && !under) continue; const i = (py * W + px) * 4; if (d[i + 3] < 10) continue;
    const lum = (0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]) / 255;
    if (lum > 0.72) continue;                                   // bright = bare skin (feet etc.), leave it
    if (under && !leg && !(d[i] > d[i + 1] * 1.25 || lum < 0.42)) continue;   // torso: only the red/dark underlayer pixels, never skin
    const k = (under && !leg) ? 0.97 : 0.82 + (lum - 0.35) * 0.7;   // +0.1: matched to the gown top by measuring a render   // the underlayer = flat gown blue (no dark lace showing through)
    d[i] = Math.min(255, tr * k); d[i + 1] = Math.min(255, tg * k); d[i + 2] = Math.min(255, tb * k); mask[py * W + px] = 1;
  }
  x.putImageData(img, 0, 0);
  if (pt.wool || pt.dots) {                                      // decorate a copy, then keep it only inside the pants mask
    const c2 = document.createElement('canvas'); c2.width = W; c2.height = H; const y = c2.getContext('2d'); y.drawImage(c, 0, 0);
    if (pt.wool && !worldWool(y, W, H, o, m, (u, v) => v > 0.54 && (u < 0.245 || u > 0.755), 1, true)) woolOn(y, W, H, W / 1024, 1, ppmOf(m));
    if (pt.dots) dotsOn(y, W, H, ppmOf(m) || [1600, 1600], pt.dots.color, 0.2, 1, 5);
    const a = x.getImageData(0, 0, W, H), b = y.getImageData(0, 0, W, H);
    for (let i = 0; i < mask.length; i++) if (mask[i]) { const j = i * 4; a.data[j] = b.data[j]; a.data[j + 1] = b.data[j + 1]; a.data[j + 2] = b.data[j + 2]; }
    x.putImageData(a, 0, 0);
  }
  const t = new THREE.CanvasTexture(c);
  for (const key of ['flipY', 'colorSpace', 'wrapS', 'wrapT', 'magFilter', 'minFilter', 'anisotropy', 'channel']) if (key in m.map) t[key] = m.map[key];
  t.needsUpdate = true; m.map = t;
  if ('shadeMultiplyTexture' in m && m.shadeMultiplyTexture) m.shadeMultiplyTexture = t;
}
function paintDots(m, d) {                         // 🔵 polka dots on a part's texture (pajamas). Seeded so they don't jump on reload.
  const src = m.map && m.map.image; if (!src) return;
  const c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
  const x = c.getContext('2d'); x.drawImage(src, 0, 0);
  if (d.base) { x.globalCompositeOperation = 'multiply'; x.fillStyle = d.base; x.fillRect(0, 0, c.width, c.height);   // tint the cloth in the texture itself...
                x.globalCompositeOperation = 'destination-in'; x.drawImage(src, 0, 0); }                             // ...keeping its see-through parts
  x.globalCompositeOperation = 'source-atop'; x.fillStyle = d.color || '#fff';                                          // ...so the dots stay bright (not tinted)
  const pp = ppmOf(m);
  if (pp) dotsOn(x, c.width, c.height, pp, d.color);
  else { let seed = 7; const rnd = () => (seed = (seed * 9301 + 49297) % 233280) / 233280; const k = c.width / 1024;
    for (let i = 0; i < (d.n || 200); i++) { x.beginPath(); x.arc(rnd() * c.width, rnd() * c.height, (d.r || 6) * k, 0, 7); x.fill(); } }
  const t = new THREE.CanvasTexture(c);
  for (const key of ['flipY', 'colorSpace', 'wrapS', 'wrapT', 'magFilter', 'minFilter', 'anisotropy', 'channel']) if (key in m.map) t[key] = m.map[key];
  t.needsUpdate = true; m.map = t;
  if ('shadeMultiplyTexture' in m && m.shadeMultiplyTexture) m.shadeMultiplyTexture = t;
}
// 🏋️ GYM outfit (Alex 11/11: "take the shorts you had for the opp lab thing but make the top part of the shorts blend in so it
// looks nicer, then make her like a sports bra so we can do like exercise"). Only worn with ?outfit=gym.
// Top = her blouse restyled (NOT removed: the skin under it has holes + painted lingerie): flat charcoal + accent trim laid out
// on the BODY (underbust band, hem band, sleeve cuffs), so the bands are level all the way around whatever the texture stretch.
function _canvasFrom(m) { const src = m.map && m.map.image; if (!src) return null;
  const c = document.createElement('canvas'); c.width = src.width; c.height = src.height; c.getContext('2d').drawImage(src, 0, 0); return c; }
function _setMap(m, c) { const t = new THREE.CanvasTexture(c);
  for (const key of ['flipY', 'colorSpace', 'wrapS', 'wrapT', 'magFilter', 'minFilter', 'anisotropy', 'channel']) if (key in m.map) t[key] = m.map[key];
  t.needsUpdate = true; m.map = t; if ('shadeMultiplyTexture' in m && m.shadeMultiplyTexture) m.shadeMultiplyTexture = t; }
// paint every part of this material's triangles where f(vertex) >= 0 for all fs (f is linear inside a triangle → clip the UV triangle)
function worldBand(x, W, H, o, m, fs, color, skip = null) {
  const g = o?.geometry, pos = g?.attributes.position, uv = g?.attributes.uv; if (!pos || !uv) return;
  const mats = Array.isArray(o.material) ? o.material : [o.material], mi = mats.indexOf(m); if (mi < 0) return;
  const idx = g.index ? g.index.array : null, groups = g.groups.length ? g.groups.filter(gr => gr.materialIndex === mi) : [{ start: 0, count: idx ? idx.length : pos.count }];
  x.save(); x.globalCompositeOperation = 'source-atop'; x.fillStyle = color; x.strokeStyle = color; x.lineWidth = 2; x.lineJoin = 'round';
  for (const gr of groups) for (let t = gr.start; t < gr.start + gr.count; t += 3) {
    const vs = [0, 1, 2].map(j => { const k = idx ? idx[t + j] : t + j; return { u: uv.getX(k) * W, v: uv.getY(k) * H, X: pos.getX(k), Y: pos.getY(k), Z: pos.getZ(k) }; });
    if (skip && skip(vs)) continue;
    let poly = vs.map(p => ({ ...p }));
    for (const f of fs) {                                           // Sutherland-Hodgman against f >= 0
      const out = []; for (let i = 0; i < poly.length; i++) { const A = poly[i], B = poly[(i + 1) % poly.length], fa = f(A), fb = f(B);
        if (fa >= 0) out.push(A); if ((fa >= 0) !== (fb >= 0)) { const s = fa / (fa - fb); out.push({ u: A.u + (B.u - A.u) * s, v: A.v + (B.v - A.v) * s, X: A.X + (B.X - A.X) * s, Y: A.Y + (B.Y - A.Y) * s, Z: A.Z + (B.Z - A.Z) * s }); } }
      poly = out; if (poly.length < 3) break; }
    if (poly.length < 3) continue;
    x.beginPath(); x.moveTo(poly[0].u, poly[0].v); for (const p of poly.slice(1)) x.lineTo(p.u, p.v); x.closePath(); x.fill(); x.stroke();
  }
  x.restore();
}
function officeBlouse(m, o) {   // 💼 (11/19) blouse under the blazer: dark everywhere the blazer covers (it poked through at the waist + back), white only in the front V + the cuffs
  const c = _canvasFrom(m); if (!c) return; const x = c.getContext('2d'), W = c.width, H = c.height;
  x.save(); x.globalCompositeOperation = 'source-atop'; x.fillStyle = '#1c1c1e'; x.fillRect(0, 0, W, H); x.restore();
  worldBand(x, W, H, o, m, [p => p.Y - 1.12, p => -0.03 - p.Z], '#3a3a3d');   // 12/17: jacket grey behind the lapel slot (chest), dark stays at the waist
  { const bv = (new URLSearchParams(location.search).get('bv') || '').split(',').map(Number), V = bv.length === 3 ? { y0: bv[0], w0: bv[1], k: bv[2] } : { y0: 1.19, w0: 0, k: 1.15 };   // 12/17: V tapers to a point UNDER the lapels (was a flat cut at Y 1.17 = a visible line)
    worldBand(x, W, H, o, m, [p => p.Y - V.y0, p => -0.03 - p.Z, p => p.X + V.w0 + (p.Y - V.y0) * V.k, p => V.w0 + (p.Y - V.y0) * V.k - p.X], '#ffffff'); }   // front V (front = -Z)
  worldBand(x, W, H, o, m, [p => p.Y - 1.29, p => 0.02 - p.Z, p => p.X + 0.12, p => 0.12 - p.X], '#ffffff');   // around the neck under the collar (dark strips showed there)
  worldBand(x, W, H, o, m, [p => p.X - 0.47], '#ffffff'); worldBand(x, W, H, o, m, [p => -p.X - 0.47], '#ffffff');   // cuffs (T-pose bind, |X| > 0.47)
  _setMap(m, c);
}
const isArmTri = vs => { const mx = vs.reduce((s, p) => s + Math.abs(p.X), 0) / 3, my = vs.reduce((s, p) => s + p.Y, 0) / 3; return my > 1.15 && mx > 0.055 + (1.40 - my) * (0.08 / 0.23); };   // same raglan line as worldWool
function sportTop(m, o, sp) {
  const c = _canvasFrom(m); if (!c) return; const x = c.getContext('2d'), W = c.width, H = c.height;
  x.save(); x.globalCompositeOperation = 'source-atop'; x.fillStyle = sp.base; x.fillRect(0, 0, W, H); x.restore();   // flat charcoal (keeps see-through edges)
  if (sp.accent && /CLOTH_03/.test(m.name || '')) {
    const torso = vs => isArmTri(vs) || vs.every(p => Math.abs(p.X) > 0.2);
    if (sp.band) worldBand(x, W, H, o, m, [p => p.Y - sp.band[0], p => sp.band[1] - p.Y], sp.accent, torso);       // underbust band (sports-bra line)
    if (sp.hem) {                                                    // hem band: the cloth's visible bottom edge is where the texture turns see-through,
      const img = x.getImageData(0, 0, W, H).data, band = Math.round(sp.hem * H);   // so trace it per column of the torso panel and paint just above it
      const x0 = Math.ceil(W * 0.24), x1 = Math.floor(W * 0.757), hem = [];
      for (let px = x0; px < x1; px++) { let py = Math.floor(H * 0.3); while (py < H * 0.5 && img[(py * W + px) * 4 + 3] > 128) py++; hem.push(py); }   // end of the solid run
      const sm = hem.map((_, i) => { const w = hem.slice(Math.max(0, i - 8), i + 9).sort((a, b) => a - b); return w[w.length >> 1]; });          // median: no notches
      x.save(); x.globalCompositeOperation = 'destination-out';      // the blouse has stray buttons painted below its hem (hidden by the skirt before): erase them
      sm.forEach((py, i) => x.fillRect(x0 + i, py, 1, H * 0.5 - py)); x.restore();
      x.save(); x.globalCompositeOperation = 'source-atop'; x.fillStyle = sp.accent; sm.forEach((py, i) => x.fillRect(x0 + i, py - band, 1, band + 2)); x.restore();
    }
    if (sp.cuff) worldBand(x, W, H, o, m, [p => Math.abs(p.X) - sp.cuff[0], p => sp.cuff[1] - Math.abs(p.X)], sp.accent, vs => !isArmTri(vs));   // sleeve cuffs
  }
  _setMap(m, c);
}
const WINTER_RAMP = [[0.0, [20, 32, 64]], [0.35, [46, 86, 150]], [0.62, [126, 176, 222]], [0.85, [214, 232, 246]], [1.0, [250, 252, 255]]];   // navy → blue → ice → snow
function winterize(m) {   // ❄️ (12/1) recolor a whole texture onto WINTER_RAMP by brightness: keeps stripes + shading, drops the autumn hues
  const c = _canvasFrom(m); if (!c) return; const x = c.getContext('2d'), img = x.getImageData(0, 0, c.width, c.height), d = img.data;
  for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 10) continue;
    const l = Math.min(1, Math.max(0, (0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]) / 255 * 1.08));
    let k = 1; while (k < WINTER_RAMP.length - 1 && WINTER_RAMP[k][0] < l) k++;
    const [t0, c0] = WINTER_RAMP[k - 1], [t1, c1] = WINTER_RAMP[k], f = (l - t0) / Math.max(1e-6, t1 - t0);
    for (let j = 0; j < 3; j++) d[i + j] = c0[j] + (c1[j] - c0[j]) * f; }
  x.putImageData(img, 0, 0); _setMap(m, c);
}
function mustardTo(m, rgb) {   // ❄️ (12/1) only the saturated mustard/orange pixels (the turtleneck in the body texture) → rgb, keeping shading; skin is left alone
  const c = _canvasFrom(m); if (!c) return; const x = c.getContext('2d'), img = x.getImageData(0, 0, c.width, c.height), d = img.data;
  for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 10) continue; const r = d[i], g = d[i + 1], b = d[i + 2], mx = Math.max(r, g, b), mn = Math.min(r, g, b), v = mx / 255, sat = mx ? (mx - mn) / mx : 0;
    if (sat < 0.5 || v < 0.25 || r < g || g < b) continue; const hue = 60 * ((g - b) / Math.max(1, mx - mn)); if (hue < 22 || hue > 58) continue;
    const k = Math.min(1.05, 0.55 + 0.5 * v); d[i] = rgb[0] * k; d[i + 1] = rgb[1] * k; d[i + 2] = rgb[2] * k; }
  x.putImageData(img, 0, 0); _setMap(m, c);
}
// 🙆 Alex 12/13: "when she lifts her arms ... it looks weird". The halter top's armhole verts were skinned to the UpperArm bones, so raising the arms
// lifted the sides into jagged dark flaps. Move that arm weight to UpperChest (sleeveless top = no reason to follow the arm) and push those verts
// `push` m out along their normals so her skin can't poke through the armhole edge. Runs once per geometry. Tested front/3-4/back, arms up/down/wave.
const _pinnedTops = new WeakSet();
function pinTopToChest(o, push = 0.006) {
  if (!o.isSkinnedMesh || _pinnedTops.has(o.geometry)) return; _pinnedTops.add(o.geometry);
  const g = o.geometry, bones = o.skeleton.bones.map(b => b.name), to = bones.indexOf('J_Bip_C_UpperChest'); if (to < 0) return;
  const si = g.attributes.skinIndex, sw = g.attributes.skinWeight, pos = g.attributes.position, nor = g.attributes.normal;
  for (let i = 0; i < si.count; i++) { let a = 0, k0 = -1;
    for (let k = 0; k < 4; k++) { const w = sw.getComponent(i, k); if (w > 0 && /UpperArm|LowerArm/.test(bones[si.getComponent(i, k)])) { a += w; sw.setComponent(i, k, 0); if (k0 < 0) k0 = k; } }
    if (!a) continue;
    if (push && nor) pos.setXYZ(i, pos.getX(i) + nor.getX(i) * push, pos.getY(i) + nor.getY(i) * push, pos.getZ(i) + nor.getZ(i) * push);
    let put = false; for (let k = 0; k < 4; k++) if (si.getComponent(i, k) === to && sw.getComponent(i, k) > 0) { sw.setComponent(i, k, sw.getComponent(i, k) + a); put = true; break; }
    if (!put) { si.setComponent(i, k0, to); sw.setComponent(i, k0, a); } }
  si.needsUpdate = sw.needsUpdate = pos.needsUpdate = true;
}

function blackTo(m, hex) {   // 🎨 recolor only the near-black pixels of a texture (the gym body's black base layer) to hex, keeping their shading
  const c = _canvasFrom(m); if (!c) return; const x = c.getContext('2d'), W = c.width, H = c.height, img = x.getImageData(0, 0, W, H), d = img.data;
  const tr = (hex >> 16) & 255, tg = (hex >> 8) & 255, tb = hex & 255;
  for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 10) continue; const l = (d[i] + d[i + 1] + d[i + 2]) / 3; if (l > 40 || Math.max(d[i], d[i + 1], d[i + 2]) - Math.min(d[i], d[i + 1], d[i + 2]) > 18) continue;
    const k = 0.75 + l / 160; d[i] = Math.min(255, tr * k); d[i + 1] = Math.min(255, tg * k); d[i + 2] = Math.min(255, tb * k); }
  x.putImageData(img, 0, 0); _setMap(m, c);
}
// 🦾 tiny tattoo decal (Alex 11/11: the chibi Iron Man drawing, "as an easter egg / honor to where the idea to make my own Jarvis came from").
// Projects a PNG straight onto the BACK of her body at a world spot (cx, cy, height h in meters): each body triangle in the box gets the
// matching piece of the picture via an affine image→UV transform, clipped to the triangle. Back = +Z on this model.
export function addTattoo(m, o, t) {
  const img = new Image(); img.onload = () => {
    const c = _canvasFrom(m); if (!c) return; const x = c.getContext('2d'), W = c.width, H = c.height, g = o.geometry, pos = g.attributes.position, uv = g.attributes.uv;
    const mats = Array.isArray(o.material) ? o.material : [o.material], mi = mats.indexOf(m), idx = g.index.array;
    const groups = g.groups.length ? g.groups.filter(gr => gr.materialIndex === mi) : [{ start: 0, count: idx.length }];
    const hh = t.h, ww = hh * img.width / img.height, flip = t.flip ? -1 : 1;
    const toImg = k => [((pos.getX(k) - t.cx) * flip / ww + 0.5) * img.width, ((t.cy - pos.getY(k)) / hh + 0.5) * img.height];
    for (const gr of groups) for (let i = gr.start; i < gr.start + gr.count; i += 3) {
      const ks = [idx[i], idx[i + 1], idx[i + 2]];
      if (ks.some(k => pos.getZ(k) * (t.side ?? 1) < (t.zMin ?? 0.02))) continue;                                     // back side only
      const P = ks.map(toImg); if (P.every(p => p[0] < 0) || P.every(p => p[0] > img.width) || P.every(p => p[1] < 0) || P.every(p => p[1] > img.height)) continue;
      const U = ks.map(k => [uv.getX(k) * W, uv.getY(k) * H]);
      const [[x0, y0], [x1, y1], [x2, y2]] = P, [[u0, v0], [u1, v1], [u2, v2]] = U, d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0); if (Math.abs(d) < 1e-6) continue;
      const a = ((u1 - u0) * (y2 - y0) - (u2 - u0) * (y1 - y0)) / d, b = ((u2 - u0) * (x1 - x0) - (u1 - u0) * (x2 - x0)) / d;
      const cc = ((v1 - v0) * (y2 - y0) - (v2 - v0) * (y1 - y0)) / d, dd = ((v2 - v0) * (x1 - x0) - (v1 - v0) * (x2 - x0)) / d;
      x.save(); x.beginPath(); x.moveTo(u0, v0); x.lineTo(u1, v1); x.lineTo(u2, v2); x.closePath(); x.clip();
      x.setTransform(a, cc, b, dd, u0 - a * x0 - b * y0, v0 - cc * x0 - dd * y0); x.globalAlpha = t.alpha ?? 0.92; x.drawImage(img, 0, 0); x.restore();
    }
    _setMap(m, c);
  }; img.src = t.src;
}
function topStripe(m, o, st) {   // 🟦 a horizontal stripe across a top, measured up from its own lowest edge (Alex 11/11: "add a blue stripe ... to the top")
  const c = _canvasFrom(m); if (!c) return; const g = o?.geometry, pos = g?.attributes.position; if (!pos) return;
  const mats = Array.isArray(o.material) ? o.material : [o.material], mi = mats.indexOf(m), idx = g.index ? g.index.array : null;
  const groups = g.groups.length ? g.groups.filter(gr => gr.materialIndex === mi) : [{ start: 0, count: idx ? idx.length : pos.count }];
  let minY = Infinity; for (const gr of groups) for (let t = gr.start; t < gr.start + gr.count; t++) { const k = idx ? idx[t] : t; if (Math.abs(pos.getX(k)) < 0.04) minY = Math.min(minY, pos.getY(k)); }   // hem height at the center line
  const y0 = minY + (st.from ?? 0.012), y1 = minY + (st.to ?? 0.03);
  worldBand(c.getContext('2d'), c.width, c.height, o, m, [p => p.Y - y0, p => y1 - p.Y], st.color);
  _setMap(m, c);
}
function bodyUnder(m, hex) {   // the red lingerie underlayer painted in her skin texture pokes through at the chest: paint it the top's color
  const c = _canvasFrom(m); if (!c) return; const x = c.getContext('2d'), W = c.width, H = c.height, img = x.getImageData(0, 0, W, H), d = img.data;
  const tr = (hex >> 16) & 255, tg = (hex >> 8) & 255, tb = hex & 255;
  for (let py = Math.floor(H * 0.2); py < H * 0.36; py++) for (let px = Math.floor(W * 0.23); px < W * 0.77; px++) { const i = (py * W + px) * 4; if (d[i + 3] < 10) continue;
    const lum = (0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]) / 255; if (!(d[i] > d[i + 1] * 1.25 || lum < 0.42)) continue;
    d[i] = tr; d[i + 1] = tg; d[i + 2] = tb; }
  x.putImageData(img, 0, 0); _setMap(m, c);
}
// 🩳 gym shorts, ported from motion_lab.html addShorts() (the OPP lab patient) and reworked so the top blends in:
// ONE skin-tight copy of her own skin triangles (skinned, so it bends with every squat/lunge), no rigid leg tubes (their open
// top rims stuck out at the hip = the hard edge). The paint hugs the waist (2.5 mm), flares gently down the thigh (looser leg
// opening), ends in a clean shader-cut hem (inseam 0.215 m below the hip joint: any shorter shows the lace tops of her painted stockings) (with a small split curve on the outside of each leg), and keeps the lab's gluteal-cleft fill.
export function addGymShorts(vrm, color = 0x141418, opt = {}) {
  const R = n => vrm.humanoid.getRawBoneNode(n);
  vrm.scene.traverse(o => {
    if (!o.isSkinnedMesh || o.name === 'gymShorts') return; const ms = Array.isArray(o.material) ? o.material : [o.material]; if (!ms.some(m => /Body_00_SKIN/.test(m.name || ''))) return;
    const sk = o.skeleton, bp = n => { const k = sk.bones.indexOf(R(n)); return new THREE.Vector3().setFromMatrixPosition(sk.boneInverses[k].clone().invert()); };
    const hp = bp('hips'), cp = bp('chest'), ul = bp('leftUpperLeg'), hemY = ul.y - (opt.inseam ?? 0.215), topY = opt.waistUp != null ? hp.y + opt.waistUp : cp.y + 0.02, legX = Math.abs(ul.x - hp.x);
    const pos = o.geometry.attributes.position, idx = o.geometry.index, v = new THREE.Vector3(), N = pos.count;
    const by = new Float32Array(N), bx = new Float32Array(N), bz = new Float32Array(N), amt = new Float32Array(N);
    for (let k = 0; k < N; k++) { v.fromBufferAttribute(pos, k).applyMatrix4(o.bindMatrix); by[k] = v.y; bx[k] = v.x - hp.x; bz[k] = v.z - hp.z;
      const t = 1 - THREE.MathUtils.smoothstep(v.y, hemY, ul.y + 0.02);              // 0 at the hip → 1 at the hem
      amt[k] = 0.0025 + (opt.flare ?? 0.006) * t * t; }
    const inBand = k => by[k] > hemY - 0.06 && by[k] < topY && Math.abs(bx[k]) < 0.2, keep = [];
    const g0 = o.geometry.groups[0], st = g0 ? g0.start : 0, cnt = g0 ? g0.count : idx.count;
    for (let t = st; t < st + cnt; t += 3) { const a = idx.getX(t), b = idx.getX(t + 1), c = idx.getX(t + 2);
      if (inBand(a) && inBand(b) && inBand(c) && Math.max(by[a], by[b], by[c]) > hemY - 0.02) keep.push(a, b, c); }
    const g = new THREE.BufferGeometry(); for (const k of ['position', 'skinIndex', 'skinWeight']) g.setAttribute(k, o.geometry.attributes[k]); g.setIndex(keep);
    // welded normals: UV-seam vertices share a position but not a normal, so pushing along their own normals opened hairline cracks
    // (skin showed through as light dashes). Average the normal per position so the pushed surface stays closed.
    const nrm = o.geometry.attributes.normal, sum = new Map(), key = k => `${pos.getX(k).toFixed(4)},${pos.getY(k).toFixed(4)},${pos.getZ(k).toFixed(4)}`, wn = new Float32Array(N * 3);
    for (let k = 0; k < N; k++) { const kk = key(k), e = sum.get(kk) || [0, 0, 0]; e[0] += nrm.getX(k); e[1] += nrm.getY(k); e[2] += nrm.getZ(k); sum.set(kk, e); }
    for (let k = 0; k < N; k++) { const e = sum.get(key(k)), l = Math.hypot(e[0], e[1], e[2]) || 1; wn[k * 3] = e[0] / l; wn[k * 3 + 1] = e[1] / l; wn[k * 3 + 2] = e[2] / l; }
    g.setAttribute('normal', new THREE.BufferAttribute(wn, 3));
    g.setAttribute('aAmt', new THREE.BufferAttribute(amt, 1)); g.setAttribute('aBY', new THREE.BufferAttribute(by, 1)); g.setAttribute('aBX', new THREE.BufferAttribute(bx, 1)); g.setAttribute('aBZ', new THREE.BufferAttribute(bz, 1));
    // gluteal-cleft fill (motion_lab seatFill, Alex 11/9: painted clothes showed the butt crack): back-of-pelvis verts near the midline pushed back
    const out = new Float32Array(N * 3), inv = o.bindMatrix.clone().invert(), back = new THREE.Vector3(0, 0, 1).transformDirection(inv), Wd = 0.055;
    for (let k = 0; k < N; k++) { v.fromBufferAttribute(pos, k).applyMatrix4(o.bindMatrix);
      const dx = Math.abs(v.x - hp.x), up = THREE.MathUtils.smoothstep(v.y, ul.y - 0.17, ul.y - 0.07) * (1 - THREE.MathUtils.smoothstep(v.y, hp.y - 0.01, hp.y + 0.05));
      if (v.z - hp.z > 0.01 && dx < Wd && up > 0) { const a = Math.pow(1 - dx / Wd, 1.5) * (opt.cleft ?? 0.032) * up; out[k * 3] = back.x * a; out[k * 3 + 1] = back.y * a; out[k * 3 + 2] = back.z * a; } }
    g.setAttribute('aPush', new THREE.BufferAttribute(out, 3));
    const pm = new THREE.MeshStandardMaterial({ color, roughness: 0.85, side: THREE.DoubleSide }); pm.name = 'GymShorts';
    const U = { uTop: { value: opt.waistUp != null ? topY : 99 }, uHem: { value: hemY }, uSlit: { value: opt.slit ?? 0.03 }, uLegX: { value: legX }, uStripe: { value: new THREE.Color(opt.stripe ?? 0x2fd0c0) }, uStripeW: { value: opt.stripe === null ? 0 : (opt.stripeW ?? 0.005) } };
    pm.onBeforeCompile = sh => { Object.assign(sh.uniforms, U);
      sh.vertexShader = 'attribute vec3 aPush;\nattribute float aAmt;\nattribute float aBY;\nattribute float aBX;\nattribute float aBZ;\nvarying float vBY;\nvarying float vBX;\nvarying float vBZ;\n' + sh.vertexShader
        .replace('#include <begin_vertex>', '#include <begin_vertex>\n transformed += aPush; vBY = aBY; vBX = aBX; vBZ = aBZ;')
        .replace('#include <skinning_vertex>', '#include <skinning_vertex>\n transformed += normalize(objectNormal) * aAmt;');
      sh.fragmentShader = 'uniform float uTop;\nuniform float uHem;\nuniform float uSlit;\nuniform float uLegX;\nuniform vec3 uStripe;\nuniform float uStripeW;\nvarying float vBY;\nvarying float vBX;\nvarying float vBZ;\n' + sh.fragmentShader
        .replace('void main() {', 'void main() {\n  float side = smoothstep(uLegX + 0.035, uLegX + 0.075, abs(vBX));   // outside of each thigh\n  if (vBY < uHem + uSlit * side || vBY > uTop) discard;')
        .replace('#include <color_fragment>', '#include <color_fragment>\n  diffuseColor.rgb = mix(diffuseColor.rgb, uStripe, step(abs(vBZ + 0.016), uStripeW) * step(uLegX, abs(vBX)));   // accent side stripe down the outer seam'); };
    const mesh = new THREE.SkinnedMesh(g, pm); mesh.name = 'gymShorts'; mesh.frustumCulled = false;
    o.parent.add(mesh); mesh.position.copy(o.position); mesh.quaternion.copy(o.quaternion); mesh.scale.copy(o.scale); mesh.bind(sk, o.bindMatrix);
    window.jarvisShorts = mesh;
  });
}
export function dressOutfit(vrm) {
  const q = new URLSearchParams(location.search).get('outfit');
  const noCollar = !collarOn();
  if (noCollar) vrm.scene.traverse(o => { if (!o.isMesh) return; (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => { if (/Tops_01_CLOTH/.test(m.name || '')) m.visible = false; }); });
  if (!STYLE.buckle && !(OUTFITS[q || ''] || {})['Bottoms_01_CLOTH']) {   // 🔘 buckle off even on the plain black skirt
    const hr0 = new Date().getHours(), nm = q === 'off' ? null : q || (pajamaTime() && 'pajamas') || OUTFIT_DAYS[`${String(new Date().getMonth() + 1).padStart(2, '0')}-${String(new Date().getDate()).padStart(2, '0')}`] || OUTFIT_SEASONS[currentSeason] || OUTFIT_MONTHS[new Date().getMonth() + 1];
    if (!(OUTFITS[nm] || {})['Bottoms_01_CLOTH']) vrm.scene.traverse(o => { if (!o.isMesh) return; (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      if (/Bottoms_01_CLOTH/.test(m.name || '') && !/Outline/.test(m.name || '')) recolorDark(m, 0x1c1c1e, false); }); });
  }
  if (!laceOn()) vrm.scene.traverse(o => { if (!o.isMesh) return; (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {   // 🧵 no lace on the blouse
    if (/Onepiece_00_CLOTH_0[13]/.test(m.name || '') && !/Outline/.test(m.name || '')) plainCloth(m, '#ffffff'); }); });
  const today = `${String(new Date().getMonth() + 1).padStart(2, '0')}-${String(new Date().getDate()).padStart(2, '0')}`;
  const hr = new Date().getHours(), night = pajamaTime();   // 🌙 bedtime: pajamas 10 PM-6 AM (Alex 11/5)
  let isGymModel = false; vrm.scene.traverse(o => { if (o.isMesh && (Array.isArray(o.material) ? o.material : [o.material]).some(m => /^Part_training_wear/.test(m.name || ''))) isGymModel = true; });   // 🏋️ baked gym VRM (Alex 11/11)
  let isSundress = false; vrm.scene.traverse(o => { if (o.isMesh && (Array.isArray(o.material) ? o.material : [o.material]).some(m => /^Part_sundress/.test(m.name || ''))) isSundress = true; });   // 👗 baked autumn sundress VRM (11/15): its colours are in the model, so no date/season recolour (only an explicit ?outfit=)
  if (isSundress && q !== 'off' && !OUTFITS[q || '']) {
    // ❄️ Alex 12/1: "make her dress more winter colors". Repaint the baked autumn sundress by brightness onto a winter ramp
    // (navy → blue → ice → snow), so the stripes and the folds' shading stay. ?winter=off brings the autumn colours back.
    if (new URLSearchParams(location.search).get('winter') !== 'off') vrm.scene.traverse(o => { if (!o.isMesh) return;
      (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => { const n = m.name || ''; if (/Outline/.test(n)) return;
        if (/^Part_sundress_(Dress|Petticoat)/.test(n)) winterize(m);
        else if (/Body_00_SKIN/.test(n)) mustardTo(m, [236, 241, 247]); }); });   // the mustard turtleneck is painted in the body texture → snow white
    return 'sundress'; }
  let isOffice = false; vrm.scene.traverse(o => { if (o.isMesh && (Array.isArray(o.material) ? o.material : [o.material]).some(m => /^Part_office/.test(m.name || ''))) isOffice = true; });   // 💼 blazer model (11/19): professional, so no date/season recolour
  const officeName = isOffice && q !== 'off' && !OUTFITS[q || ''] ? 'office' : null;
  const name = officeName ? officeName : isGymModel && q !== 'off' && !OUTFITS[q || ''] ? ((currentSeason === 'veterans' || currentSeason === 'july4') ? 'gymFlag' : 'gymLive') : q === 'off' ? null : q || (night && 'pajamas') || OUTFIT_DAYS[today] || OUTFIT_SEASONS[currentSeason] || OUTFIT_MONTHS[new Date().getMonth() + 1]; const fit = OUTFITS[name]; if (!fit) return null;
  vrm.scene.traverse(o => { if (!o.isMesh) return; (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
    const n = m.name || '';
    for (const [part, p] of Object.entries(fit)) if (part !== 'glasses' && part !== 'slippers' && part !== 'shorts' && p.hide && new RegExp(part).test(n)) m.visible = false;   // { hide: true } = that part is not worn (outline too)
    if (/Outline/.test(n)) return;
    for (const [part, p] of Object.entries(fit)) { if (part === 'glasses' || part === 'slippers' || part === 'shorts' || p.hide || !new RegExp(part).test(n)) continue;
      if (p.dark != null) recolorDark(m, p.dark, STYLE.buckle);
      if (p.pants) { legsToPants(m, p.pants, o); continue; }
      if (p.sport) sportTop(m, o, p.sport);
      if (p.stripe) topStripe(m, o, p.stripe);
      if (p.blackTo != null) blackTo(m, p.blackTo);
      if (p.tattoo) addTattoo(m, o, p.tattoo);
      if (p.pinArms) pinTopToChest(o, p.pinArms);   // 🙆 (12/13) arms up: the top's armhole edge stopped flaring up with the arms
      if (p.swapRB) for (const key of ['map', 'matcapTexture', 'shadeMultiplyTexture']) {   // 🔵 orange → blue but KEEP the shine (Alex 11/11: "I liked the shiny part"): swap red/blue in the texture + its matcap
        const tex = m[key]; const img = tex && tex.image; if (!img || !img.width) continue;
        const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
        const id = x.getImageData(0, 0, c.width, c.height), d = id.data; for (let i = 0; i < d.length; i += 4) { const r = d[i]; d[i] = d[i + 2]; d[i + 2] = r; } x.putImageData(id, 0, 0);
        const t = new THREE.CanvasTexture(c); for (const k of ['flipY', 'colorSpace', 'wrapS', 'wrapT', 'magFilter', 'minFilter', 'channel']) if (k in tex) t[k] = tex[k]; t.needsUpdate = true; m[key] = t; m.needsUpdate = true; }
      if (p.solid != null) { m.matcapTexture = null; if (m.matcapFactor) m.matcapFactor.set(0x000000); m.map = null; m.shadeMultiplyTexture = null; if (m.color) m.color.set(p.solid); m.needsUpdate = true; }   // 🔵 flat color, drops texture + matcap (the heart glasses' color lives in a matcap)
      if (p.band) { const c = _canvasFrom(m); if (c) { worldBand(c.getContext('2d'), c.width, c.height, o, m, [q => q.Y - p.band.y0, q => p.band.y1 - q.Y], p.band.color, vs => vs.some(q => Math.abs(q.X) > 0.2)); _setMap(m, c); } }   // 🟦 world-height band on any texture
      if (p.officeBlouse) officeBlouse(m, o);
      if (p.under != null) bodyUnder(m, p.under);
      if (p.wool) woolCloth(m, o);
      if (p.dots) paintDots(m, p.dots);
      if (p.placket) paintPlacket(m, p.placket);
      if (p.color != null && m.color) m.color.set(p.color);
      if (p.boost && m.color) m.color.multiplyScalar(p.boost);   // brighten a part to match another (colour >1 = lighter)
      if (p.shade != null) { if (m.shadeColorFactor) m.shadeColorFactor.set(p.shade); else if (m.uniforms && m.uniforms.shadeColorFactor) m.uniforms.shadeColorFactor.value.set(p.shade); }
    } }); });
  if (fit.wearGlasses) { const gb = vrm.scene.getObjectByName('J_Opt_C_Glasses_01'); if (gb) { gb.position.fromArray(fit.wearGlasses.pos); gb.rotation.set(...fit.wearGlasses.rot); } }   // 😎 heart sunglasses moved from her head onto her eyes (Alex 11/11)
  if (fit.shorts) { try { addGymShorts(vrm, fit.shorts, fit.shortsOpt || {}); } catch (e) { console.warn('[gym shorts]', e); } }   // 🩳 gym
  if (fit.slippers) { try { addSlippers(vrm, fit.slippers); } catch (e) { console.warn('[slippers]', e); } }
  // 👓 outfit glasses (Alex 11/5: "can you change her glasses color or take them off"): glasses: 'off' | { frame, lens }
  const G = window.jarvisGlasses, gl = fit.glasses;
  if (G && gl === 'off') G.visible = false;
  else if (G && gl) { if (gl.frame != null) { G.userData.frame.color.set(gl.frame); if (G.userData.frame.emissive) G.userData.frame.emissive.set(gl.glow ?? 0x000000); }
                      if (gl.lens != null) G.userData.lenses.forEach(m => m.color.set(gl.lens)); }
  return name;
}
