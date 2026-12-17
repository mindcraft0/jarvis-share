// Mixamo FBX -> VRM humanoid retargeting.
// Written for Jarvis Avatar (own code). Approach follows the public, MIT-licensed
// three-vrm example "loadMixamoAnimation" (pixiv/three-vrm): map Mixamo bone names to
// VRM humanoid bones, convert rest-pose rotations, scale hip motion to the model's height.
import * as THREE from 'three';
import { FBXLoader } from 'three/examples/jsm/loaders/FBXLoader.js';

export const MIXAMO_TO_VRM = {
  mixamorigHips: 'hips', mixamorigSpine: 'spine', mixamorigSpine1: 'chest', mixamorigSpine2: 'upperChest',
  mixamorigNeck: 'neck', mixamorigHead: 'head',
  mixamorigLeftShoulder: 'leftShoulder', mixamorigLeftArm: 'leftUpperArm', mixamorigLeftForeArm: 'leftLowerArm', mixamorigLeftHand: 'leftHand',
  mixamorigRightShoulder: 'rightShoulder', mixamorigRightArm: 'rightUpperArm', mixamorigRightForeArm: 'rightLowerArm', mixamorigRightHand: 'rightHand',
  mixamorigLeftUpLeg: 'leftUpperLeg', mixamorigLeftLeg: 'leftLowerLeg', mixamorigLeftFoot: 'leftFoot', mixamorigLeftToeBase: 'leftToes',
  mixamorigRightUpLeg: 'rightUpperLeg', mixamorigRightLeg: 'rightLowerLeg', mixamorigRightFoot: 'rightFoot', mixamorigRightToeBase: 'rightToes',
};
// fingers: mixamorig{Left|Right}Hand{Thumb|Index|Middle|Ring|Pinky}{1..3}
const FINGER = { Thumb: ['ThumbMetacarpal', 'ThumbProximal', 'ThumbDistal'], Index: ['IndexProximal', 'IndexIntermediate', 'IndexDistal'],
  Middle: ['MiddleProximal', 'MiddleIntermediate', 'MiddleDistal'], Ring: ['RingProximal', 'RingIntermediate', 'RingDistal'],
  Little: ['LittleProximal', 'LittleIntermediate', 'LittleDistal'] };
for (const side of ['Left', 'Right']) for (const [mx, vr] of Object.entries({ Thumb: 'Thumb', Index: 'Index', Middle: 'Middle', Ring: 'Ring', Pinky: 'Little' }))
  for (let i = 1; i <= 3; i++) MIXAMO_TO_VRM[`mixamorig${side}Hand${mx}${i}`] = side.toLowerCase() + FINGER[vr][i - 1];

const loader = new FBXLoader();
const cache = new Map();

export async function loadMixamoClip(url, vrm, name = url) {
  let asset = cache.get(url);
  if (!asset) {
    const res = await fetch(url);
    if (!res.ok || (res.headers.get('content-type') || '').includes('text/html')) throw new Error(`animation not found: ${url}`);
    asset = loader.parse(await res.arrayBuffer(), ''); cache.set(url, asset);
  }
  const src = THREE.AnimationClip.findByName(asset.animations, 'mixamo.com') || asset.animations[0];
  if (!src) throw new Error('no animation in ' + url);

  const tracks = [];
  const restInv = new THREE.Quaternion(), parentRest = new THREE.Quaternion(), q = new THREE.Quaternion();
  const mxHips = asset.getObjectByName('mixamorigHips');
  const vrmHipsY = vrm.humanoid.getNormalizedBoneNode('hips').getWorldPosition(new THREE.Vector3()).y;
  const vrmFloorY = vrm.scene.getWorldPosition(new THREE.Vector3()).y;
  const hipsScale = Math.abs(vrmHipsY - vrmFloorY) / Math.abs(mxHips.position.y || 1);
  const v0 = vrm.meta?.metaVersion === '0';

  for (const track of src.tracks) {
    const [mxName, prop] = track.name.split('.');
    const vrmBone = MIXAMO_TO_VRM[mxName];
    const node = vrmBone && vrm.humanoid.getNormalizedBoneNode(vrmBone);
    const mxNode = asset.getObjectByName(mxName);
    if (!node || !mxNode) continue;
    mxNode.getWorldQuaternion(restInv).invert();
    mxNode.parent.getWorldQuaternion(parentRest);

    if (track instanceof THREE.QuaternionKeyframeTrack) {
      const v = track.values.slice();
      for (let i = 0; i < v.length; i += 4) {
        q.fromArray(v, i).premultiply(parentRest).multiply(restInv).toArray(v, i);
        if (v0) { v[i] = -v[i]; v[i + 2] = -v[i + 2]; }   // VRM 0.x faces the other way
      }
      tracks.push(new THREE.QuaternionKeyframeTrack(`${node.name}.${prop}`, track.times, v));
    } else if (track instanceof THREE.VectorKeyframeTrack && vrmBone === 'hips' && prop === 'position') {
      const v = track.values.map((x, i) => (v0 && i % 3 !== 1 ? -x : x) * hipsScale);
      tracks.push(new THREE.VectorKeyframeTrack(`${node.name}.${prop}`, track.times, v));
    }
  }
  return new THREE.AnimationClip(name, src.duration, tracks);
}
