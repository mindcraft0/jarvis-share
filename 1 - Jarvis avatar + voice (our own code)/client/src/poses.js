// 🤖 Hand-built poses for Jarvis (Alex 11/9: "make Jarvis give a thumbs up with your new powers").
// Same idea as the OPP Motion Lab: a pose is a few ANATOMICAL angles (shoulder flexion, elbow flexion,
// finger curl...), turned into bone rotations by the lab's setArm/setFingers math. No FBX file needed.
//
// It's an OVERLAY: every frame, after the Mixamo idle has posed her, the bones named in the pose are
// slerped toward the target by a weight that ramps 0 -> 1 -> 0. So it blends on top of whatever she's
// doing (idle, talking) and hands control back smoothly.
//
//   window.jarvisPose('thumbs_up')                 // play a preset
//   window.jarvisPose({ R: { sf: 40, ef: 95 } }, { hold: 2 })   // or any custom pose
// From outside: POST :8200/react {"fx": "pose:thumbs_up", "expression": "happy"}
// (Ported from our Riko-build add-on, written by Claude for Alex 11/9-12/5. Own code.)
import * as THREE from 'three';

const D = Math.PI / 180;
const CARRY = 12;                                  // elbow carrying angle, as in motion_lab.html

// Anatomical keys (degrees). Arms (L / R): sf shoulder flexion, sa abduction, sh horizontal add, sr long-axis spin,
// ef elbow flexion, fp forearm roll (0 = thumb up, + = pronate), wf wrist flexion, wd radial/ulnar,
// mcp / pip / dip finger curl, fsp finger spread, tha / thf / thr thumb abduction / flexion / roll.
// Center (C): nf ns nr neck flexion / sidebend / rotation, tf ts tr trunk flexion / sidebend / rotation.
// A frame = { L?, R?, C?, t } where t = seconds from the start. Missing keys = 0.
export const POSES = {
  thumbs_up: {
    expression: 'happy',
    frames: [
      { t: 0.45, R: { sf: 35, sa: 20, sh: 10, ef: 95, fp: 0, wd: 0, mcp: 90, pip: 100, dip: 70, tha: 15, thf: -25 }, C: { ns: 6, nf: -4 } },
      { t: 0.7,  R: { sf: 42, sa: 20, sh: 10, ef: 85,  fp: 0, wd: 0, mcp: 90, pip: 100, dip: 70, tha: 15, thf: -25 }, C: { ns: 6, nf: -4 } },   // little pump
      { t: 0.95, R: { sf: 35, sa: 20, sh: 10, ef: 95, fp: 0, wd: 0, mcp: 90, pip: 100, dip: 70, tha: 15, thf: -25 }, C: { ns: 6, nf: -4 } },
    ],
    hold: 1.6,                                     // seconds to stay on the last frame before easing out
  },
};

// ✋ counting + air quotes (11/9, per-finger curl cI cM cR cL; tested on screen: palm faces the viewer at fp -80)
const HAND = { sf: 35, sa: 20, sh: 10, ef: 110, fp: -80, tha: 30, thf: 60 };          // thumb tucked across the palm
const FING = n => ({ cI: n >= 1 ? 0 : 1, cM: n >= 2 ? 0 : 1, cR: n >= 3 ? 0 : 1, cL: n >= 4 ? 0 : 1 });
for (let n = 1; n <= 5; n++)
  POSES['count_' + n] = { hold: 2, frames: [{ t: 0.35, R: { ...HAND, ...FING(n), ...(n === 5 ? { thf: -20, fsp: 12 } : {}) } }] };
// count_to_3 / count_to_5: one finger per ~0.9 s, to say a list along with her ("one... two... three")
for (const top of [3, 5]) POSES['count_to_' + top] = { hold: 1.5, frames: Array.from({ length: top }, (_, i) =>
  [{ t: 0.35 + i * 0.9, R: { ...HAND, ...FING(i + 1), ...(i === 4 ? { thf: -20, fsp: 12 } : {}) } },
   { t: 0.35 + i * 0.9 + 0.75, R: { ...HAND, ...FING(i + 1), ...(i === 4 ? { thf: -20, fsp: 12 } : {}) } }]).flat() };
// 🙄 air quotes: both hands up by the head, index + middle bend twice
const AQ = { sf: 55, sa: 30, sh: 5, ef: 125, fp: -80, cI: 0, cM: 0, cR: 1, cL: 1, tha: 30, thf: 60 }, AQb = { ...AQ, cI: 0.6, cM: 0.6 };
POSES.air_quotes = { expression: 'relaxed', hold: 0.4, frames: [
  { t: 0.35, L: AQ, R: AQ }, { t: 0.55, L: AQb, R: AQb }, { t: 0.75, L: AQ, R: AQ }, { t: 0.95, L: AQb, R: AQb }, { t: 1.15, L: AQ, R: AQ }] };

// 🤔 head scratch (11/9): hand on the side of the head above the ear (sr -60 turns the forearm UP; sa 135 / ef 145 slid to the temple),
// fingers wiggle 6x, head tilts toward the hand
{ const B = { sf: 30, sa: 112, sh: 10, sr: -60, ef: 132, fp: 30, wf: 30, tha: 20, thf: 20 };
  const up = { ...B, mcp: 25, pip: 30, dip: 15, wd: -8 }, dn = { ...B, mcp: 65, pip: 70, dip: 40, wd: 8 }, C = { ns: 8, nr: 6, nf: 6 };
  const fr = [{ t: 0.45, R: up, C }]; for (let i = 0; i < 6; i++) fr.push({ t: 0.6 + i * 0.16, R: i % 2 ? up : dn, C });
  POSES.scratch_head = { expression: 'surprised', hold: 0.5, frames: fr }; }
// 🫶 heart hands (11/9, matched to Alex's reference photo): curled fingers = the two top bumps, thumbs meet in a V at the bottom.
// Trunk locked forward (tf/ts/tr 0) so the idle's sway doesn't turn the heart sideways. sh 27 = fingertips touch; sh 29 overlaps.
{ const H = { sf: 28, sa: 22, sh: 26, ef: 100, fp: -10, wd: 50, wf: 0, mcp: 30, pip: 35, dip: 25, fsp: -8, tha: 75, thf: -10, thip: -15, lockSh: 1 };   // v9 (Alex's sunset photo): BIG open heart: long gently curved fingers, near-straight thumbs, big hole
  // ⚠ rig quirk: thumb abduction (tha) is NOT mirrored correctly for the right hand, so R needs tha NEGATED to abduct the same way as L
  POSES.heart_hands = { expression: 'happy', hold: 2.5, frames: [{ t: 0.5, L: H, R: { ...H, tha: -H.tha }, C: { tf: 0, ts: 0, tr: 0, hips: 0, ns: 6 } }] }; }
// 💪🫶 bicep heart (12/5, Alex: "the heart animation but like a bicep heart" = K-pop big arm heart over the head).
// Upper arms high with elbows out (sa 138 + the rig's 16° hang ≈ 154° true abduction), sr -90 puts the elbow bend in the
// front plane so the forearms angle IN over the head, wd 85 (radial) tips the hands down-inward so the fingertips meet
// in a little dip at top center = the heart's notch. sf 5 keeps the hands over the crown (sf + pushes the arms BACK when overhead).
// Neck + trunk + pelvis locked so it stays symmetric. Tuned with bone positions: fingertips ±0.02 m from center, ~0.26 m above head bone.
{ const B = { sf: 5, sa: 138, sh: 0, sr: -90, ef: 45, wd: 85, mcp: 10, pip: 10, dip: 5, fsp: -8, lockSh: 1 };
  POSES.bicep_heart = { expression: 'happy', hold: 3, frames: [{ t: 0.6, L: B, R: B, C: { tf: 0, ts: 0, tr: 0, hips: 0, nf: 0, ns: 0, nr: 0 } }] }; }

export function installPoseOverlay(vrm) {
  const meta0 = vrm.meta?.metaVersion === '0';
  const X = meta0 ? new THREE.Vector3(-1, 0, 0) : new THREE.Vector3(1, 0, 0);
  const Y = new THREE.Vector3(0, 1, 0);
  const Z = meta0 ? new THREE.Vector3(0, 0, -1) : new THREE.Vector3(0, 0, 1);
  const q = (ax, deg) => new THREE.Quaternion().setFromAxisAngle(ax, deg * D);
  const bone = n => vrm.humanoid.getNormalizedBoneNode(n);
  const TH = { flex: [Y, 1], abd: [X, 1], roll: [X, 1] };

  // pose -> { boneName: Quaternion }   (port of motion_lab.html setArm / setFingers / setCenter)
  function targets(fr) {
    const out = {};
    for (const side of ['L', 'R']) {
      const s0 = fr[side]; if (!s0) continue;
      const s = new Proxy(s0, { get: (o, k) => o[k] ?? 0 });
      const k = side === 'L' ? 1 : -1, P = side === 'L' ? 'left' : 'right';
      const base = q(Z, -74 * k);
      const move = q(Y, -s.sh * k).multiply(q(X, -s.sf)).multiply(q(Z, s.sa * k));
      if (s0.lockSh) out[P + 'Shoulder'] = new THREE.Quaternion();   // clavicle at rest: the idle's shoulder bob otherwise moves the hands (heart)
      out[P + 'UpperArm'] = move.multiply(base).multiply(q(X, s.sr));
      out[P + 'LowerArm'] = q(Z, CARRY * k * Math.max(0, 1 - s.ef / 60)).multiply(q(Y, -s.ef * k)).multiply(q(X, -s.fp));
      out[P + 'Hand'] = q(Z, -s.wf * k).multiply(q(Y, -s.wd * k));
      const SPR = { Index: -1, Middle: 0, Ring: 0.7, Little: 1.4 };
      for (const f of Object.keys(SPR)) {
        // per-finger curl (11/9, for counting / air quotes): cI cM cR cL = 0 straight .. 1 full fist; overrides mcp/pip/dip
        const c = s0['c' + f[0]];
        const mcp = c != null ? 90 * c : s.mcp, pip = c != null ? 100 * c : s.pip, dip = c != null ? 70 * c : s.dip;
        out[P + f + 'Proximal'] = q(Y, s.fsp * SPR[f] * k).multiply(q(Z, -mcp * k));
        out[P + f + 'Intermediate'] = q(Z, -pip * k);
        out[P + f + 'Distal'] = q(Z, -dip * k);
      }
      const ax = (key, deg) => q(TH[key][0], deg * TH[key][1] * k);
      out[P + 'ThumbMetacarpal'] = ax('abd', s.tha).multiply(ax('flex', s.thf * 0.5)).multiply(ax('roll', s.thr));
      out[P + 'ThumbProximal'] = ax('flex', s.thf * 0.6);
      out[P + 'ThumbDistal'] = ax('flex', s0.thip != null ? s0.thip : s.thf * 0.7);   // thip = thumb IP joint on its own (neg = hyperextend; heart's bottom point)
    }
    if (fr.C) {
      const s = new Proxy(fr.C, { get: (o, k) => o[k] ?? 0 });
      if ('nf' in fr.C || 'ns' in fr.C || 'nr' in fr.C) out.neck = q(X, s.nf).multiply(q(Z, -s.ns)).multiply(q(Y, s.nr));
      if ('hips' in fr.C) out.hips = q(Y, fr.C.hips);   // lock the pelvis facing forward (idle sway turns her sideways)
      if ('tf' in fr.C || 'ts' in fr.C || 'tr' in fr.C)
        for (const b of ['spine', 'chest', 'upperChest']) out[b] = q(X, s.tf / 3).multiply(q(Z, -s.ts / 3)).multiply(q(Y, s.tr / 3));
    }
    return out;
  }

  let cur = null;                                  // { frames: [{t, tg}], end, out, start }
  const ease = x => x < 0 ? 0 : x > 1 ? 1 : x * x * (3 - 2 * x);

  // 🔢 counting in sync with her voice (Alex 11/9: "1 (show 1) 2 (show 2)"): fire pose 'count_sync', then any sentence
  // she starts within 25 s that BEGINS with one/two/three/four/five raises that many fingers right as she says it.
  // Works for lists too: "One, viscosity. Two, vessel length. Three, radius."  (app.js calls jarvisCountCue per clip)
  let countUntil = 0;
  const WORDS = { one: 1, two: 2, three: 3, four: 4, five: 5, first: 1, second: 2, third: 3, fourth: 4, fifth: 5 };
  window.jarvisCountCue = (txt) => {
    if (performance.now() > countUntil) return;
    const m = String(txt || '').trim().toLowerCase().match(/^(?:number\s+)?(one|two|three|four|five|first|second|third|fourth|fifth|[1-5])\b/);
    if (!m) return;
    const n = WORDS[m[1]] || +m[1];
    window.jarvisPose('count_' + n, { hold: 4 });
    countUntil = performance.now() + 25000;
  };

  let lastTg = null;                               // what the overlay showed last frame (for smooth hand-offs)
  window.jarvisPose = (p, opts = {}) => {
    if (p === 'count_sync') { countUntil = performance.now() + 25000; return 'happy'; }
    const def = typeof p === 'string' ? POSES[p] : (p.frames ? p : { frames: [{ t: 0.45, ...p }] });
    if (!def) return console.warn('[pose] unknown', p);
    let frames = def.frames.map(f => ({ t: f.t, tg: targets(f) }));
    let full = false;
    if (cur && lastTg) {                           // already posing: morph from the current hand shape, no drop to idle
      const lead = frames[0].t; frames = [{ t: 0, tg: lastTg }, ...frames.map(f => ({ t: Math.max(0.05, f.t - lead + 0.25), tg: f.tg }))];
      full = true;
    }
    const last = frames[frames.length - 1].t, hold = opts.hold ?? def.hold ?? 1.5, out = opts.out ?? 0.5;
    cur = { frames, end: last + hold, out, start: performance.now() / 1000, full };
    return def.expression || null;
  };

  const tmp = new THREE.Quaternion();
  window.__poseOverlay = () => {
    if (!cur) return;
    const t = performance.now() / 1000 - cur.start, F = cur.frames;
    if (t > cur.end + cur.out) { cur = null; lastTg = null; return; }
    const w = t > cur.end ? 1 - ease((t - cur.end) / cur.out) : cur.full ? 1 : t < F[0].t ? ease(t / F[0].t) : 1;   // blend weight
    let a = F[0], b = F[0], u = 0;                 // which two frames we're between
    for (let i = 0; i < F.length - 1; i++) if (t >= F[i].t && t <= F[i + 1].t) { a = F[i]; b = F[i + 1]; u = ease((t - a.t) / (b.t - a.t)); }
    if (t > F[F.length - 1].t) a = b = F[F.length - 1];
    const snap = {};
    for (const n of new Set([...Object.keys(a.tg), ...Object.keys(b.tg)])) {
      const node = bone(n); if (!node) continue;
      const qa = a.tg[n] || b.tg[n], qb = b.tg[n] || a.tg[n];
      tmp.copy(qa).slerp(qb, u);
      snap[n] = tmp.clone();
      node.quaternion.slerp(tmp, w);
    }
    lastTg = snap;
  };
}
