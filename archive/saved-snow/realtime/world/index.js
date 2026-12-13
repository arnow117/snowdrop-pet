import * as THREE from 'three';
import { createLens } from './lens.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import outsideLeft from './outside-left.png';
import outsideRight from './outside-right.png';

// All room dimensions are in metres; the front of the room is open to the camera.
export function createWorld({ scene, quality = 'high', renderer }) {
  const high = quality !== 'low';
  const mat = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.8, ...extra });
  const ivory = mat(0xf1eeea);
  const trim = mat(0xf8f6ef, { roughness: 0.65 });
  const wood = mat(0xc9995f);
  const linen = mat(0xe8dfd2);
  const darkLinen = mat(0xd3c8b9);
  const gold = mat(0xb68740, { metalness: 0.65, roughness: 0.32 });

  function canvasTexture(draw, repeatX = 1, repeatY = 1) {
    const canvas = document.createElement('canvas');
    canvas.width = 512;
    canvas.height = 512;
    draw(canvas.getContext('2d'), canvas.width, canvas.height);
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(repeatX, repeatY);
    texture.anisotropy = high ? 8 : 2;
    return texture;
  }
  // Seeded grain keeps the finish stable from frame to frame.
  let seed = 1729;
  function random() {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  const floorMap = canvasTexture((ctx, w, h) => {
    ctx.fillStyle = '#ded0bb'; ctx.fillRect(0, 0, w, h);
    for (let x = 0; x < w; x += 128) {
      ctx.fillStyle = `rgba(126,88,52,${0.035 + random() * 0.025})`;
      ctx.fillRect(x, 0, 127, h);
      ctx.fillStyle = 'rgba(114,82,56,.18)'; ctx.fillRect(x, 0, 1, h);
      for (let i = 0; i < 90; i++) {
        ctx.strokeStyle = `rgba(114,81,54,${random() * 0.045})`;
        ctx.beginPath(); const gx = x + random() * 127;
        ctx.moveTo(gx, 0); ctx.bezierCurveTo(gx + random() * 5, 150, gx - random() * 5, 340, gx + random() * 4, h); ctx.stroke();
      }
    }
  }, 3, 3);
  const fabricMap = canvasTexture((ctx, w, h) => {
    ctx.fillStyle = '#f0e9dc'; ctx.fillRect(0, 0, w, h);
    for (let i = 0; i < 12000; i++) {
      const shade = Math.floor(130 + random() * 80);
      ctx.fillStyle = `rgba(${shade},${shade - 6},${shade - 14},${0.03 + random() * 0.07})`;
      ctx.fillRect(random() * w, random() * h, 1 + random() * 2, 1);
    }
  }, 2, 2);
  linen.map = fabricMap; darkLinen.map = fabricMap;
  const floorMat = mat(0xffffff, { map: floorMap, roughness: 0.87 });
  const loader = new THREE.TextureLoader();
  const boxGeometry = new THREE.BoxGeometry(1, 1, 1);
  const sphereGeometry = new THREE.SphereGeometry(1, high ? 32 : 20, high ? 20 : 12);
  function box(parent, material, x, y, z, sx, sy, sz, cast = true) {
    const mesh = new THREE.Mesh(boxGeometry, material);
    mesh.position.set(x, y, z); mesh.scale.set(sx, sy, sz);
    mesh.castShadow = cast; mesh.receiveShadow = true; parent.add(mesh); return mesh;
  }
  function ellipsoid(parent, material, x, y, z, sx, sy, sz) {
    const mesh = new THREE.Mesh(sphereGeometry, material);
    mesh.position.set(x, y, z); mesh.scale.set(sx, sy, sz);
    mesh.castShadow = true; mesh.receiveShadow = true; parent.add(mesh); return mesh;
  }
  function cylinderBetween(parent, a, b, radius, material, segments = 8) {
    const start = new THREE.Vector3(...a), end = new THREE.Vector3(...b);
    const delta = end.clone().sub(start);
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, delta.length(), segments), material);
    mesh.position.copy(start).add(end).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), delta.normalize());
    mesh.castShadow = true; parent.add(mesh); return mesh;
  }
  function ring(parent, material, radius, tube, x, y, z, sx = 1, sz = 1) {
    const mesh = new THREE.Mesh(new THREE.TorusGeometry(radius, tube, 10, high ? 64 : 40), material);
    mesh.rotation.x = Math.PI / 2; mesh.position.set(x, y, z); mesh.scale.set(sx, sz, 1);
    mesh.castShadow = true; mesh.receiveShadow = true; parent.add(mesh); return mesh;
  }

  scene.add(new THREE.HemisphereLight(0xe4efff, 0xc7c8cc, 1.7));
  const sun = new THREE.DirectionalLight(0xffe1ad, 1.15);
  sun.position.set(-3.5, 6.5, 4.5); sun.target.position.set(0, 0, -0.5);
  sun.castShadow = true; sun.shadow.mapSize.set(high ? 1024 : 512, high ? 1024 : 512);
  Object.assign(sun.shadow.camera, { left: -4.5, right: 4.5, top: 5, bottom: -5, near: 0.5, far: 18 });
  sun.shadow.bias = -0.00025; sun.shadow.normalBias = 0.025; sun.shadow.radius = 3;
  scene.add(sun, sun.target);
  // A shadowless warm fill softens the edge contrast without flattening the key light.
  const warmFill = new THREE.DirectionalLight(0xffe5c3, 0.85);
  warmFill.position.copy(sun.position); scene.add(warmFill);
  const rim = new THREE.DirectionalLight(0xc8e8ff, 0.65);
  rim.position.set(1.5, 3.8, -4); scene.add(rim);

  // Actual floor and four-sided window opening: nothing is painted across the room.
  box(scene, floorMat, 0, -0.08, 1, 4.1, 0.16, 8.5, false);
  const backZ = -2.45;
  const windowLeft = -0.72, windowRight = 0.67, windowBottom = 1.38, windowTop = 2.52;
  box(scene, ivory, -1.385, 1.8, backZ, 1.33, 3.6, 0.12, false);
  box(scene, ivory, 1.36, 1.8, backZ, 1.38, 3.6, 0.12, false);
  box(scene, ivory, -0.025, 0.69, backZ, 1.39, 1.38, 0.12, false);
  box(scene, ivory, -0.025, 3.06, backZ, 1.39, 1.08, 0.12, false);
  box(scene, ivory, -2.11, 1.8, 1.0, 0.12, 3.6, 7, false);
  box(scene, ivory, 2.11, 1.8, 1.0, 0.12, 3.6, 7, false);
  box(scene, trim, 0, 0.08, -2.36, 4.08, 0.16, 0.045, false);
  for (const x of [-2.01, 2.01]) box(scene, trim, x, 0.08, 1.0, 0.045, 0.16, 6.8, false);
  // Narrow corner mouldings cover joins from oblique roaming views.
  for (const x of [-2.035, 2.035]) box(scene, ivory, x, 1.8, -2.375, 0.055, 3.6, 0.07, false);
  const frameZ = -2.34;
  for (const x of [windowLeft, windowRight]) box(scene, trim, x, 1.95, frameZ, 0.075, 1.24, 0.12, false);
  for (const y of [windowBottom, windowTop]) box(scene, trim, -0.025, y, frameZ, 1.52, 0.075, 0.12, false);
  box(scene, trim, -0.025, 1.95, frameZ, 0.055, 1.14, 0.1, false);
  box(scene, trim, -0.025, 1.95, frameZ, 1.39, 0.055, 0.1, false);
  box(scene, trim, -0.025, 1.36, -2.29, 1.57, 0.055, 0.15, false);

  // A sampled distant canopy sits beyond the window, with dimensional leaves closer to the room.
  for (const [url, x] of [[outsideLeft, -0.41], [outsideRight, 0.36]]) {
    const map = loader.load(url); map.colorSpace = THREE.SRGBColorSpace;
    map.repeat.x = 0.65; map.offset.x = 0.175;
    const view = new THREE.Mesh(new THREE.PlaneGeometry(0.82, 1.52), new THREE.MeshBasicMaterial({ map }));
    view.position.set(x, 1.95, -2.95); scene.add(view);
  }
  const leafMaterials = [mat(0x9cbd58), mat(0xc2d976), mat(0x86ac56)];
  const leafGeometry = new THREE.SphereGeometry(1, 10, 7);
  const foliage = new THREE.InstancedMesh(leafGeometry, leafMaterials[0], high ? 48 : 24);
  const dummy = new THREE.Object3D();
  for (let i = 0; i < foliage.count; i++) {
    const side = i % 2 ? 1 : -1;
    dummy.position.set(side * (0.57 + random() * 0.22), 1.6 + random() * 1.12, -2.66 - random() * 0.2);
    dummy.scale.set(0.035 + random() * 0.035, 0.06 + random() * 0.05, 0.016);
    dummy.rotation.set(random(), random(), random() * 3); dummy.updateMatrix();
    foliage.setMatrixAt(i, dummy.matrix);
    foliage.setColorAt(i, new THREE.Color([0x98b858, 0xb4cf71, 0x7fa253][i % 3]));
  }
  scene.add(foliage);

  // Gentle wall illumination and cool corner occlusion, independent of the window geometry.
  const wallMap = canvasTexture((ctx, w, h) => {
    ctx.clearRect(0, 0, w, h);
    let g = ctx.createRadialGradient(w * 0.7, h * 0.58, 5, w * 0.7, h * 0.58, w * 0.65);
    g.addColorStop(0, 'rgba(255,228,164,.33)'); g.addColorStop(1, 'rgba(255,228,164,0)');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    g = ctx.createLinearGradient(0, 0, w * 0.25, 0);
    g.addColorStop(0, 'rgba(78,104,135,.27)'); g.addColorStop(1, 'rgba(78,104,135,0)');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    // A pair of soft-edged shafts, tilted by the incoming sun through the window.
    ctx.save(); ctx.translate(w * 0.72, h * 0.68); ctx.rotate(-0.4);
    const shaft = ctx.createLinearGradient(-110, 0, 110, 0);
    shaft.addColorStop(0, 'rgba(255,234,171,0)');
    shaft.addColorStop(0.12, 'rgba(255,234,171,.36)');
    shaft.addColorStop(0.44, 'rgba(255,234,171,.3)');
    shaft.addColorStop(0.47, 'rgba(255,234,171,.05)');
    shaft.addColorStop(0.53, 'rgba(255,234,171,.05)');
    shaft.addColorStop(0.56, 'rgba(255,234,171,.3)');
    shaft.addColorStop(0.88, 'rgba(255,234,171,.36)');
    shaft.addColorStop(1, 'rgba(255,234,171,0)');
    ctx.fillStyle = shaft; ctx.fillRect(-110, -250, 220, 500); ctx.restore();
    for (let i = 0; i < 15; i++) {
      const x = w * (0.55 + random() * 0.35), y = h * (0.32 + random() * 0.5);
      const r = 9 + random() * 19;
      const fleck = ctx.createRadialGradient(x, y, 1, x, y, r);
      fleck.addColorStop(0, 'rgba(104,126,98,.12)'); fleck.addColorStop(1, 'rgba(104,126,98,0)');
      ctx.fillStyle = fleck; ctx.beginPath(); ctx.ellipse(x, y, r, r * 1.5, 0.5, 0, Math.PI * 2); ctx.fill();
    }
  });
  const wallGlow = new THREE.Mesh(new THREE.PlaneGeometry(4.08, 3.6), new THREE.MeshBasicMaterial({map: wallMap, transparent: true, depthWrite: false}));
  wallGlow.position.set(0, 1.8, -2.378); scene.add(wallGlow);

  // Feathered sunlight and foliage shadows sit on the receiving floor.
  const sunlightMap = canvasTexture((ctx, w, h) => {
    ctx.clearRect(0, 0, w, h);
    const glow = ctx.createRadialGradient(w * 0.5, h * 0.5, 25, w * 0.5, h * 0.5, w * 0.55);
    glow.addColorStop(0, 'rgba(255,230,165,.4)');
    glow.addColorStop(0.7, 'rgba(255,236,181,.14)');
    glow.addColorStop(1, 'rgba(255,236,181,0)');
    ctx.fillStyle = glow; ctx.fillRect(0, 0, w, h);
    ctx.save(); ctx.translate(w * 0.54, h * 0.48); ctx.rotate(-0.2);
    const rays = ctx.createLinearGradient(-150, 0, 150, 0);
    rays.addColorStop(0, 'rgba(255,235,181,0)'); rays.addColorStop(0.12, 'rgba(255,235,181,.27)');
    rays.addColorStop(0.45, 'rgba(255,235,181,.27)'); rays.addColorStop(0.48, 'rgba(255,235,181,0)');
    rays.addColorStop(0.52, 'rgba(255,235,181,0)'); rays.addColorStop(0.55, 'rgba(255,235,181,.27)');
    rays.addColorStop(0.88, 'rgba(255,235,181,.27)'); rays.addColorStop(1, 'rgba(255,235,181,0)');
    ctx.fillStyle = rays; ctx.fillRect(-150, -260, 300, 520); ctx.restore();
    for (let i = 0; i < 24; i++) {
      const x = w * (0.2 + random() * 0.6), y = h * (0.15 + random() * 0.7);
      const r = 12 + random() * 20;
      const shade = ctx.createRadialGradient(x, y, 0, x, y, r);
      shade.addColorStop(0, 'rgba(104,124,111,.09)'); shade.addColorStop(1, 'rgba(104,124,111,0)');
      ctx.fillStyle = shade; ctx.beginPath(); ctx.ellipse(x, y, r, r * 1.8, 0.5, 0, Math.PI * 2); ctx.fill();
    }
    ctx.globalCompositeOperation = 'destination-in';
    const fade = ctx.createRadialGradient(w / 2, h / 2, w * 0.22, w / 2, h / 2, w * 0.5);
    fade.addColorStop(0, 'rgba(0,0,0,1)'); fade.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = fade; ctx.fillRect(0, 0, w, h);
    ctx.globalCompositeOperation = 'source-over';
  });
  const sunlight = new THREE.Mesh(new THREE.PlaneGeometry(2.8, 3.4), new THREE.MeshBasicMaterial({map: sunlightMap, transparent: true, depthWrite: false}));
  sunlight.rotation.x = -Math.PI / 2; sunlight.rotation.z = -0.3; sunlight.position.set(0.55, 0.004, -0.2); scene.add(sunlight);

  // Fine, soft contact shading reinforces where the stationary furniture meets the floor.
  const contactMap = canvasTexture((ctx, w, h) => {
    ctx.clearRect(0, 0, w, h);
    const shade = ctx.createRadialGradient(w / 2, h / 2, w * 0.13, w / 2, h / 2, w * 0.5);
    shade.addColorStop(0, 'rgba(75,70,65,.24)');
    shade.addColorStop(0.55, 'rgba(75,70,65,.13)');
    shade.addColorStop(1, 'rgba(75,70,65,0)');
    ctx.fillStyle = shade; ctx.fillRect(0, 0, w, h);
  });
  const contactMaterial = new THREE.MeshBasicMaterial({map: contactMap, transparent: true, depthWrite: false});
  function contact(x, z, width, depth) {
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(width, depth), contactMaterial);
    shadow.rotation.x = -Math.PI / 2; shadow.position.set(x, 0.007, z); scene.add(shadow);
  }
  contact(-1.14, -0.72, 1.9, 1.75);
  contact(-1.47, -1.83, 1.0, 0.85);
  contact(1.42, -1.74, 1.2, 0.9);

  // Soft nest: a padded floor and an uneven, low front bolster that remains enterable.
  const bed = new THREE.Group(); bed.position.set(-1.14, 0, -0.72); scene.add(bed);
  ellipsoid(bed, darkLinen, 0, 0.13, 0, 0.81, 0.13, 0.73);
  ellipsoid(bed, linen, 0, 0.22, 0, 0.66, 0.095, 0.58);
  const bedVertices = [], bedUvs = [], bedIndices = [];
  const around = high ? 96 : 56, across = 12;
  for (let i = 0; i <= around; i++) {
    const t = i / around * Math.PI * 2;
    const front = Math.max(0, Math.cos(t));
    const centerY = 0.31 - 0.09 * front;
    const tubeY = 0.22 - 0.09 * front;
    for (let j = 0; j <= across; j++) {
      const a = j / across * Math.PI * 2;
      bedVertices.push(Math.sin(t) * (0.66 + 0.15 * Math.cos(a)), centerY + tubeY * Math.sin(a), Math.cos(t) * (0.58 + 0.15 * Math.cos(a)));
      bedUvs.push(i / around, j / across);
      if (i < around && j < across) {
        const k = i * (across + 1) + j;
        bedIndices.push(k, k + across + 1, k + 1, k + 1, k + across + 1, k + across + 2);
      }
    }
  }
  const bolsterGeometry = new THREE.BufferGeometry();
  bolsterGeometry.setAttribute('position', new THREE.Float32BufferAttribute(bedVertices, 3));
  bolsterGeometry.setAttribute('uv', new THREE.Float32BufferAttribute(bedUvs, 2));
  bolsterGeometry.setIndex(bedIndices); bolsterGeometry.computeVertexNormals();
  const bolster = new THREE.Mesh(bolsterGeometry, linen); bolster.castShadow = bolster.receiveShadow = true; bed.add(bolster);
  ring(bed, darkLinen, 1, 0.009, 0, 0.12, 0, 0.78, 0.69);
  ring(bed, darkLinen, 1, 0.008, 0, 0.235, 0, 0.55, 0.47);
  for (let i = 0; i < 12; i++) {
    const a = i * Math.PI * 2 / 12;
    const stitch = ellipsoid(bed, darkLinen, Math.sin(a) * 0.68, 0.405 - Math.max(0, Math.cos(a)) * 0.12, Math.cos(a) * 0.6, 0.012, 0.004, 0.045);
    stitch.rotation.y = a;
  }

  // Consolidate static pieces that share a material while retaining their real volume.
  function mergeStatic(group) {
    const byMaterial = new Map();
    for (const child of [...group.children]) {
      if (!child.isMesh) continue;
      child.updateMatrix();
      const geometry = child.geometry.clone().applyMatrix4(child.matrix);
      if (!byMaterial.has(child.material)) byMaterial.set(child.material, []);
      byMaterial.get(child.material).push(geometry);
      group.remove(child);
    }
    for (const [material, geometries] of byMaterial) {
      const merged = mergeGeometries(geometries);
      const mesh = new THREE.Mesh(merged, material);
      mesh.castShadow = true; mesh.receiveShadow = true; group.add(mesh);
      for (const geometry of geometries) geometry.dispose();
    }
  }

  // Rear basket, woven from horizontal and vertical wicker strands.
  const basket = new THREE.Group(); basket.position.set(-1.47, 0, -1.83); scene.add(basket);
  const wicker = mat(0xb28a5b); const wickerLight = mat(0xd0aa77);
  const basketBody = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.32, 0.42, 32, 1, true), wicker);
  basketBody.position.y = 0.27; basketBody.scale.z = 0.75; basketBody.castShadow = true; basket.add(basketBody);
  for (let i = 0; i < 12; i++) ring(basket, i % 2 ? wickerLight : wicker, 0.33 + i * 0.0075, 0.012, 0, 0.075 + i * 0.035, 0, 1, 0.75);
  for (let i = 0; i < 32; i++) {
    const a = i * Math.PI * 2 / 32;
    cylinderBetween(basket, [Math.sin(a) * 0.33, 0.07, Math.cos(a) * 0.25], [Math.sin(a) * 0.42, 0.48, Math.cos(a) * 0.315], 0.009, wickerLight, 6);
  }
  ring(basket, wickerLight, 0.42, 0.025, 0, 0.49, 0, 1, 0.75);
  ellipsoid(basket, linen, -0.13, 0.47, -0.02, 0.25, 0.12, 0.21).rotation.z = 0.22;
  ellipsoid(basket, darkLinen, 0.15, 0.49, 0.02, 0.24, 0.13, 0.21).rotation.z = -0.2;
  for (const x of [-0.32, 0.32]) {
    const handle = new THREE.Mesh(new THREE.TorusGeometry(0.12, 0.018, 8, 24, Math.PI), wickerLight);
    handle.position.set(x, 0.47, 0); handle.castShadow = true; basket.add(handle);
  }
  mergeStatic(basket);
  // Plump, squared cushions stack from the floor, each touching the one below.
  const cushionGeometry = new THREE.SphereGeometry(1, 32, 20);
  const points = cushionGeometry.attributes.position;
  for (let i = 0; i < points.count; i++) {
    const x = points.getX(i), y = points.getY(i), z = points.getZ(i);
    const squarify = value => Math.sign(value) * Math.pow(Math.abs(value), 0.7);
    points.setXYZ(i, squarify(x), y, squarify(z));
  }
  cushionGeometry.computeVertexNormals();
  function cushion(x, y, z, width, depth, material, rotation) {
    const group = new THREE.Group();
    group.position.set(x, y, z); group.rotation.y = rotation;
    const cushionMesh = new THREE.Mesh(cushionGeometry, material);
    cushionMesh.scale.set(width, 0.13, depth);
    cushionMesh.castShadow = cushionMesh.receiveShadow = true; group.add(cushionMesh);
    const perimeter = [];
    for (let i = 0; i <= 64; i++) {
      const a = i * Math.PI * 2 / 64;
      const x = Math.sign(Math.cos(a)) * Math.pow(Math.abs(Math.cos(a)), 0.7) * width * 0.96;
      const z = Math.sign(Math.sin(a)) * Math.pow(Math.abs(Math.sin(a)), 0.7) * depth * 0.96;
      perimeter.push(new THREE.Vector3(x, 0, z));
    }
    const piping = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(perimeter), 64, 0.006, 5), darkLinen);
    group.add(piping); scene.add(group);
  }
  cushion(-1.51, 0.13, -1.5, 0.40, 0.29, linen, 0.03);
  cushion(-1.57, 0.39, -1.51, 0.38, 0.28, darkLinen, -0.05);
  cushion(-1.48, 0.65, -1.52, 0.37, 0.27, linen, 0.05);

  // Bookshelf and individual small volumes.
  box(scene, trim, -1.53, 1.61, -2.22, 0.91, 0.07, 0.29, false);
  box(scene, trim, -1.86, 1.49, -2.25, 0.08, 0.2, 0.20, false);
  box(scene, trim, -1.2, 1.49, -2.25, 0.08, 0.2, 0.20);
  const bookColors = [0xd4745a, 0xdbb65d, 0x8dad95, 0x7194ac, 0xcf968f, 0xe0bc70, 0x829a81];
  for (let i = 0; i < 12; i++) {
    const height = 0.21 + (i % 4) * 0.026;
    box(scene, mat(bookColors[i % bookColors.length]), -1.92 + i * 0.067, 1.645 + height / 2, -2.2, 0.055, height, 0.15, false);
  }

  // Low side table, shallow bowl and pot with individual leaves.
  box(scene, wood, 1.42, 0.3, -1.74, 0.95, 0.08, 0.64);
  for (const x of [1.08, 1.76]) for (const z of [-1.96, -1.52]) box(scene, wood, x, 0.15, z, 0.075, 0.3, 0.075);
  const bowlMat = mat(0xe9bd8d, { roughness: 0.6 });
  ellipsoid(scene, bowlMat, 1.22, 0.36, -1.72, 0.34, 0.12, 0.25);
  ellipsoid(scene, mat(0x9c6b50), 1.22, 0.435, -1.72, 0.28, 0.035, 0.19);
  const treatColors = [0xe8a83b, 0xdb765d, 0x9bb35f, 0xf2d887, 0x9a7b65];
  for (let i = 0; i < 24; i++) {
    const a = random() * Math.PI * 2, r = Math.sqrt(random());
    ellipsoid(scene, mat(treatColors[i % treatColors.length]), 1.22 + Math.cos(a) * r * 0.23, 0.445 + random() * 0.045, -1.72 + Math.sin(a) * r * 0.15, 0.035, 0.03, 0.035);
  }
  box(scene, trim, 1.7, 0.49, -1.73, 0.27, 0.31, 0.25);
  const plantGreen = [mat(0x6d9d42), mat(0x8dbd4f), mat(0xadc95b)];
  for (let i = 0; i < 9; i++) {
    const a = i * 2.4, h = 0.19 + (i % 5) * 0.075;
    const x = 1.7 + Math.sin(a) * 0.17, z = -1.73 + Math.cos(a) * 0.13;
    cylinderBetween(scene, [1.7, 0.63, -1.73], [x, 0.63 + h, z], 0.008, plantGreen[0], 6);
    const leaf = ellipsoid(scene, plantGreen[i % 3], x, 0.63 + h, z, 0.105, 0.025, 0.047);
    leaf.rotation.y = -a; leaf.rotation.z = (i % 2 ? 1 : -1) * 0.35;
    if (i < 7) {
      const secondary = ellipsoid(scene, plantGreen[(i + 1) % 3],
        1.7 + Math.sin(a + 0.7) * 0.13, 0.63 + h * 0.56, -1.73 + Math.cos(a + 0.7) * 0.10,
        0.08, 0.018, 0.037);
      secondary.rotation.y = -a - 0.7;
      secondary.rotation.z = i % 2 ? 0.3 : -0.3;
    }
  }

  // Shiny rainbow ball is a true sphere; its tilted bands follow the spherical surface.
  const ballCanvas = document.createElement('canvas'); ballCanvas.width = 512; ballCanvas.height = 256;
  const ballContext = ballCanvas.getContext('2d');
  const colors = ['#f14d83', '#f57738', '#f2cc42', '#83bb42', '#4099cf', '#9c71c9', '#f14d83'];
  for (let i = 0; i < colors.length; i++) {
    ballContext.fillStyle = colors[i]; ballContext.fillRect(0, i * 256 / colors.length, 512, 256 / colors.length + 1);
  }
  const ballMap = new THREE.CanvasTexture(ballCanvas); ballMap.colorSpace = THREE.SRGBColorSpace;
  const ball = new THREE.Group();
  const ballMesh = new THREE.Mesh(new THREE.SphereGeometry(0.218, high ? 48 : 28, high ? 32 : 20), mat(0xffffff, { map: ballMap, roughness: 0.24, metalness: 0.02 }));
  ballMesh.rotation.z = 0.75; ballMesh.castShadow = true; ballMesh.receiveShadow = true; ball.add(ballMesh); scene.add(ball);
  ball.position.set(0.75, 0.218, 0.4);
  const marbleMaterial = new THREE.MeshPhysicalMaterial({
    color: 0xf89b24, roughness: 0.1, metalness: 0.02,
    clearcoat: 1, clearcoatRoughness: 0.08,
  });
  const marble = new THREE.Mesh(new THREE.SphereGeometry(0.075, 32, 20), marbleMaterial);
  marble.position.set(1.47, 0.075, -0.62);
  marble.castShadow = true; marble.receiveShadow = true; scene.add(marble);

  // Suspended bell glass: transparent shell, brass clapper and hanging paper sail.
  const chime = new THREE.Group(); chime.position.set(1.42, 2.86, -1.9); scene.add(chime);
  cylinderBetween(chime, [0, 0, 0], [0, -0.42, 0], 0.008, mat(0x777b73), 6);
  ellipsoid(chime, gold, 0, 0, 0, 0.055, 0.025, 0.055);
  const swinging = new THREE.Group(); swinging.position.y = -0.42; chime.add(swinging);
  ellipsoid(swinging, gold, 0, 0, 0, 0.035, 0.04, 0.035);
  const glass = new THREE.MeshPhysicalMaterial({ color: 0xe7f7f6, roughness: 0.14, metalness: 0, transparent: true, opacity: 0.25, side: THREE.DoubleSide, depthWrite: false });
  const bell = new THREE.Mesh(new THREE.SphereGeometry(0.22, 32, 20, 0, Math.PI * 2, 0, Math.PI / 2), glass);
  bell.position.y = -0.16; swinging.add(bell);
  const glassEdge = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.FrontSide,
    uniforms: {},
    vertexShader: `
      varying vec3 vNormal; varying vec3 vEye;
      void main() {
        vec4 view = modelViewMatrix * vec4(position, 1.0);
        vNormal = normalize(normalMatrix * normal); vEye = normalize(-view.xyz);
        gl_Position = projectionMatrix * view;
      }
    `,
    fragmentShader: `
      varying vec3 vNormal; varying vec3 vEye;
      void main() {
        float edge = pow(1.0 - abs(dot(normalize(vNormal), normalize(vEye))), 3.0);
        gl_FragColor = vec4(1.0, 1.0, 1.0, edge * 0.27);
      }
    `,
  });
  const glassRim = new THREE.Mesh(bell.geometry, glassEdge);
  glassRim.position.copy(bell.position); swinging.add(glassRim);
  const glint = ellipsoid(swinging, new THREE.MeshBasicMaterial({color:0xffffff, transparent:true, opacity:0.55}), -0.125, -0.055, 0.137, 0.012, 0.048, 0.006);
  glint.rotation.z = -0.45; glint.castShadow = false;
  ring(swinging, mat(0xb6d3d0, { metalness: 0.22, roughness: 0.26 }), 0.22, 0.008, 0, -0.16, 0);
  cylinderBetween(swinging, [0, -0.03, 0], [0, -0.28, 0], 0.007, gold, 6);
  ellipsoid(swinging, gold, 0, -0.27, 0, 0.038, 0.038, 0.038);
  cylinderBetween(swinging, [0, -0.29, 0], [0, -0.42, 0], 0.004, gold, 6);
  const paper = box(swinging, mat(0xd8eee6, { side: THREE.DoubleSide }), 0, -0.52, 0, 0.10, 0.2, 0.006, false);
  paper.rotation.z = 0.14;
  function update({ time = 0, chime: angle = 0 } = {}) {
    swinging.rotation.z = angle + Math.sin(time * 1.2) * 0.015;
  }
  const render = renderer && high ? createLens({ renderer, scene }) : camera => renderer.render(scene, camera);
  return { ball, bed, chime, update, render };
}
