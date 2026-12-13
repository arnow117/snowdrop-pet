import * as THREE from 'three';
import { createPet as createCurrent } from '../index.js';
import { createPet as createBaseline } from './baseline.js';
import { createWorld } from '../../world/index.js';
const scene = new THREE.Scene();
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(720, 720);
renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.style.margin = '0';
document.body.appendChild(renderer.domElement);
const camera = new THREE.PerspectiveCamera(28, 1, 0.1, 35);
camera.position.set(0, 1.75, 6.25);
camera.lookAt(0, 1.14, 0.5);
window.ready = false;
THREE.DefaultLoadingManager.onLoad = () => { window.ready = true; };
const world = createWorld({ scene, quality: 'high', renderer });
const baseline = createBaseline({ quality: 'high' });
const current = createCurrent({ quality: 'high' });
scene.add(baseline.root, current.root);
window.draw = (variant, pose) => {
  const selected = variant === 'baseline' ? baseline : current;
  baseline.root.visible = variant === 'baseline';
  current.root.visible = variant === 'current';
  if (pose.sleep) selected.root.position.set(-1.14, 0.24, -0.52);
  else selected.root.position.set(0, 0, 0.62);
  selected.root.rotation.y = pose.rootYaw || 0;
  selected.update(pose, 1 / 60);
  world.ball.visible = !!pose.hug || !!pose.reach;
  selected.grip.getWorldPosition(world.ball.position);
  world.update({ time: pose.time || 0, chime: 0 }, 1 / 60);
  world.render(camera, selected.root.position);
};
window.draw('baseline', { hug: 1 });

window.benchmark = variant => {
  const gl = renderer.getContext();
  window.draw(variant, { hug: 1 });
  gl.finish();
  const start = performance.now();
  for (let i = 0; i < 3; i++) { window.draw(variant, { hug: 1, time: i / 60 }); gl.finish(); }
  return (performance.now() - start) / 3;
};
