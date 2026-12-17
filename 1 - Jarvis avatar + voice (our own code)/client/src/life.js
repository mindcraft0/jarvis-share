// "Alive" layer: blinking, breathing, small eye movements, gentle look at the camera.
// Runs AFTER the animation mixer each frame so it adds on top of any clip.
import * as THREE from 'three';

export class Life {
  constructor(vrm, camera) {
    this.vrm = vrm; this.camera = camera; this.t = 0;
    this.nextBlink = 1.5; this.blinkT = -1;
    this.target = new THREE.Object3D(); camera.add(this.target);
    this.gaze = new THREE.Vector2(); this.gazeGoal = new THREE.Vector2(); this.nextSaccade = 0.8;
    if (vrm.lookAt) vrm.lookAt.target = this.target;
    this.chest = vrm.humanoid.getNormalizedBoneNode('upperChest') || vrm.humanoid.getNormalizedBoneNode('chest');
    this.enabled = { blink: true, breathe: true, look: true };
  }
  update(dt) {
    this.t += dt;
    const em = this.vrm.expressionManager;
    // blink: quick close/open every 2-6 s, sometimes a double blink
    if (this.enabled.blink && em) {
      if (this.blinkT < 0 && this.t > this.nextBlink) this.blinkT = 0;
      if (this.blinkT >= 0) {
        this.blinkT += dt;
        const d = 0.16, x = this.blinkT / d;
        em.setValue('blink', (x < 0.5 ? x * 2 : Math.max(0, 2 - x * 2)) * (this.face ? this.face.blinkScale : 1));
        if (x >= 1) { this.blinkT = -1; this.nextBlink = this.t + (Math.random() < 0.15 ? 0.25 : 2 + Math.random() * 4); }
      }
    }
    // breathing: tiny chest rise, about 15 breaths/min
    if (this.enabled.breathe && this.chest) this.chest.rotation.x += Math.sin(this.t * 1.6) * 0.012;
    // eyes: small saccades around the camera
    if (this.enabled.look) {
      if (this.t > this.nextSaccade) {
        this.gazeGoal.set((Math.random() - 0.5) * 0.25, (Math.random() - 0.5) * 0.12);
        if (Math.random() < 0.5) this.gazeGoal.set(0, 0);
        this.nextSaccade = this.t + 0.6 + Math.random() * 2.5;
      }
      this.gaze.lerp(this.gazeGoal, Math.min(1, dt * 12));
      this.target.position.set(this.gaze.x, this.gaze.y, 0);
    }
  }
}
