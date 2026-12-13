import * as THREE from 'three';
import portraitUrl from '../assets/coat.png';

// The coat is drawn once as short, directional fibres.  Geometry and face details
// remain independent, so the same coat is continuous when the animal turns.
function makeCoatTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 1024;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, 1024, 1024);
  let seed = 48153;
  const random = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < 31000; i++) {
    const x = random() * 1024;
    const y = random() * 1024;
    const length = 5 + random() * 25;
    const shade = Math.floor(154 + random() * 90);
    ctx.strokeStyle = `rgba(${shade},${shade},${shade},${0.06 + random() * 0.16})`;
    ctx.lineWidth = 0.45 + random() * 0.65;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.quadraticCurveTo(x + 2, y + length * 0.5, x + (random() - 0.5) * 6, y + length);
    ctx.stroke();
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

function clamp01(value) {
  return THREE.MathUtils.clamp(Number.isFinite(value) ? value : 0, 0, 1);
}

export function createPet({ quality = 'high' } = {}) {
  const root = new THREE.Group();
  root.name = 'pet';
  const bodyRig = new THREE.Group();
  root.add(bodyRig);
  const texture = makeCoatTexture();
  const fur = new THREE.MeshStandardMaterial({ map: texture, vertexColors: true, roughness: 0.94 });
  const imageCanvas = document.createElement('canvas');
  imageCanvas.width = 2048;
  imageCanvas.height = 2048;
  const imageContext = imageCanvas.getContext('2d');
  imageContext.fillStyle = '#e8e7df';
  imageContext.fillRect(0, 0, 2048, 2048);
  const portraitTexture = new THREE.CanvasTexture(imageCanvas);
  portraitTexture.colorSpace = THREE.SRGBColorSpace;
  const original = new Image();
  const loadingKey = 'pet-reference-coat';
  THREE.DefaultLoadingManager.itemStart(loadingKey);
  original.onload = () => {
    try {
      imageContext.drawImage(original, 0, 0, 2048, 2048);
      // Cover original features with nearby coat. The features themselves are 3D.
      const patches = [
        [866, 899, 68, 65, 866, 790], [1190, 899, 68, 65, 1190, 790],
        [1020, 1000, 65, 55, 1020, 922], [1020, 1080, 115, 65, 1020, 935],
      ];
      for (const [x, y, rx, ry, sourceX, sourceY] of patches) {
        const patch = document.createElement('canvas');
        patch.width = rx * 2;
        patch.height = ry * 2;
        const pc = patch.getContext('2d');
        pc.drawImage(original, sourceX - rx, sourceY - ry, rx * 2, ry * 2, 0, 0, rx * 2, ry * 2);
        pc.globalCompositeOperation = 'destination-in';
        const gradient = pc.createRadialGradient(rx, ry, rx * 0.48, rx, ry, rx);
        gradient.addColorStop(0, 'rgba(0,0,0,1)');
        gradient.addColorStop(1, 'rgba(0,0,0,0)');
        pc.fillStyle = gradient;
        pc.fillRect(0, 0, rx * 2, ry * 2);
        imageContext.drawImage(patch, x - rx, y - ry);
      }
      portraitTexture.needsUpdate = true;
    } finally {
      THREE.DefaultLoadingManager.itemEnd(loadingKey);
    }
  };
  original.onerror = () => {
    THREE.DefaultLoadingManager.itemError(loadingKey);
    THREE.DefaultLoadingManager.itemEnd(loadingKey);
  };
  original.src = portraitUrl;
  const faceFur = fur.clone();
  faceFur.onBeforeCompile = shader => {
    shader.uniforms.portrait = { value: portraitTexture };
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 coatPosition;');
    shader.vertexShader = shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\ncoatPosition = position;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D portrait;\nvarying vec3 coatPosition;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>',
      '#include <map_fragment>\n' +
      'vec2 faceUv = vec2(0.503 + coatPosition.x * 0.55 * 0.403, 1.0 - (0.443 - coatPosition.y * 0.43 * 0.397));\n' +
      'vec3 referenceCoat = texture2D(portrait, faceUv).rgb;\n' +
      'float frontMask = smoothstep(0.20, 0.70, coatPosition.z);\n' +
      'float boundary = 1.0 - smoothstep(0.60, 0.88, abs(coatPosition.x));\n' +
      'boundary *= 1.0 - smoothstep(0.25, 0.6, coatPosition.y) * (1.0 - smoothstep(0.10, 0.35, abs(coatPosition.x)));\n' +
      'boundary *= 1.0 - smoothstep(0.12, 0.42, coatPosition.y) * smoothstep(0.40, 0.60, abs(coatPosition.x));\n' +
      'diffuseColor.rgb = mix(diffuseColor.rgb, referenceCoat * 1.08, frontMask * boundary * 0.46);');
  };
  const bodyFur = fur.clone();
  bodyFur.onBeforeCompile = shader => {
    shader.uniforms.portrait = { value: portraitTexture };
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 coatPosition;');
    shader.vertexShader = shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\ncoatPosition = position;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D portrait;\nvarying vec3 coatPosition;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>',
      '#include <map_fragment>\n' +
      'vec2 bodyUv = vec2(0.40 + coatPosition.x * 0.045, 1.0 - (0.81 - coatPosition.y * 0.045));\n' +
      'vec3 referenceCoat = texture2D(portrait, bodyUv).rgb;\n' +
      'float frontMask = smoothstep(0.15, 0.8, coatPosition.z);\n' +
      'diffuseColor.rgb = mix(diffuseColor.rgb, referenceCoat * 1.05, frontMask * 0.35);');
  };
  const pink = new THREE.MeshStandardMaterial({ color: 0xeaa0a1, roughness: 0.7 });
  const earPink = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92 });
  const socketMat = new THREE.MeshStandardMaterial({ color: 0x807771, roughness: 0.9 });
  const dark = new THREE.MeshPhysicalMaterial({ color: 0x120d0c, roughness: 0.12, clearcoat: 1, clearcoatRoughness: 0.08 });
  const mouthMat = new THREE.MeshStandardMaterial({ color: 0x713e40, roughness: 0.84 });
  const glint = new THREE.MeshBasicMaterial({ color: 0xfffaf0 });
  const heartMat = new THREE.MeshStandardMaterial({ color: 0xc4dfe5, roughness: 0.8 });
  const whiskerMat = new THREE.MeshBasicMaterial({ color: 0xe8e5d7 });
  const segments = quality === 'low' ? 32 : 56;

  function ellipsoid(parent, name, position, scale, material, colors = false, shape = 'round') {
    const geometry = new THREE.SphereGeometry(1, segments, Math.max(20, segments >> 1));
    const positions = geometry.attributes.position;
    if (colors) {
      const out = [];
      const white = new THREE.Color('#f3f1e9');
      const blue = new THREE.Color('#69b4d4');
      const blush = new THREE.Color('#e8b5b3');
      for (let i = 0; i < positions.count; i++) {
        let x = positions.getX(i);
        let y = positions.getY(i);
        let z = positions.getZ(i);
        if (shape === 'head') {
          x *= 1 + 0.13 * Math.exp(-Math.pow((y + 0.25) / 0.42, 2));
          positions.setX(i, x);
          const muzzle = Math.exp(-Math.pow(x / 0.36, 2) - Math.pow((y + 0.49) / 0.27, 2)) * Math.max(0, z);
          z += muzzle * 0.12;
          positions.setZ(i, z);
        }
        if (shape === 'body') {
          const lower = Math.max(0, -y);
          x *= 1 + 0.13 * lower;
          z += 0.75 * lower * lower;
          if (y < -0.7) y = -0.7 + (y + 0.7) * 0.45;
          positions.setXYZ(i, x, y, z);
        }
        const side = THREE.MathUtils.smoothstep(Math.abs(x), 0.24, 0.87);
        const back = THREE.MathUtils.smoothstep(-z, -0.15, 0.8);
        const crown = THREE.MathUtils.smoothstep(y, 0.05, 0.9);
        const limbBlue = name === 'arm' || name === 'ear' || name === 'haunch' ? 0.16 : 0;
        const blueAmount = Math.min(0.84, side * 0.56 + back * 0.25 + crown * 0.16 + limbBlue);
        const c = white.clone().lerp(blue, blueAmount);
        if (shape === 'head') {
          const cheek = Math.exp(-Math.pow((Math.abs(x) - 0.56) / 0.19, 2) - Math.pow((y + 0.24) / 0.22, 2)) * Math.max(0, z) * 0.45;
          c.lerp(blush, cheek);
        }
        out.push(c.r, c.g, c.b);
      }
      geometry.setAttribute('color', new THREE.Float32BufferAttribute(out, 3));
      geometry.computeVertexNormals();
    }
    const mesh = new THREE.Mesh(geometry, material);
    mesh.name = name;
    mesh.position.set(...position);
    mesh.scale.set(...scale);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }
  function coat(parent, name, position, scale, shape) {
    const mesh = ellipsoid(parent, name, position, scale, shape === 'head' ? faceFur : name === 'body' ? bodyFur : fur, true, shape);
    if (quality !== 'low' && ['head', 'body', 'ear', 'arm'].includes(name)) {
      const shellCount = 8;
      const shellGeometry = mesh.geometry.clone();
      const layers = new Float32Array(shellCount);
      for (let i = 0; i < shellCount; i++) layers[i] = (i + 1) / shellCount;
      shellGeometry.setAttribute('furLayer', new THREE.InstancedBufferAttribute(layers, 1));
      const shellMaterial = new THREE.MeshStandardMaterial({
        color: 0xdcebed,
        vertexColors: true,
        roughness: 1,
        transparent: true,
        depthWrite: false,
        side: THREE.DoubleSide,
      });
      shellMaterial.onBeforeCompile = shader => {
        shader.vertexShader = shader.vertexShader.replace('#include <common>',
          '#include <common>\nattribute float furLayer;\nvarying float shellLevel;\nvarying vec2 shellUv;\nvarying vec3 shellPosition;');
        shader.vertexShader = shader.vertexShader.replace('#include <begin_vertex>',
          '#include <begin_vertex>\nshellLevel = furLayer;\nshellUv = uv;\nshellPosition = position;\n' +
          'transformed += normal * furLayer * 0.036 + vec3(0.0, -0.012 * furLayer * furLayer, 0.0);');
        shader.fragmentShader = shader.fragmentShader.replace('#include <common>',
          '#include <common>\nvarying float shellLevel;\nvarying vec2 shellUv;\nvarying vec3 shellPosition;\n' +
          'float furHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }');
        shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>',
          '#include <map_fragment>\n' +
          'vec2 furGrid = vec2(shellUv.x * 350.0 + shellLevel * 0.2, shellUv.y * 65.0);\n' +
          'vec2 furCell = floor(furGrid);\n' +
          'float furNoise = furHash(furCell);\n' +
          'float furWidth = mix(0.40, 0.08, shellLevel) * mix(0.5, 1.0, furNoise);\n' +
          'float strand = abs(fract(furGrid.x) - 0.5);\n' +
          'float edge = max(fwidth(furGrid.x), 0.01);\n' +
          'float coverage = 1.0 - smoothstep(furWidth - edge, furWidth + edge, strand);\n' +
          'coverage *= smoothstep(shellLevel * 0.45, shellLevel * 0.45 + 0.25, furNoise);\n' +
          (name === 'head' ? 'coverage *= smoothstep(0.13, 0.24, length(vec2(abs(shellPosition.x) - 0.40, shellPosition.y - 0.08)));\n' : '') +
          'diffuseColor.a *= coverage * 0.12 * (1.0 - shellLevel * 0.45);\n' +
          'diffuseColor.rgb *= mix(0.92, 1.08, shellLevel) * mix(0.96, 1.04, furNoise);');
      };
      shellMaterial.customProgramCacheKey = () => `pet-shell-fur-v1-${name}`;
      const shells = new THREE.InstancedMesh(shellGeometry, shellMaterial, shellCount);
      const identity = new THREE.Matrix4();
      for (let i = 0; i < shellCount; i++) shells.setMatrixAt(i, identity);
      shells.name = 'coat shells';
      shells.frustumCulled = false;
      mesh.add(shells);
    }
    if (quality === 'low' && (name === 'head' || name === 'body' || name === 'ear')) {
      const count = name === 'ear'
        ? (quality === 'low' ? 550 : 1300)
        : (quality === 'low' ? 2500 : 6500);
      const values = [];
      let seed = name === 'head' ? 743 : name === 'body' ? 937 : 1337;
      const random = () => {
        seed = (seed * 1664525 + 1013904223) >>> 0;
        return seed / 4294967296;
      };
      for (let i = 0; i < count; i++) {
        let y = random() * 1.94 - 0.97;
        const angle = random() * Math.PI * 2;
        const ring = Math.sqrt(1 - y * y);
        let x = ring * Math.cos(angle);
        let z = ring * Math.sin(angle);
        const normal = new THREE.Vector3(x, y, z).normalize();
        if (shape === 'head') {
          x *= 1 + 0.13 * Math.exp(-Math.pow((y + 0.25) / 0.42, 2));
          z += Math.exp(-Math.pow(x / 0.36, 2) - Math.pow((y + 0.49) / 0.27, 2)) * Math.max(0, z) * 0.12;
        }
        if (shape === 'body') {
          const lower = Math.max(0, -y);
          x *= 1 + 0.13 * lower;
          z += 0.75 * lower * lower;
          if (y < -0.7) y = -0.7 + (y + 0.7) * 0.45;
        }
        const flow = new THREE.Vector3(name === 'head' ? Math.sign(x) * 0.20 : 0.05, -1, 0);
        flow.addScaledVector(normal, -flow.dot(normal)).normalize();
        const across = new THREE.Vector3().crossVectors(normal, flow).normalize();
        const point = new THREE.Vector3(x, y, z).addScaledVector(normal, 0.003);
        const length = 0.035 + random() * 0.052;
        const width = 0.0008 + random() * 0.0007;
        const left = point.clone().addScaledVector(across, -width);
        const right = point.clone().addScaledVector(across, width);
        const tip = point.clone().addScaledVector(flow, length).addScaledVector(normal, 0.011);
        values.push(...left.toArray(), ...right.toArray(), ...tip.toArray());
      }
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(values, 3));
      geometry.computeVertexNormals();
      const fibres = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({
        color: 0xb8d0d2,
        transparent: true,
        opacity: 0.18,
        side: THREE.DoubleSide,
        depthWrite: false,
      }));
      fibres.name = 'coat fibres';
      mesh.add(fibres);
    }
    return mesh;
  }
  function line(parent, points, radius, material) {
    const curve = new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p)));
    const mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 24, radius, 5, false), material);
    parent.add(mesh);
    return mesh;
  }

  const torso = coat(bodyRig, 'body', [0, 0.56, -0.085], [0.62, 0.66, 0.49], 'body');
  const tailRig = new THREE.Group();
  tailRig.position.set(0, 0.31, -0.48);
  bodyRig.add(tailRig);
  coat(tailRig, 'tail', [0.14, 0.04, -0.13], [0.22, 0.20, 0.32]);
  const headRig = new THREE.Group();
  headRig.position.set(0, 1.17, 0.02);
  bodyRig.add(headRig);
  coat(headRig, 'head', [0, 0.15, 0.02], [0.55, 0.43, 0.37], 'head');

  const ears = [];
  for (const side of [-1, 1]) {
    const ear = new THREE.Group();
    ear.position.set(side * 0.44, 0.45, -0.025);
    ear.rotation.z = -side * (side < 0 ? 0.22 : 0.18);
    headRig.add(ear);
    coat(ear, 'ear', [0, 0, 0], [0.185, 0.22, 0.10]);
    const innerEar = ellipsoid(ear, 'inner ear', [0, 0, 0.078], [0.126, 0.155, 0.029], earPink);
    const innerPositions = innerEar.geometry.attributes.position;
    const earColors = [];
    const earCenter = new THREE.Color('#bb7374');
    const earEdge = new THREE.Color('#e3aaa2');
    for (let i = 0; i < innerPositions.count; i++) {
      const x = innerPositions.getX(i);
      const y = innerPositions.getY(i);
      const c = earCenter.clone().lerp(earEdge, Math.min(1, Math.hypot(x, y) * 0.9));
      earColors.push(c.r, c.g, c.b);
    }
    innerEar.geometry.setAttribute('color', new THREE.Float32BufferAttribute(earColors, 3));
    ears.push(ear);
    // Rounded sockets are partially embedded in the head rather than applied as discs.
    const socket = ellipsoid(headRig, 'eye socket', [side * 0.22, 0.18, 0.325], [0.073, 0.076, 0.035], socketMat);
    headRig.userData[`socket${side}`] = socket;
    const eye = ellipsoid(headRig, 'eye', [side * 0.22, 0.185, 0.334], [0.067, 0.071, 0.041], dark);
    eye.rotation.y = side * 0.3;
    ellipsoid(eye, 'eye glint', [-0.23, 0.36, 0.87], [0.23, 0.23, 0.12], glint);
    ellipsoid(eye, 'eye small glint', [0.27, -0.12, 0.94], [0.075, 0.075, 0.04], glint);
    headRig.userData[`eye${side}`] = eye;
    const eyelid = line(headRig, [[side * 0.17, 0.16, 0.36], [side * 0.235, 0.145, 0.37], [side * 0.30, 0.16, 0.35]], 0.004, mouthMat);
    eyelid.visible = false;
    headRig.userData[`lid${side}`] = eyelid;
    for (let k = 0; k < 3; k++) {
      const y = -0.045 - k * 0.031;
      line(headRig, [[side * 0.13, y, 0.40], [side * 0.37, y + 0.045 - k * 0.015, 0.42], [side * (0.56 + k * 0.035), y + 0.09 - k * 0.037, 0.32]], 0.0008, whiskerMat);
    }
  }
  const mouth = new THREE.Group();
  headRig.add(mouth);
  for (const side of [-1, 1]) {
    line(mouth, [[0, -0.080, 0.379], [side * 0.040, -0.100, 0.377], [side * 0.080, -0.080, 0.366]], 0.0026, mouthMat);
  }
  const nose = ellipsoid(headRig, 'nose', [0, -0.035, 0.390], [0.043, 0.029, 0.024], pink);
  const nosePositions = nose.geometry.attributes.position;
  for (let i = 0; i < nosePositions.count; i++) {
    const y = nosePositions.getY(i);
    nosePositions.setX(i, nosePositions.getX(i) * (0.7 + 0.3 * (y + 1) / 2));
  }
  nose.geometry.computeVertexNormals();
  // The heart is a pair of individual curved tufts, anchored in the crown.
  for (const side of [-1, 1]) {
    line(headRig, [[0, 0.575, 0.025], [side * 0.10, 0.62, 0.02], [side * 0.105, 0.72, 0.015], [side * 0.055, 0.755, 0.01], [0, 0.70, 0.01]], 0.012, heartMat);
  }

  const limbs = [];
  const strike = new THREE.Object3D();
  strike.name = 'strike';
  for (const side of [-1, 1]) {
    const haunch = coat(bodyRig, 'haunch', [side * 0.35, 0.22, 0.06], [0.19, 0.23, 0.23]);
    const leg = new THREE.Group();
    leg.position.set(side * 0.33, 0.075, 0.24);
    bodyRig.add(leg);
    ellipsoid(leg, 'foot', [0, -0.018, 0.05], [0.12, 0.057, 0.13], pink);
    for (let j = -1; j <= 1; j++) {
      ellipsoid(leg, 'toe', [j * 0.05, -0.014, 0.12], [0.036, 0.044, 0.055], pink);
    }
    const arm = new THREE.Group();
    bodyRig.add(arm);
    const upper = coat(arm, 'arm', [0, 0, 0], [0.12, 0.24, 0.12]);
    const paw = new THREE.Group();
    arm.add(paw);
    ellipsoid(paw, 'paw', [0, 0, 0], [0.075, 0.068, 0.050], pink);
    for (let j = -1; j <= 1; j++) {
      ellipsoid(paw, 'finger', [j * 0.038, 0.040, 0.005], [0.021, 0.041, 0.023], pink);
    }
    if (side > 0) paw.add(strike);
    limbs.push({ side, leg, haunch, upper, paw });
  }
  const grip = new THREE.Object3D();
  grip.name = 'grip';
  root.add(grip);
  const shoulder = new THREE.Vector3();
  const hand = new THREE.Vector3();
  const delta = new THREE.Vector3();
  const vertical = new THREE.Vector3(0, 1, 0);
  const lerp = THREE.MathUtils.lerp;

  function update(p = {}, dt = 0) {
    const walk = clamp01(p.walk);
    const turn = THREE.MathUtils.clamp(Number.isFinite(p.turn) ? p.turn : 0, -1, 1);
    const bat = THREE.MathUtils.clamp(Number.isFinite(p.bat) ? p.bat : 0, -1, 1);
    const stepStrength = Math.max(walk, Math.abs(turn));
    const sleep = clamp01(p.sleep);
    const hug = clamp01(p.hug);
    const reach = clamp01(p.reach);
    const wave = clamp01(p.wave);
    const pat = clamp01(p.pat);
    const blink = clamp01(p.blink);
    mouth.scale.x = 1 + clamp01(p.smile) * 0.22;
    const phase = Number.isFinite(p.phase) ? p.phase : 0;
    const time = Number.isFinite(p.time) ? p.time : 0;
    const breath = THREE.MathUtils.clamp(Number.isFinite(p.breath) ? p.breath : 0, -1, 1);
    bodyRig.rotation.z = walk * Math.sin(phase) * 0.035;
    torso.position.x = -sleep * 0.16;
    torso.position.y = 0.56 - sleep * 0.04;
    torso.scale.x = 0.62 * (1 - sleep * 0.17 + breath * (0.015 + sleep * 0.025));
    torso.scale.y = 0.66 * (1 - sleep * 0.25 + breath * sleep * 0.015);
    torso.scale.z = 0.49 * (1 + sleep * 0.12 + breath * 0.02);
    torso.rotation.x = reach * 0.19;
    torso.rotation.z = -sleep * 0.85;
    torso.position.z = -0.085 + reach * 0.07;
    headRig.position.x = sleep * 0.22;
    headRig.position.y = 1.17 - sleep * 0.75 - reach * 0.15;
    headRig.position.z = 0.02 + reach * 0.16 + sleep * 0.31;
    headRig.rotation.y = (Number.isFinite(p.yaw) ? p.yaw : 0) * (1 - sleep * 0.5);
    headRig.rotation.x = -(Number.isFinite(p.pitch) ? p.pitch : 0) + reach * 0.23 + sleep * 0.18;
    headRig.rotation.z = -(Number.isFinite(p.tilt) ? p.tilt : 0) + pat * 0.13 - sleep * 0.35;
    for (const side of [-1, 1]) {
      const closed = Math.max(blink, sleep, pat);
      headRig.userData[`eye${side}`].position.x = side * 0.22 + Math.sin(time * 0.65) * 0.004;
      headRig.userData[`eye${side}`].scale.y = 0.071 * Math.max(0.055, 1 - closed);
      headRig.userData[`eye${side}`].visible = closed < 0.92;
      headRig.userData[`socket${side}`].visible = closed < 0.92;
      headRig.userData[`lid${side}`].visible = closed >= 0.92;
    }
    const earMotion = clamp01(p.ear) * Math.sin(time * 25) * 0.08;
    ears[0].rotation.z = 0.22 + earMotion;
    ears[1].rotation.z = -0.18 - earMotion;
    tailRig.rotation.y = Math.sin(time * 2.7) * (0.06 + walk * 0.15);
    tailRig.rotation.z = Math.sin(phase) * walk * 0.12;
    const gripY = lerp(0.665, 0.218, reach);
    grip.position.set(0, gripY, lerp(0.66, 0.68, reach));
    for (const { side, leg, haunch, upper, paw } of limbs) {
      const step = Math.sin(phase + (side > 0 ? Math.PI : 0));
      leg.position.x = lerp(side * 0.33, side > 0 ? -0.18 : -0.43, sleep);
      leg.position.z = 0.24 + step * stepStrength * 0.13 - sleep * 0.06;
      haunch.scale.y = 0.23 * (1 - sleep * 0.18);
      haunch.position.x = lerp(side * 0.35, side > 0 ? 0.43 : 0.18, sleep);
      haunch.position.y = 0.22 - sleep * 0.06;
      leg.position.y = 0.075 + Math.max(0, step) * stepStrength * 0.09;
      leg.rotation.x = -step * stepStrength * 0.2;
      shoulder.set(side * (0.43 - reach * 0.04), 0.91 - reach * 0.14, 0.12 + reach * 0.13);
      shoulder.lerp(new THREE.Vector3(side > 0 ? 0.38 : -0.25, 0.42, 0.21), sleep);
      hand.set(side * lerp(0.38, 0.225, hug), lerp(0.46, 0.665, hug), lerp(0.36, 0.77, hug));
      const reachZ = 0.68 + (side > 0 ? bat * 0.13 : 0);
      hand.lerp(new THREE.Vector3(side * 0.21, 0.22, reachZ), reach);
      hand.lerp(new THREE.Vector3(side > 0 ? 0.43 : 0.10, 0.15, 0.62), sleep);
      const handWave = side > 0 ? wave : wave * (1 - hug);
      if (handWave > 0) {
        hand.lerp(new THREE.Vector3(side * 0.58, 1.25 + Math.sin(time * 8) * 0.035, 0.27), handWave);
      }
      delta.subVectors(hand, shoulder);
      upper.position.copy(shoulder).addScaledVector(delta, 0.45);
      upper.quaternion.setFromUnitVectors(vertical, delta.clone().normalize());
      upper.scale.y = delta.length() * 0.55;
      paw.position.copy(hand);
      paw.rotation.z = -side * handWave * 0.3;
    }
  }
  update();
  return { root, update, grip, strike };
}
