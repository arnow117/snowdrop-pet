/**
 * The scene, assembled from the exported meshes.
 *
 * The exporter wrote one continuous body, its coat of hair, the ears, the
 * eyes, the arms and the ball as real meshes with real UVs, so the browser
 * draws the same animal the stills were rendered from.
 *
 * The room is the reference photograph, the body and the ears wear the
 * atlas, and the arms wear the clean patch of fur that was cut out of the
 * neutral plate.
 */

import * as THREE from 'three';

import {
  buildGeometries,
  buildNodes,
  decodeBase64,
  parseManifest,
  plateCamera,
  projectMissingUVs,
} from './loader.js';

/** The parts that must never be seen: the inner ear plate, and the lid at rest. */
const HIDDEN_AT_REST = new Set(['inner_ear_-1', 'inner_ear_1', 'lid_-1', 'lid_1']);

const DEFORM_UNIFORMS = {
  uTiltAngle: { value: 0 },
  uTiltPitch: { value: 0 },
  uPivot: { value: new THREE.Vector3(0, -0.03, 1.03) },
  uBlendLow: { value: 0.78 },
  uBlendHigh: { value: 1.105 },
  uCrouch: { value: 0 },
  uPawLeft: { value: new THREE.Vector2(-0.22, 0.54) },
  uPawRight: { value: new THREE.Vector2(0.24, 0.54) },
  uBallPoint: { value: new THREE.Vector2(0, 0.61) },
  uBallContact: { value: 0 },
  uBallGrip: { value: 0 },
  uTissueContact: { value: 0 },
  uCheekContact: { value: 0 },
  uBlink: { value: 0 },
  uReachLean: { value: 0 },
  uHeadYaw: { value: 0 },
  uMoodDroop: { value: 0 },
  uContactTips: { value: Array.from({ length: 6 }, () => new THREE.Vector3()) },
};

const DEFORM_ROTATE = `
  vec3 snowRotate(vec3 p, float yaw, float pitch, float headYaw) {
    float ch = cos(headYaw);
    float sh = sin(headYaw);
    p = vec3(ch * p.x - sh * p.y, sh * p.x + ch * p.y, p.z);
    float ca = cos(yaw);
    float sa = sin(yaw);
    vec3 turned = vec3(ca * p.x + sa * p.z, p.y, -sa * p.x + ca * p.z);
    float cp = cos(pitch);
    float sp = sin(pitch);
    return vec3(turned.x, cp * turned.y - sp * turned.z, sp * turned.y + cp * turned.z);
  }
`;

/**
 * Put the neck bend into a material.
 *
 * The body and the coat are bent the same way the .blend is bent: every
 * point is blended between where it is and where the head's rotation would
 * take it, by a weight that ramps up the neck.  The browser and the still
 * therefore agree.
 */
export function applyDeform(material) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, DEFORM_UNIFORMS);
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform float uTiltAngle;
        uniform float uTiltPitch;
        uniform vec3 uPivot;
        uniform float uBlendLow;
        uniform float uBlendHigh;
        uniform float uCrouch;
        uniform float uReachLean;
        uniform float uHeadYaw;
        uniform float uMoodDroop;
        uniform vec2 uBallPoint;
        uniform float uTissueContact;
        uniform float uCheekContact;
        varying vec3 vSnowBodyPosition;
        ${DEFORM_ROTATE}`,
      )
      .replace(
        '#include <beginnormal_vertex>',
        `#include <beginnormal_vertex>
        float snowWeight = smoothstep(uBlendLow, uBlendHigh, position.z);
        objectNormal = snowRotate(objectNormal, uTiltAngle * snowWeight, uTiltPitch * snowWeight, uHeadYaw * snowWeight);`,
      )
      .replace(
        '#include <begin_vertex>',
        `float snowBlend = smoothstep(uBlendLow, uBlendHigh, position.z);
        vec3 snowRelative = position - uPivot;
        vec3 snowTurned = snowRotate(snowRelative, uTiltAngle, uTiltPitch, uHeadYaw);
        vec3 transformed = uPivot + mix(snowRelative, snowTurned, snowBlend);
        transformed.z -= uCrouch * smoothstep(0.05, 0.85, position.z);
        transformed.x += uReachLean * smoothstep(0.12, 1.00, position.z);
        transformed.z -= uMoodDroop * smoothstep(0.24, 1.00, position.z);
        vec2 chestOffset = (transformed.xz - (uBallPoint + vec2(0.0, 0.09))) / vec2(0.29, 0.25);
        float chestPress = exp(-dot(chestOffset, chestOffset) * 2.0) * uTissueContact;
        transformed.y += 0.028 * chestPress;
        transformed.z += 0.014 * chestPress;
        vec2 cheekOffset = (transformed.xz - (uBallPoint + vec2(0.0, 0.21))) / vec2(0.25, 0.16);
        float cheekSide = smoothstep(0.13, 0.30, abs(transformed.x));
        float cheekPress = exp(-dot(cheekOffset, cheekOffset) * 1.8) * cheekSide * uCheekContact;
        transformed.y += 0.018 * cheekPress;
        transformed.z += 0.014 * cheekPress;
        transformed.x += sign(transformed.x) * 0.009 * cheekPress;
        vSnowBodyPosition = transformed;`,
      );
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        varying vec3 vSnowBodyPosition;
        uniform vec2 uPawLeft;
        uniform vec2 uPawRight;
        uniform vec2 uBallPoint;
        uniform float uBallContact;
        uniform float uBlink;

        vec4 snowBlinkFur(sampler2D atlas, vec2 uv) {
          vec4 original = texture2D(atlas, uv);
          if (uBlink <= 0.03) return original;
          vec2 leftEye = vec2(524.0 / 1254.0, 1.0 - 550.0 / 1254.0);
          vec2 rightEye = vec2(740.0 / 1254.0, 1.0 - 545.0 / 1254.0);
          vec2 centre = uv.x < 0.50 ? leftEye : rightEye;
          vec2 offset = uv - centre;
          float eyeDistance = length(offset / vec2(36.0 / 1254.0, 38.0 / 1254.0));
          if (eyeDistance >= 1.0) return original;
          float eyePatch = 1.0 - smoothstep(0.68, 1.0, eyeDistance);
          float blinkMix = smoothstep(0.03, 0.42, uBlink) * eyePatch;
          vec4 above = texture2D(atlas, uv + vec2(0.0, 47.0 / 1254.0));
          vec4 below = texture2D(atlas, uv - vec2(0.0, 47.0 / 1254.0));
          float upperWeight = smoothstep(-0.012, 0.012, offset.y);
          vec4 fur = mix(below, above, upperWeight);
          fur.rgb *= 0.96;
          return mix(original, fur, blinkMix);
        }

        float snowSoftContact(vec2 point, vec2 centre, vec2 radius) {
          vec2 relative = (point - centre) / radius;
          return exp(-dot(relative, relative) * 2.3);
        }`,
      )
      .replace(
        '#include <map_fragment>',
        `#ifdef USE_MAP
        vec4 sampledDiffuseColor = snowBlinkFur(map, vMapUv);
        #ifdef DECODE_VIDEO_TEXTURE
          sampledDiffuseColor = sRGBTransferEOTF(sampledDiffuseColor);
        #endif
        diffuseColor *= sampledDiffuseColor;
        #endif`,
      )
      .replace(
        '#include <emissivemap_fragment>',
        `#ifdef USE_EMISSIVEMAP
        vec4 emissiveColor = snowBlinkFur(emissiveMap, vEmissiveMapUv);
        #ifdef DECODE_VIDEO_TEXTURE_EMISSIVE
          emissiveColor = sRGBTransferEOTF(emissiveColor);
        #endif
        totalEmissiveRadiance *= emissiveColor.rgb;
        #endif`,
      )
      .replace(
        '#include <opaque_fragment>',
        `vec2 snowChest = vSnowBodyPosition.xz;
        float snowContact = 0.48 * snowSoftContact(snowChest, uPawLeft + vec2(-0.10, -0.05), vec2(0.26, 0.20));
        snowContact += 0.48 * snowSoftContact(snowChest, uPawRight + vec2(0.10, -0.05), vec2(0.26, 0.20));
        snowContact += 0.38 * uBallContact * snowSoftContact(snowChest, uBallPoint + vec2(0.0, -0.085), vec2(0.32, 0.32));
        outgoingLight *= 1.0 - min(snowContact, 0.52);
        #include <opaque_fragment>`,
      );
    material.userData.shader = shader;
  };
  material.customProgramCacheKey = () => 'snow-deform';
  return material;
}

function loadTexture(url) {
  if (!url) return null;
  const texture = new THREE.TextureLoader().load(url);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = THREE.ClampToEdgeWrapping;
  texture.wrapT = THREE.ClampToEdgeWrapping;
  texture.anisotropy = 8;
  return texture;
}

function eyeMaterial() {
  const material = new THREE.MeshStandardMaterial({
    color: 0x241a12,
    roughness: 0.06,
    metalness: 0,
  });
  // The eye object is already scaled down during a blink. Raise its ends
  // in local space so the closing slit has a small arc in the head's frame.
  material.onBeforeCompile = shader => {
    shader.uniforms.uBlink = DEFORM_UNIFORMS.uBlink;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float uBlink;')
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        float eyeClosure = smoothstep(0.50, 0.95, uBlink);
        float eyeEnd = clamp(position.x / 0.044, -1.0, 1.0);
        float eyeSquash = max(0.08, 1.0 - 0.92 * uBlink);
        transformed.z += 0.0055 * eyeEnd * eyeEnd * eyeClosure / eyeSquash;`,
      );
  };
  material.customProgramCacheKey = () => 'snow-eye-closure';
  return material;
}

function makeMaterials(textures) {
  const atlas = textures.atlas;
  const materials = {};

  // The body and the ears: the photographed fur, kept close to the
  // brightness of the plate, with a little light on top so the ball can
  // still cast a shadow on the chest.
  materials.skin = applyDeform(
    new THREE.MeshStandardMaterial({
      map: atlas,
      emissiveMap: atlas,
      emissive: 0xffffff,
      emissiveIntensity: 0.59,
      roughness: 0.98,
      metalness: 0,
    }),
  );

  // The coat of hair: the same atlas, laid over the body through the
  // camera's own projection, and thin enough that the body reads through
  // it and no strand can turn into a white fleck.
  materials.coat = applyDeform(
    new THREE.MeshBasicMaterial({
      map: atlas,
      transparent: true,
      opacity: 0.4,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
  );

  // The parts of the head are carried by the head's pivot, so they must
  // not be bent by the neck weight as well.
  materials.head = new THREE.MeshStandardMaterial({
    map: atlas,
    emissiveMap: atlas,
    emissive: 0xffffff,
    emissiveIntensity: 0.74,
    roughness: 0.98,
    metalness: 0,
  });

  // The heart on the crown is a pale blue tuft of its own: matte, so it
  // cannot read as a grey wire, and a little self lit, so it reads as
  // down rather than as plastic.
  materials.curl = new THREE.MeshStandardMaterial({
    color: 0x9dc3de,
    emissive: 0xbcd6e8,
    emissiveIntensity: 0.25,
    roughness: 1,
    metalness: 0,
  });

  // The arms are cut out of the neutral plate, so they wear that.
  materials.arm = new THREE.MeshStandardMaterial({
    map: textures.neutral,
    emissiveMap: textures.neutral,
    emissive: 0xffffff,
    emissiveIntensity: 0.55,
    roughness: 0.98,
    metalness: 0,
  });

  materials.cream = new THREE.MeshStandardMaterial({
    color: 0xe9dfd2,
    roughness: 0.95,
    metalness: 0,
  });
  // The fingers and the feet are dark against the room, so they carry a
  // little light of their own.
  materials.pink = new THREE.MeshStandardMaterial({
    color: 0xe89a8f,
    emissive: 0xf6cfc4,
    emissiveIntensity: 0.3,
    roughness: 0.92,
    metalness: 0,
  });
  materials.eye = eyeMaterial();
  materials.pupil = new THREE.MeshStandardMaterial({
    color: 0x050403,
    roughness: 0.2,
    metalness: 0,
  });
  materials.lid = new THREE.MeshStandardMaterial({
    color: 0xf1e8dc,
    roughness: 0.95,
    metalness: 0,
  });
  materials.glint = new THREE.MeshBasicMaterial({ color: 0xfffdf6 });
  materials.whisker = new THREE.MeshBasicMaterial({ color: 0xf4efe6 });
  materials.ball = stripedBallMaterial();
  return materials;
}

/** The seven colours of the ball, as a strip of pixels the shader can read. */
const BALL_PALETTE = [
  [0.94, 0.13, 0.24],
  [1.0, 0.44, 0.06],
  [1.0, 0.84, 0.1],
  [0.26, 0.82, 0.28],
  [0.07, 0.62, 0.9],
  [0.46, 0.22, 0.86],
  [0.92, 0.2, 0.56],
];

const BALL_BAND_DIRECTION = new THREE.Vector3(0.57, 0, -0.82);
const BALL_BAND_SCALE = 0.46;
const BALL_BAND_OFFSET = 0.5;

function paletteStrip(palette) {
  const data = new Uint8Array(palette.length * 4);
  palette.forEach((colour, index) => {
    data[index * 4 + 0] = Math.round(Math.min(1, colour[0]) * 255);
    data[index * 4 + 1] = Math.round(Math.min(1, colour[1]) * 255);
    data[index * 4 + 2] = Math.round(Math.min(1, colour[2]) * 255);
    data[index * 4 + 3] = 255;
  });
  const texture = new THREE.DataTexture(data, palette.length, 1, THREE.RGBAFormat);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.minFilter = THREE.NearestFilter;
  texture.magFilter = THREE.NearestFilter;
  texture.needsUpdate = true;
  return texture;
}

/**
 * The ball's stripes, worked out on the ball itself.
 *
 * A texture on the sphere's own UVs leaves a seam where the UVs meet and
 * squashes the bands towards the poles.  Taking the direction of each
 * point on the ball instead gives one unbroken set of bands that turns
 * with the ball as it is carried.
 */
function stripedBallMaterial() {
  const material = new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    roughness: 0.22,
    metalness: 0.02,
    clearcoat: 1,
    clearcoatRoughness: 0.1,
  });
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uBandDirection = { value: BALL_BAND_DIRECTION };
    shader.uniforms.uBandScale = { value: BALL_BAND_SCALE };
    shader.uniforms.uBandOffset = { value: BALL_BAND_OFFSET };
    shader.uniforms.uBandCount = { value: BALL_PALETTE.length };
    shader.uniforms.uStripePalette = { value: paletteStrip(BALL_PALETTE) };
    shader.uniforms.uPawLeft = DEFORM_UNIFORMS.uPawLeft;
    shader.uniforms.uPawRight = DEFORM_UNIFORMS.uPawRight;
    shader.uniforms.uBallGrip = DEFORM_UNIFORMS.uBallGrip;
    shader.uniforms.uContactTips = DEFORM_UNIFORMS.uContactTips;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vSnowLocal;\nvarying vec3 vSnowBallWorld;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvSnowLocal = position;\nvSnowBallWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform vec3 uBandDirection;
        uniform float uBandScale;
        uniform float uBandOffset;
        uniform float uBandCount;
        uniform sampler2D uStripePalette;
        uniform vec2 uPawLeft;
        uniform vec2 uPawRight;
        uniform float uBallGrip;
        uniform vec3 uContactTips[6];
        varying vec3 vSnowLocal;
        varying vec3 vSnowBallWorld;
        vec3 snowStripeColour(vec3 dir) {
          float band = dot(normalize(dir), uBandDirection) * uBandScale + uBandOffset;
          float scaled = band * uBandCount;
          // The band the point is nearest to, and the one before it.  The
          // change between them is spread over about a pixel, so there is
          // no thread of the wrong colour along the seam.
          float nearest = floor(scaled + 0.5);
          float edge = max(fwidth(scaled), 1e-5);
          float blend = smoothstep(-0.70 * edge, 0.70 * edge, scaled - nearest);
          float before = (mod(nearest - 1.0, uBandCount) + 0.5) / uBandCount;
          float after = (mod(nearest, uBandCount) + 0.5) / uBandCount;
          vec3 a = texture2D(uStripePalette, vec2(before, 0.5)).rgb;
          vec3 b = texture2D(uStripePalette, vec2(after, 0.5)).rgb;
          return mix(a, b, blend);
        }`,
      )
      .replace(
        '#include <map_fragment>',
        `vec3 snowStripe = snowStripeColour(vSnowLocal);
        diffuseColor.rgb *= snowStripe;`,
      )
      .replace(
        '#include <emissivemap_fragment>',
        'totalEmissiveRadiance += snowStripe * 0.17;',
      )
      .replace(
        '#include <opaque_fragment>',
        `vec2 fromLeftPaw = (vSnowBallWorld.xz - uPawLeft) / vec2(0.12, 0.12);
        vec2 fromRightPaw = (vSnowBallWorld.xz - uPawRight) / vec2(0.12, 0.12);
        float pawContact = exp(-2.5 * dot(fromLeftPaw, fromLeftPaw));
        pawContact += exp(-2.5 * dot(fromRightPaw, fromRightPaw));
        float padContact = 0.0;
        for (int i = 0; i < 6; i++) {
          vec2 delta = (vSnowBallWorld.xz - uContactTips[i].xy) / vec2(0.075, 0.075);
          padContact += uContactTips[i].z * exp(-2.5 * dot(delta, delta));
        }
        outgoingLight *= 1.0 - uBallGrip * (
          0.12 * clamp(pawContact, 0.0, 1.0) + 0.10 * clamp(padContact, 0.0, 1.0)
        );
        #include <opaque_fragment>`,
      );
  };
  material.customProgramCacheKey = () => 'snow-stripes';
  return material;
}

/**
 * Which material a node wears.
 *
 * The body and the coat are bent by the neck weight, so they get the
 * bending material.  The parts of the head are carried by the head's pivot
 * instead, so they must not be bent a second time.
 */
function materialFor(node, materials) {
  if (node.name === 'body') return materials.skin;
  if (node.name === 'coat') return materials.coat;
  if (node.name === 'curl') return materials.curl;
  if (node.name.startsWith('ear_')) return materials.head;
  return materials[node.material] || materials.head;
}

/**
 * A soft round shadow, drawn as a gradient rather than cast by a light.
 *
 * A shadow map leaves a hard edge where its frustum ends, and that edge
 * reads as a grey card lying on the floor.  These are painted gradients
 * instead, so there is nothing hard anywhere.
 */
function softShadowTexture() {
  const size = 128;
  const surface = document.createElement('canvas');
  surface.width = size;
  surface.height = size;
  const context = surface.getContext('2d');
  const gradient = context.createRadialGradient(
    size / 2,
    size / 2,
    2,
    size / 2,
    size / 2,
    size / 2,
  );
  gradient.addColorStop(0, 'rgba(56, 48, 40, 0.85)');
  gradient.addColorStop(0.45, 'rgba(56, 48, 40, 0.42)');
  gradient.addColorStop(0.78, 'rgba(56, 48, 40, 0.12)');
  gradient.addColorStop(1, 'rgba(56, 48, 40, 0)');
  context.fillStyle = gradient;
  context.fillRect(0, 0, size, size);
  const texture = new THREE.CanvasTexture(surface);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

/**
 * Build the scene: the room, the lights, and every mesh in the manifest.
 */
export function createScene(options) {
  const manifest = parseManifest(options.sceneJson);
  const cameraInfo = plateCamera(manifest);
  const geometries = buildGeometries(manifest, decodeBase64(options.sceneBin));
  const nodes = buildNodes(manifest);
  projectMissingUVs(geometries, nodes, cameraInfo);

  const textures = {
    atlas: loadTexture(options.atlasUrl),
    neutral: loadTexture(options.neutralUrl),
    ball: loadTexture(options.ballStripesUrl),
    room: loadTexture(options.roomUrl),
  };
  const materials = makeMaterials(textures);

  const scene = new THREE.Scene();
  if (textures.room) {
    scene.background = textures.room;
    scene.backgroundIntensity = 1;
  }

  // The camera is the plate camera: a level 85 mm lens, Z up and Y away
  // from the viewer, exactly where the plates were taken.
  const camera = new THREE.PerspectiveCamera(cameraInfo.fov, 1, 0.05, 120);
  camera.position.copy(cameraInfo.position);
  camera.up.set(0, 0, 1);
  camera.lookAt(
    cameraInfo.position.clone().add(cameraInfo.forward.clone().multiplyScalar(6)),
  );
  camera.updateProjectionMatrix();

  // The light of the room in the plate: the window behind and to the left
  // throws a warm rim, a broad soft key comes from the front, and the white
  // room bounces a little light back.
  const sun = new THREE.DirectionalLight(0xffdcb0, 1.5);
  sun.position.set(-2.55, 3.1, 3.35);
  sun.target.position.set(0, 0, 1.0);
  scene.add(sun);
  scene.add(sun.target);

  const key = new THREE.DirectionalLight(0xfff4ea, 0.85);
  key.position.set(-1.75, -2.95, 2.55);
  key.target.position.set(0, 0, 1.0);
  scene.add(key);
  scene.add(key.target);

  const bounce = new THREE.DirectionalLight(0xffe9d4, 0.25);
  bounce.position.set(0.15, -1.25, 0.12);
  bounce.target.position.set(0, 0, 0.75);
  scene.add(bounce);
  scene.add(bounce.target);

  scene.add(new THREE.AmbientLight(0xdfe4ee, 0.85));

  // The soft shadows.  There is no shadow map and no catcher: every
  // shadow here is a painted gradient, so nothing has a hard edge.
  const shadowTexture = softShadowTexture();
  const shadowMaterial = opacity =>
    new THREE.MeshBasicMaterial({
      map: shadowTexture,
      transparent: true,
      depthWrite: false,
      opacity,
    });

  // The contact shadow under the animal, wider than its feet.
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(1.72, 1.72), shadowMaterial(0.62));
  ground.position.set(0, -0.08, 0.002);
  ground.renderOrder = 1;
  scene.add(ground);

  // Small floor contacts keep each foot planted within the broader shadow.
  for (const side of [-1, 1]) {
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(0.32, 0.30), shadowMaterial(0.65));
    shadow.position.set(side * 0.38, -0.38, 0.018);
    shadow.renderOrder = 1;
    scene.add(shadow);
  }

  // The ball's own shadow on the floor: it grows and fades as it rises.
  const ballShadow = new THREE.Mesh(
    new THREE.PlaneGeometry(0.4, 0.4),
    shadowMaterial(0.4),
  );
  ballShadow.renderOrder = 2;
  scene.add(ballShadow);

  // The shadow the ball presses into the chest while it is held.
  const chestShadow = new THREE.Mesh(
    new THREE.PlaneGeometry(0.34, 0.34),
    shadowMaterial(0),
  );
  chestShadow.rotation.x = Math.PI / 2;
  chestShadow.renderOrder = 3;
  scene.add(chestShadow);

  // A faint shadow where each arm lies against the body, so the animal
  // does not read as a cut out.
  const armShadows = [-1, 1].map(() => {
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(0.24, 0.24), shadowMaterial(0));
    mesh.rotation.x = Math.PI / 2;
    mesh.renderOrder = 3;
    scene.add(mesh);
    return mesh;
  });

  // Every node of the manifest becomes an object, parented into the group
  // it belongs to.
  const character = new THREE.Group();
  scene.add(character);
  const groups = {
    body: new THREE.Group(),
    head: new THREE.Group(),
    armL: new THREE.Group(),
    armR: new THREE.Group(),
    feet: new THREE.Group(),
    ball: new THREE.Group(),
  };
  // The ball stands on its own, so the animal's breath cannot move it.
  Object.entries(groups).forEach(([name, group]) => {
    if (name === 'ball') scene.add(group);
    else character.add(group);
  });

  const objects = new Map();
  for (const node of nodes) {
    const entry = geometries.get(node.mesh);
    if (!entry) continue;
    const material = materialFor(node, materials);
    const mesh = new THREE.Mesh(entry.geometry, material);
    mesh.name = node.name;
    mesh.position.copy(node.position);
    mesh.quaternion.copy(node.quaternion);
    mesh.scale.copy(node.scale);
    // The coat is a haze of hair over the body; it must not throw a solid
    // shadow of its own.
    mesh.castShadow = node.name !== 'coat';
    mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    const group = groups[node.group] || groups.body;
    group.add(mesh);
    objects.set(node.name, { node, mesh, group: node.group });
  }

  // The lid and the inner ear stay out of the picture until they are
  // needed: the lid only comes down for a blink.
  for (const name of HIDDEN_AT_REST) {
    const entry = objects.get(name);
    if (entry) entry.mesh.visible = false;
  }

  const ball = objects.get('ball');
  if (ball) {
    ball.mesh.castShadow = true;
    ball.mesh.receiveShadow = true;
  }

  const holdCentre = new THREE.Vector3().fromArray(manifest.constants.ballCentre);

  /** Move the painted shadows to where the ball and the paws are now. */
  function updateShadows(ballPosition, ballRadius, paws) {
    // The ball's shadow on the floor grows and fades as it rises.
    const height = Math.max(0, ballPosition.z - ballRadius);
    const lift = Math.min(1, height / 0.9);
    ballShadow.position.set(ballPosition.x, ballPosition.y, 0.004);
    const size = 0.4 + lift * 0.52;
    ballShadow.scale.set(size / 0.4, size / 0.4, 1);
    ballShadow.material.opacity = 0.42 * (1 - lift * 0.6);
    ballShadow.visible = ballPosition.z < 1.1;

    // The shadow the ball presses into the chest while it is held.
    const near = Math.max(0, 1 - ballPosition.distanceTo(holdCentre) / 0.42);
    DEFORM_UNIFORMS.uBallPoint.value.set(ballPosition.x, ballPosition.z);
    DEFORM_UNIFORMS.uBallContact.value = near;
    if (paws && paws[0]) DEFORM_UNIFORMS.uPawLeft.value.set(paws[0].x, paws[0].z);
    if (paws && paws[1]) DEFORM_UNIFORMS.uPawRight.value.set(paws[1].x, paws[1].z);
    chestShadow.position.set(ballPosition.x, -0.412, ballPosition.z);
    chestShadow.material.opacity = 0.36 * near;
    chestShadow.visible = near > 0.02;

    // A faint shadow where each arm lies against the body.
    armShadows.forEach((mesh, index) => {
      const paw = paws && paws[index];
      if (!paw) {
        mesh.visible = false;
        return;
      }
      mesh.position.set(paw.x, paw.y + 0.05, paw.z - 0.01);
      mesh.material.opacity = 0.2;
      mesh.visible = true;
    });
  }

  return {
    manifest,
    camera,
    cameraInfo,
    scene,
    character,
    groups,
    objects,
    materials,
    textures,
    deform: DEFORM_UNIFORMS,
    lights: { sun, key, bounce },
    updateShadows,
  };
}
