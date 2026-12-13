/*
 * Build the offline client.
 *
 *   node build.cjs
 *
 * Reads the exported scene from ../web/assets and writes a single
 * self-contained index.html next to this file.  The result runs from a
 * double click: no network, no local server, no module loading.
 *
 * The assets are inlined rather than fetched, because a file:// page cannot
 * read sibling files.  scene.bin travels as base64 and is decoded in the
 * browser; the images travel as data URLs.
 */

const fs = require('fs');
const path = require('path');

const root = __dirname;
const appDir = path.join(root, 'app');
const assetDir = path.join(root, '..', 'web', 'assets');

// Resolve dependencies from this repository, with an optional override.
const fallback = path.resolve(
  root,
  '../../../../node_modules',
);
const nodeModules = process.env.SNOWDROP_NODE_MODULES || fallback;

let esbuild;
try {
  esbuild = require('esbuild');
} catch (_) {
  esbuild = require(path.join(nodeModules, 'esbuild'));
}

const EMPTY_SCENE = {
  camera: {
    position: [0, -6, 1.038],
    forward: [0, 1, 0],
    right: [1, 0, 0],
    up: [0, 0, 1],
    lens: 85,
    sensor: 36,
    resolution: 1024,
    fov: 23.932,
  },
  meshes: {},
  nodes: [],
  textures: {
    atlas: 'atlas.png',
    ball: 'ball_stripes.png',
    room: 'room-clear.png',
    neutral: 'neutral.png',
  },
  constants: {
    headPivot: [0, -0.03, 1.03],
    headTiltAngle: 0.24,
    headTiltPitch: 0.085,
    neckBlendLow: 0.78,
    neckBlendHigh: 1.105,
    ballRadius: 0.2101,
    ballCentre: [0.0115, -0.59, 0.6081],
    ballTiltCentre: [0.163, -0.601, 0.702],
    shoulder: { '-1': [-0.47, -0.02, 0.76], 1: [0.47, -0.02, 0.76] },
    fingerSweep: [0.5, 0.58, 0.49],
    fingerRise: [-0.27, 0, 0.27],
    eyes: [],
    furLength: 0.012,
    characterHeight: 1.7,
  },
};

function readAsset(name) {
  const file = path.join(assetDir, name);
  if (!fs.existsSync(file)) return null;
  return fs.readFileSync(file);
}

function dataUrl(buffer, mime) {
  return `data:${mime};base64,${buffer.toString('base64')}`;
}

function loadAssets() {
  const manifestBuffer = readAsset('scene.json');
  let sceneJson = JSON.stringify(EMPTY_SCENE);
  if (manifestBuffer) {
    sceneJson = manifestBuffer.toString('utf8');
  } else {
    console.warn(`[build] ${path.join(assetDir, 'scene.json')} is missing; embedding an empty scene.`);
  }

  const binBuffer = readAsset('scene.bin');
  if (!binBuffer) {
    console.warn(`[build] ${path.join(assetDir, 'scene.bin')} is missing; embedding an empty mesh buffer.`);
  }
  const sceneBin = binBuffer ? binBuffer.toString('base64') : '';

  const atlasBuffer = readAsset('atlas.png');
  if (!atlasBuffer) console.warn('[build] atlas.png is missing; the character will be untextured.');

  const neutralBuffer = readAsset('neutral.png');
  if (!neutralBuffer) console.warn('[build] neutral.png is missing; the arms will be untextured.');

  const roomBuffer = readAsset('room-clear.png');
  if (!roomBuffer) console.warn('[build] room-clear.png is missing; the room will be empty.');

  const ballBuffer = readAsset('ball_stripes.png');
  if (!ballBuffer) console.warn('[build] ball_stripes.png is missing; the ball keeps its analytic stripes.');

  return {
    sceneJson,
    sceneBin,
    atlasUrl: atlasBuffer ? dataUrl(atlasBuffer, 'image/png') : '',
    neutralUrl: neutralBuffer ? dataUrl(neutralBuffer, 'image/png') : '',
    roomUrl: roomBuffer ? dataUrl(roomBuffer, 'image/png') : '',
    ballStripesUrl: ballBuffer ? dataUrl(ballBuffer, 'image/png') : '',
  };
}

function assetsPlugin(assets) {
  return {
    name: 'snow-assets',
    setup(build) {
      build.onResolve({ filter: /^snow-assets$/ }, args => ({ path: args.path, namespace: 'snow-assets' }));
      build.onLoad({ filter: /.*/, namespace: 'snow-assets' }, () => ({
        contents: [
          `export const sceneJson = ${JSON.stringify(assets.sceneJson)};`,
          `export const sceneBin = ${JSON.stringify(assets.sceneBin)};`,
          `export const atlasUrl = ${JSON.stringify(assets.atlasUrl)};`,
          `export const neutralUrl = ${JSON.stringify(assets.neutralUrl)};`,
          `export const roomUrl = ${JSON.stringify(assets.roomUrl)};`,
          `export const ballStripesUrl = ${JSON.stringify(assets.ballStripesUrl)};`,
        ].join('\n'),
        loader: 'js',
      }));
    },
  };
}

(async () => {
  const assets = loadAssets();
  const result = await esbuild.build({
    entryPoints: [path.join(appDir, 'main.js')],
    bundle: true,
    write: false,
    format: 'iife',
    platform: 'browser',
    target: ['chrome100', 'safari15'],
    nodePaths: [nodeModules],
    plugins: [assetsPlugin(assets)],
    loader: { '.png': 'dataurl', '.jpg': 'dataurl', '.jpeg': 'dataurl', '.webp': 'dataurl' },
  });

  const html = fs.readFileSync(path.join(appDir, 'index.html'), 'utf8');
  const css = fs.readFileSync(path.join(appDir, 'style.css'), 'utf8');
  // The licence travels with the library it covers.
  const licensePath = path.join(nodeModules, 'three', 'LICENSE');
  const license = fs.existsSync(licensePath)
    ? fs.readFileSync(licensePath, 'utf8')
    : 'three.js is used under the MIT licence; see the three.js project.';
  const js = result.outputFiles[0].text.replace(/<\/script/gi, '<\\/script');

  const output = html
    .replace('<!doctype html>', () => `<!doctype html>\n<!--\n${license}\n-->`)
    .replace('/* STYLES */', () => css)
    .replace('/* SCRIPT */', () => js);

  const target = path.join(root, 'index.html');
  fs.writeFileSync(target, output);
  const megabytes = (Buffer.byteLength(output) / (1024 * 1024)).toFixed(1);
  console.log(`Built ${target} (${megabytes} MB)`);
})().catch(error => {
  console.error(error);
  process.exit(1);
});
