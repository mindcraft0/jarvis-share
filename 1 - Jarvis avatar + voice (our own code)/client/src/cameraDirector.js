// (Ported from our Riko-build add-on, Oct 2026. Own code.)
// Auto camera operator: keeps her head, both hands and the space above her head (reaction pop-ups)
// in frame. When a move would push a hand or her head off screen (a peace sign, a big wave, a dance),
// it pulls back quickly and smoothly, holds the wider shot a moment so it doesn't "breathe", then
// eases back in to your normal shot. It also pans gently if she drifts sideways.
// Scroll/drag the view yourself and that becomes the new home shot. ?cam=fixed turns it off.

import * as THREE from 'three';

const PARTS = ['head', 'leftHand', 'rightHand',
  'leftMiddleDistal', 'rightMiddleDistal', 'leftIndexDistal', 'rightIndexDistal'];   // fingertips: peace signs!
const MARGIN_X = 0.97;        // only react when a hand would really be cut off
const MARGIN_TOP = 0.92;      // room above for 💭 / ❗ pop-ups
const MARGIN_BOTTOM = 1.0;
const TRIGGER = 1.10;         // ignore small moves: zoom only if it needs 10%+ more room (big events)
const SKIRT_DROP = 0.40;      // portrait shot bottom edge: this far below the hips (just under the skirt)
const HEAD_ROOM = 0.22;       // metres above the head that should stay visible
const MAX_PULLBACK = 1.6;     // never more than 1.6x the home distance
const OUT_RATE = 4.0;         // zoom-out speed (per second, exponential)
const IN_RATE = 0.7;          // ease-back speed: slow, so it feels calm
const HOLD_S = 1.6;           // keep the wide shot this long after she's back in frame
const PAN_RATE = 1.6;
const PAN_DEADZONE = 0.08;    // metres of sideways drift ignored

export function initCameraDirector(camera, controls, vrm) {
  if (new URLSearchParams(location.search).get('cam') === 'fixed') return { update() {} };

  const home = { target: controls.target.clone(), dir: new THREE.Vector3(), dist: 1 };
  const setHome = () => {
    home.target.copy(controls.target);
    const off = camera.position.clone().sub(controls.target);
    home.dist = off.length();
    home.dir.copy(off).normalize();
  };
  setHome();

  let dist = home.dist, panX = 0, panZ = 0, holdUntil = 0, manual = false, framed = false;
  const born = performance.now() / 1000;
  const framePortrait = () => {   // head (+pop-up room) down to just below the skirt, face nice and big
    const h = vrm.humanoid?.getRawBoneNode('head'), hp = vrm.humanoid?.getRawBoneNode('hips');
    if (!h || !hp) return;
    const top = h.getWorldPosition(new THREE.Vector3()).y + HEAD_ROOM + 0.05;
    const bottom = hp.getWorldPosition(new THREE.Vector3()).y - SKIRT_DROP;
    const tanV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const tanH = tanV * camera.aspect;
    if (!(tanH > 0) || !Number.isFinite(tanH)) return false;   // window not laid out yet
    const halfH = (top - bottom) / 2;
    const d = Math.max(halfH / tanV, 0.25 / tanH);          // also keep ~0.5 m of width (shoulders + arms at her sides)
    home.target.set(controls.target.x, (top + bottom) / 2, controls.target.z);
    home.dist = d; dist = d;
    const tilt = 0.06;                                       // camera a touch above, looking slightly down
    home.dir.set(0, tilt, 1).normalize();
    if (!home0) home0 = { target: home.target.clone(), dir: home.dir.clone(), dist: d, halfH };   // reset button target
  };
  let home0 = null;   // the first portrait shot, taken with her standing at rest
  // A plain click on her (cheeky click, clicking during thinking) also fires start/end. Only a real
  // drag/scroll that MOVED the camera becomes the new home shot; otherwise a click while she was
  // zoomed out for a move froze that wide shot as "home" (Alex, 2026-10-18).
  const grab = { pos: new THREE.Vector3(), target: new THREE.Vector3(), at: 0 };
  controls.addEventListener('start', () => {
    manual = true; grab.pos.copy(camera.position); grab.target.copy(controls.target); grab.at = performance.now();
  });
  controls.addEventListener('end', () => {
    manual = false;
    const moved = camera.position.distanceTo(grab.pos) > 0.01 || controls.target.distanceTo(grab.target) > 0.01;
    if (!moved) return;                          // just a click: keep the current home shot
    setHome(); dist = home.dist; panX = panZ = 0; framed = true;   // you moved it: that's the new home
  });

  const bones = PARTS.map((n) => vrm.humanoid?.getRawBoneNode(n)).filter(Boolean);
  const head = vrm.humanoid?.getRawBoneNode('head');
  const hips = vrm.humanoid?.getRawBoneNode('hips');
  const v = new THREE.Vector3(), right = new THREE.Vector3(), up = new THREE.Vector3(), fwd = new THREE.Vector3();
  let hipsHome = null;

  let lastNeed = 0;
  return {
    reset() {                      // camera button: back to the default portrait shot
      manual = false; panX = panZ = 0; holdUntil = 0; hipsHome = null;
      if (home0) {     // her at-rest framing; re-measuring mid-move (thinking pose, fight) gave odd shots
        // ...but centred on where she is NOW (she drifts while dancing/walking) and sized for the window
        // as it is NOW (the old fixed shot missed her after a move or a resize: Alex, 2026-10-19)
        home.target.copy(home0.target); home.dir.copy(home0.dir);
        const hp = vrm.humanoid?.getRawBoneNode('hips');
        if (hp) { const w = hp.getWorldPosition(new THREE.Vector3()); home.target.x = w.x; home.target.z = w.z; }
        const tanV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)), tanH = tanV * camera.aspect;
        home.dist = (tanH > 0 && Number.isFinite(tanH)) ? Math.max(home0.halfH / tanV, 0.25 / tanH) : home0.dist;
        dist = home.dist; framed = true;
      } else {
        framed = framePortrait() !== false;
        if (!framed) return;
      }
      controls.target.copy(home.target); camera.position.copy(home.target).addScaledVector(home.dir, dist);
      controls.update();
    },
    rehome() { setHome(); dist = home.dist; panX = panZ = 0; hipsHome = null; framed = true; },   // after a preset shot (?frame=face)
    debug: () => ({ dist, homeDist: home.dist, panX, panZ, lastNeed, manual, target: controls.target.toArray(), cam: camera.position.toArray(), aspect: camera.aspect }),
    update(dt) {
      if (manual && performance.now() - grab.at > 1500 && camera.position.distanceTo(grab.pos) < 0.01
          && controls.target.distanceTo(grab.target) < 0.01) manual = false;   // 'end' got swallowed by a click handler
      if (manual || !bones.length) return;
      const now = performance.now() / 1000;
      if (!framed && now - born > 1.2) framed = framePortrait() !== false;   // after the idle pose has settled
      if (!framed) return;
      const tanV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      const tanH = tanV * camera.aspect;
      if (!(tanH > 0) || !Number.isFinite(tanH)) return;     // hidden/minimized window (0 px wide): skip, don't poison the math
      if (!Number.isFinite(dist) || !Number.isFinite(home.dist)) { framed = false; return; }

      // gentle pan: follow her hips sideways (dance steps, walking in place drift)
      if (hips) {
        hips.getWorldPosition(v);
        if (!hipsHome) hipsHome = v.clone();
        const dx = v.x - hipsHome.x, dz = v.z - hipsHome.z;
        const wantX = Math.abs(dx) > PAN_DEADZONE ? dx : 0, wantZ = Math.abs(dz) > PAN_DEADZONE ? dz : 0;
        const k = 1 - Math.exp(-PAN_RATE * dt);
        panX += (wantX - panX) * k; panZ += (wantZ - panZ) * k;
      }
      const target = home.target.clone().add(new THREE.Vector3(panX, 0, panZ));

      // camera basis for the home angle
      fwd.copy(home.dir).negate();
      right.crossVectors(fwd, camera.up).normalize();
      up.crossVectors(right, fwd).normalize();

      // smallest distance that keeps every tracked point inside the margins
      let need = home.dist;
      const pts = bones.map((b) => b.getWorldPosition(new THREE.Vector3()));
      if (head) pts.push(head.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, HEAD_ROOM, 0)));
      for (const p of pts) {
        const rel = p.sub(target);
        const x = rel.dot(right), y = rel.dot(up), z = rel.dot(home.dir);   // z > 0 = toward the camera
        need = Math.max(need, z + Math.abs(x) / (MARGIN_X * tanH));
        need = Math.max(need, z + (y > 0 ? y / (MARGIN_TOP * tanV) : -y / (MARGIN_BOTTOM * tanV)));
      }
      need = Math.min(need, home.dist * MAX_PULLBACK); lastNeed = need;

      if (need > Math.max(dist + 0.01, home.dist * TRIGGER) || (dist > home.dist * 1.01 && need > dist + 0.01)) {                       // something is leaving the frame: pull back now
        dist += (need - dist) * (1 - Math.exp(-OUT_RATE * dt));
        holdUntil = now + HOLD_S;
      } else if (now > holdUntil) {                   // all clear for a moment: drift back in, calmly
        dist += (need - dist) * (1 - Math.exp(-IN_RATE * dt));
      }

      controls.target.copy(target);
      camera.position.copy(target).addScaledVector(home.dir, dist);
    },
  };
}
