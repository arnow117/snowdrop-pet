import * as THREE from 'three';
import { createPet } from '../../pet/index.js';
import { createWorld } from '../index.js';
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(28, 1, 0.1, 35);
camera.position.set(0, 1.75, 6.25); camera.lookAt(0, 1.14, 0.5);
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(720, 720); renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.NoToneMapping;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.style.margin = '0'; document.body.appendChild(renderer.domElement);
const pet = createPet({quality:'high'}); scene.add(pet.root); pet.root.position.set(0,0,0.62);
pet.update({time:0, hug:1}, 0.016);
const world = createWorld({scene, renderer, quality:'high'});
world.ball.position.set(0, 0.665, 1.28);
world.update({time:1,chime:0.2},0.016);
window.captureDirect = () => {renderer.render(scene,camera); return {...renderer.info.render};};
window.captureLens = () => {world.render(camera,pet.root.position); return {...renderer.info.render};};
window.resizeCheck = () => {renderer.setSize(480,480); world.render(camera,pet.root.position); return [renderer.domElement.width, renderer.domElement.height];};
window.ready = true;
window.benchmark = mode => {
  const gl = renderer.getContext();
  const draw = mode === 'lens' ? window.captureLens : window.captureDirect;
  draw(); gl.finish();
  const start = performance.now();
  for (let i = 0; i < 3; i++) { draw(); gl.finish(); }
  return (performance.now() - start) / 3;
};
window.lowCheck = () => {
  const lowScene = new THREE.Scene();
  const lowWorld = createWorld({scene:lowScene, renderer, quality:'low'});
  lowWorld.render(camera, new THREE.Vector3());
  return {...renderer.info.render};
};
window.roamCheck = () => {
  camera.position.set(1.5, 1.75, 7.8); camera.lookAt(0, 1.14, 0.5);
  world.render(camera, pet.root.position);
};
