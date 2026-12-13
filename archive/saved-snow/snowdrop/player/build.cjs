#!/usr/bin/env node
'use strict';

/**
 * Build the single file desk pet player.
 *
 * Reads the rendered scene from ../scene, encodes every frame to webp and
 * inlines the result into one self contained HTML document. The output has
 * no network dependency at all: every frame travels as a data URI.
 *
 *   node build.cjs                       build from ../scene
 *   node build.cjs --scene <dir>         build from another scene
 *   node build.cjs --out <file>          write somewhere else
 *   node build.cjs --width 960           frame width in pixels
 *   node build.cjs --quality 74          webp quality
 *   node build.cjs --check               validate the scene, write nothing
 */

const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const HERE = __dirname;
const SRC = path.join(HERE, 'src');
const TEMPLATE = path.join(SRC, 'template.html');
const ASSET_MARKER = '__SNOW_ASSETS__';
const BUNDLE_MARKER = '__SNOW_BUNDLE__';
const CWEBP = process.env.CWEBP || 'cwebp';

/** Source modules, concatenated in dependency order. */
const MODULES = [
  'core/state.js',
  'core/actions.js',
  'core/hotspots.js',
  'core/input.js',
  'render/renderer.js',
  'audio/chime.js',
  'main.js',
];

/** Rendered motion sequences the scene may provide. */
const MOTION_NAMES = ['hello', 'idle', 'blink', 'nap', 'roll', 'chime'];

const MOTION_DEFAULTS = {
  hello: { fps: 10 },
  idle: { fps: 6 },
  blink: { fps: 14 },
  nap: { fps: 8 },
  roll: { fps: 12 },
  chime: { fps: 10 },
};

const FRAME_COUNT = 25;

function parseArguments(argv) {
  const options = {
    scene: path.resolve(HERE, '../scene'),
    out: path.join(HERE, 'companion.html'),
    width: 960,
    quality: 74,
    check: false,
  };
  for (let index = 0; index < argv.length; index += 1) {
    const argument = argv[index];
    const next = () => {
      const value = argv[index + 1];
      if (value === undefined) throw new Error(`Missing value for ${argument}`);
      index += 1;
      return value;
    };
    switch (argument) {
      case '--scene':
        options.scene = path.resolve(next());
        break;
      case '--out':
        options.out = path.resolve(next());
        break;
      case '--width':
        options.width = Number.parseInt(next(), 10);
        break;
      case '--quality':
        options.quality = Number.parseInt(next(), 10);
        break;
      case '--check':
        options.check = true;
        break;
      case '--help':
      case '-h':
        options.help = true;
        break;
      default:
        throw new Error(`Unknown argument: ${argument}`);
    }
  }
  if (!Number.isFinite(options.width) || options.width < 64) {
    throw new Error('--width must be a number of pixels of at least 64.');
  }
  if (!Number.isFinite(options.quality) || options.quality < 1 || options.quality > 100) {
    throw new Error('--quality must be between 1 and 100.');
  }
  return options;
}

function pngSize(file) {
  const buffer = fs.readFileSync(file);
  if (buffer.length < 24 || buffer.subarray(1, 4).toString() !== 'PNG') {
    throw new Error(`Not a PNG file: ${file}`);
  }
  return { width: buffer.readUInt32BE(16), height: buffer.readUInt32BE(20) };
}

function naturalCompare(left, right) {
  return left.localeCompare(right, 'en', { numeric: true, sensitivity: 'base' });
}

function listPngs(directory) {
  if (!fs.existsSync(directory)) return [];
  return fs
    .readdirSync(directory)
    .filter((name) => name.toLowerCase().endsWith('.png'))
    .sort(naturalCompare)
    .map((name) => path.join(directory, name));
}

function readProjections(scene) {
  const file = path.join(scene, 'projections.json');
  if (!fs.existsSync(file)) {
    throw new Error(`Missing ball projections: ${file}`);
  }
  const raw = JSON.parse(fs.readFileSync(file, 'utf8'));
  const keys = [];
  for (let index = 0; index < FRAME_COUNT; index += 1) keys.push(String(index).padStart(2, '0'));
  keys.push('sleep', 'wish');
  for (const key of keys) {
    const value = raw[key];
    if (
      !Array.isArray(value) ||
      value.length !== 2 ||
      value.some((entry) => !Number.isFinite(entry) || entry < 0 || entry > 1)
    ) {
      throw new Error(`Invalid ball projection for "${key}" in ${file}`);
    }
  }
  return raw;
}

/**
 * Collect every frame the player needs.
 *
 * Missing required frames are reported together so one build run tells the
 * whole story instead of one file at a time.
 */
function collectScene(scene) {
  const missing = [];
  const frames = {};
  const sizes = [];

  for (let index = 0; index < FRAME_COUNT; index += 1) {
    const key = String(index).padStart(2, '0');
    const file = path.join(scene, 'frames', `${key}.png`);
    if (!fs.existsSync(file)) {
      missing.push(path.relative(scene, file));
      continue;
    }
    frames[key] = file;
    sizes.push({ file, size: pngSize(file) });
  }

  const states = {};
  for (const key of ['sleep', 'wish']) {
    const file = path.join(scene, `${key}.png`);
    if (!fs.existsSync(file)) {
      missing.push(path.relative(scene, file));
      continue;
    }
    states[key] = file;
    sizes.push({ file, size: pngSize(file) });
  }

  if (missing.length) {
    throw new Error(
      `The scene is not finished yet. Missing ${missing.length} file(s):\n  ${missing.join('\n  ')}`,
    );
  }

  const reference = sizes[0].size;
  for (const entry of sizes) {
    if (entry.size.width !== reference.width || entry.size.height !== reference.height) {
      throw new Error(
        `Frame size mismatch: ${entry.file} is ${entry.size.width}x${entry.size.height}, expected ${reference.width}x${reference.height}.`,
      );
    }
  }
  const ratio = reference.width / reference.height;
  if (Math.abs(ratio - 4 / 3) > 0.002) {
    throw new Error(`The scene must be 4:3, found ${reference.width}x${reference.height}.`);
  }

  const motions = {};
  for (const name of MOTION_NAMES) {
    const files = listPngs(path.join(scene, 'motion', name));
    if (!files.length) continue;
    motions[name] = files;
  }

  return { frames, states, motions, size: reference };
}

function readMotionSettings(scene) {
  const file = path.join(scene, 'motion.json');
  if (!fs.existsSync(file)) return {};
  const raw = JSON.parse(fs.readFileSync(file, 'utf8'));
  return raw && typeof raw === 'object' ? raw : {};
}

function encodeWebp(source, label, quality, width) {
  const args = ['-quiet', '-mt', '-q', String(quality)];
  if (width) args.push('-resize', String(width), '0');
  args.push(source, '-o', '-');
  const bytes = execFileSync(CWEBP, args, {
    stdio: ['ignore', 'pipe', 'pipe'],
    maxBuffer: 32 * 1024 * 1024,
  });
  return `data:image/webp;base64,${bytes.toString('base64')}`;
}

/**
 * Turn the ES modules into one classic script.
 *
 * The sources stay readable ES modules for Node and the tests; the player
 * needs a single inline script, so the import and export keywords are
 * stripped here and the result is wrapped in one function scope.
 */
function bundleSources() {
  const parts = MODULES.map((name) => {
    const code = fs.readFileSync(path.join(SRC, name), 'utf8');
    const stripped = code
      .replace(/^\s*import\s+[^;]*?from\s+['"][^'"]+['"];?\s*$/gm, '')
      .replace(/^\s*export\s+(?=(?:const|let|var|function|class|async)\b)/gm, '')
      .replace(/^\s*export\s*\{[^}]*\};?\s*$/gm, '');
    if (/^\s*(?:import|export)\b/m.test(stripped)) {
      throw new Error(`Unsupported module syntax left in ${name}. Keep imports and exports on single lines.`);
    }
    return `/* ---- src/${name} ---- */\n${stripped.trim()}\n`;
  });
  return `(function () {\n'use strict';\n${parts.join('\n')}\n})();`;
}

function build(options) {
  if (!fs.existsSync(CWEBP)) {
    throw new Error(`cwebp was not found at ${CWEBP}. Install webp or set CWEBP to its path.`);
  }
  if (!fs.existsSync(TEMPLATE)) throw new Error(`Missing template: ${TEMPLATE}`);

  const template = fs.readFileSync(TEMPLATE, 'utf8');
  for (const marker of [ASSET_MARKER, BUNDLE_MARKER]) {
    if (template.split(marker).length !== 2) {
      throw new Error(`The template must contain exactly one ${marker} marker.`);
    }
  }

  const scene = collectScene(options.scene);
  const projections = readProjections(options.scene);
  const motionSettings = readMotionSettings(options.scene);

  if (options.check) {
    return {
      source: options.scene,
      frames: Object.keys(scene.frames).length,
      states: Object.keys(scene.states),
      motions: Object.fromEntries(
        Object.entries(scene.motions).map(([name, files]) => [name, files.length]),
      ),
    };
  }

  const assets = {
    version: 1,
    source: path.basename(options.scene),
    width: options.width,
    height: Math.round((options.width * scene.size.height) / scene.size.width),
    frames: {},
    sleep: null,
    wish: null,
    motions: {},
  };

  for (const [key, file] of Object.entries(scene.frames)) {
    assets.frames[key] = {
      url: encodeWebp(file, `frame-${key}`, options.quality, options.width),
      ball: projections[key],
    };
  }
  for (const [key, file] of Object.entries(scene.states)) {
    assets[key] = {
      url: encodeWebp(file, key, options.quality, options.width),
      ball: projections[key],
    };
  }
  for (const [name, files] of Object.entries(scene.motions)) {
    const settings = motionSettings[name] || {};
    assets.motions[name] = {
      fps: settings.fps || MOTION_DEFAULTS[name].fps,
      frames: files.map((file, index) => ({
        url: encodeWebp(file, `${name}-${String(index).padStart(2, '0')}`, options.quality, options.width),
      })),
    };
  }

  const missingMotions = MOTION_NAMES.filter((name) => !assets.motions[name]);
  assets.missing = missingMotions;

  const bundle = bundleSources();
  const document = template
    .replace(ASSET_MARKER, JSON.stringify(assets))
    .replace(BUNDLE_MARKER, bundle);

  const bytes = Buffer.byteLength(document);
  const report = {
    output: options.out,
    bytes,
    source: options.scene,
    width: assets.width,
    height: assets.height,
    quality: options.quality,
    frames: Object.keys(assets.frames).length,
    states: Object.keys(scene.states),
    motions: Object.fromEntries(
      Object.entries(assets.motions).map(([name, motion]) => [name, motion.frames.length]),
    ),
    missingMotions,
  };

  if (!options.check) {
    fs.writeFileSync(options.out, document);
  }
  return report;
}

function main() {
  let options;
  try {
    options = parseArguments(process.argv.slice(2));
  } catch (error) {
    process.stderr.write(`${error.message}\n`);
    process.exitCode = 2;
    return;
  }
  if (options.help) {
    process.stdout.write(
      [
        'Usage: node build.cjs [options]',
        '',
        '  --scene <dir>     scene directory (default ../scene)',
        '  --out <file>      output document (default ./companion.html)',
        '  --width <px>      frame width in pixels (default 960)',
        '  --quality <q>     webp quality 1..100 (default 74)',
        '  --check           validate the scene without writing',
        '',
      ].join('\n'),
    );
    return;
  }
  try {
    const report = build(options);
    process.stdout.write(`${JSON.stringify(report, null, 2)}\n`);
  } catch (error) {
    process.stderr.write(`${error.message}\n`);
    process.exitCode = 1;
  }
}

if (require.main === module) main();

module.exports = { build, collectScene, bundleSources, parseArguments };
