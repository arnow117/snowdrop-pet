const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const directory = __dirname;
const scene = path.resolve(directory, '../scene');
const build = path.join(directory, '.build');
const template = fs.readFileSync(path.join(directory, 'template.html'), 'utf8');
// Optional historical iframe renderer, supplied by the local environment.
const renderer = process.env.SNOWDROP_RENDERER;
const python = process.env.PYTHON || 'python3';
const finalPath = path.join(directory, 'final-fragment.html');
const scenePreview = process.argv.includes('--scene-preview');
const preview = process.argv.includes('--preview') || scenePreview;
const marker = '__SNOW_ASSETS__';

fs.mkdirSync(build, { recursive: true });
if (template.split(marker).length !== 2) throw new Error('The template must contain exactly one asset marker.');

function pngDimensions(file) {
  const buffer = fs.readFileSync(file);
  if (buffer.subarray(1, 4).toString() !== 'PNG') throw new Error(`Not a PNG file: ${file}`);
  return [buffer.readUInt32BE(16), buffer.readUInt32BE(20)];
}

function sourceFiles() {
  if (preview && !scenePreview) {
    const fixture = process.env.SNOWDROP_PREVIEW_FRAMES
      ? path.resolve(process.env.SNOWDROP_PREVIEW_FRAMES)
      : path.resolve(directory, '../../3d/scene/frames');
    const frames = Object.fromEntries(Array.from({ length: 25 }, (_, i) => [String(i), path.join(fixture, process.env.SNOWDROP_PREVIEW_FRAMES ? `frame_${String(1 + i * 5).padStart(4, '0')}.png` : `${String(i).padStart(2, '0')}.png`)]));
    return { frames, sleep: frames['0'], wish: frames['24'], positions: Object.fromEntries([...Array.from({ length: 25 }, (_, i) => [String(i).padStart(2, '0'), [.5, .7]]), ['sleep', [.5, .7]], ['wish', [.5, .7]]]) };
  }
  const source = scenePreview ? path.resolve(directory, '../../3d/scene') : scene;
  const frames = Object.fromEntries(Array.from({ length: 25 }, (_, i) => [String(i), path.join(source, 'frames', `${String(i).padStart(2, '0')}.png`)]));
  const files = { frames, sleep: path.join(source, 'sleep.png'), wish: path.join(source, 'wish.png'), positions: JSON.parse(fs.readFileSync(path.join(source, 'projections.json'), 'utf8')) };
  const all = [...Object.values(frames), files.sleep, files.wish];
  const dimensions = pngDimensions(all[0]);
  if (Math.abs(dimensions[0] / dimensions[1] - 16 / 9) > .002) throw new Error('Scene frames must be 16:9.');
  all.forEach(file => {
    const size = pngDimensions(file);
    if (size[0] !== dimensions[0] || size[1] !== dimensions[1]) throw new Error(`Mismatched scene dimensions: ${file}`);
  });
  for (const key of [...Array.from({ length: 25 }, (_, i) => String(i).padStart(2, '0')), 'sleep', 'wish']) {
    const ball = files.positions[key];
    if (!Array.isArray(ball) || ball.length !== 2 || ball.some(value => !Number.isFinite(value) || value < 0 || value > 1)) throw new Error(`Invalid ball projection: ${key}`);
  }
  return files;
}

function encode(file, label, quality, width) {
  const destination = path.join(build, `${label}.webp`);
  const args = ['-quiet', '-mt', '-q', String(quality)];
  if (width) args.push('-resize', String(width), preview ? String(Math.round(width * 9 / 16)) : '0');
  args.push(file, '-o', destination);
  execFileSync((process.env.CWEBP || 'cwebp'), args, { stdio: 'inherit' });
  return `data:image/webp;base64,${fs.readFileSync(destination).toString('base64')}`;
}

function assemble(files, indexes, quality, width, label, focusQuality = quality, stillQuality = quality) {
  const dimensions = pngDimensions(files.frames['12']);
  const outputWidth = width || dimensions[0];
  const outputHeight = width ? Math.round(width * 9 / 16) : dimensions[1];
  const assets = { width: outputWidth, height: outputHeight, frames: {} };
  indexes.forEach(index => {
    const key = String(index);
    const frameQuality = index === 12 ? focusQuality : quality;
    assets.frames[key] = { url: encode(files.frames[key], `${label}-${key}`, frameQuality, width), ball: files.positions[key.padStart(2, '0')] };
  });
  for (const key of ['sleep', 'wish']) {
    assets[key] = { url: encode(files[key], `${label}-${key}`, stillQuality, width), ball: files.positions[key] };
  }
  return template.replace(marker, JSON.stringify(assets));
}

function wrap(fragment, output) {
  if (!renderer) throw new Error('Set SNOWDROP_RENDERER to the optional historical render.py path.');
  execFileSync(python, [renderer, '--force', fragment, output], { stdio: 'inherit' });
}

function standalone(content) {
  return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>替你留了一场雪</title>
  <style>
    :root { color-scheme: dark; --font-size-base: 16px; }
    * { box-sizing: border-box; }
    body { margin: 0; background: #111725; color: #f4f2ef; font-family: system-ui, sans-serif; }
    main { width: min(100%, 1152px); padding: 16px; margin: auto; }
    .viz-row, .viz-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
    .btn, .form-control { font: inherit; border-radius: 8px; border: 1px solid #697080; background: #252e40; color: #f4f2ef; padding: 9px 14px; }
    .btn { cursor: pointer; }
    .btn-primary { background: #e9e4d9; color: #172030; border-color: #e9e4d9; }
    .form-range { accent-color: #e9e4d9; }
    .text-small { font-size: 14px; }
    .text-muted { color: #c0c5cc; }
    [hidden] { display: none !important; }
  </style>
</head>
<body><main>
${content}
</main></body></html>`;
}

function compact(files) {
  const indexes = Array.from({ length: 25 }, (_, i) => i);
  const attempts = [
    { quality: 75, focusQuality: 90, stillQuality: 85, width: 960 },
    { quality: 72, focusQuality: 90, stillQuality: 85, width: 960 },
    { quality: 68, focusQuality: 90, stillQuality: 85, width: 960 },
    { quality: 64, focusQuality: 88, stillQuality: 83, width: 960 },
    { quality: 70, focusQuality: 90, stillQuality: 85, width: 900 },
    { quality: 60, focusQuality: 85, stillQuality: 80, width: 900 },
    { quality: 55, focusQuality: 80, stillQuality: 78, width: 800 },
    { quality: 45, focusQuality: 75, stillQuality: 75, width: 800 }
  ];
  for (const attempt of attempts) {
    const content = assemble(files, indexes, attempt.quality, attempt.width, 'compact', attempt.focusQuality, attempt.stillQuality);
    if (Buffer.byteLength(content) < 1000000) {
      return { ...attempt, indexes, content, bytes: Buffer.byteLength(content) };
    }
  }
  throw new Error('Unable to fit all 25 views within the 1,000,000-byte conversation limit.');
}

const files = sourceFiles();
if (preview) {
  const result = scenePreview ? compact(files) : { content: assemble(files, [0, 6, 12, 18, 24], 60, 640, 'preview'), indexes: [0, 6, 12, 18, 24] };
  const content = result.content;
  const fragment = path.join(directory, 'preview-fragment.html');
  fs.writeFileSync(fragment, content);
  wrap(fragment, path.join(directory, 'preview.html'));
  fs.writeFileSync(path.join(directory, 'preview-standalone.html'), standalone(content));
  const { content: ignored, ...metrics } = result;
  console.log(JSON.stringify({ mode: 'temporary preview', ...metrics, bytes: Buffer.byteLength(content), frameCount: result.indexes.length }));
} else {
  const allIndexes = Array.from({ length: 25 }, (_, i) => i);
  const full = assemble(files, allIndexes, 90, null, 'full');
  const fullFragment = path.join(directory, 'full-fragment.html');
  fs.writeFileSync(fullFragment, full);
  fs.writeFileSync(path.join(directory, 'full.html'), standalone(full));
  const result = compact(files);
  fs.writeFileSync(finalPath, result.content);
  const localPreview = path.join(directory, 'final-preview.html');
  wrap(finalPath, localPreview);
  console.log(JSON.stringify({ mode: 'final', bytes: result.bytes, frameCount: result.indexes.length, indexes: result.indexes, quality: result.quality, focusQuality: result.focusQuality, stillQuality: result.stillQuality, width: result.width, fullBytes: Buffer.byteLength(full), fullFrameCount: 25, fullDimensions: pngDimensions(files.frames['12']) }));
}
