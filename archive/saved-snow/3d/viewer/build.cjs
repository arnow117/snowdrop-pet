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
  if (preview) {
    if (scenePreview) {
      const front = path.join(scene, 'preview.png');
      const side = path.join(scene, 'frames', '00.png');
      const frames = Object.fromEntries(Array.from({ length: 25 }, (_, i) => [String(i), i < 6 ? side : front]));
      return { frames, sleep: path.join(scene, 'sleep.png'), wish: path.join(scene, 'wish.png'), positions: Object.fromEntries([...Array.from({ length: 25 }, (_, i) => [String(i).padStart(2, '0'), [.5, .7]]), ['sleep', [.5, .7]], ['wish', [.5, .7]]]) };
    }
    const fixture = process.env.SNOWDROP_PREVIEW_FRAMES
      ? path.resolve(process.env.SNOWDROP_PREVIEW_FRAMES)
      : path.resolve(directory, '../../3d/scene/frames');
    const frames = Object.fromEntries(Array.from({ length: 25 }, (_, i) => [String(i), path.join(fixture, process.env.SNOWDROP_PREVIEW_FRAMES ? `frame_${String(1 + i * 5).padStart(4, '0')}.png` : `${String(i).padStart(2, '0')}.png`)]));
    return { frames, sleep: frames['0'], wish: frames['24'], positions: Object.fromEntries([...Array.from({ length: 25 }, (_, i) => [String(i).padStart(2, '0'), [.5, .7]]), ['sleep', [.5, .7]], ['wish', [.5, .7]]]) };
  }
  const frames = Object.fromEntries(Array.from({ length: 25 }, (_, i) => [String(i), path.join(scene, 'frames', `${String(i).padStart(2, '0')}.png`)]));
  const files = { frames, sleep: path.join(scene, 'sleep.png'), wish: path.join(scene, 'wish.png'), positions: JSON.parse(fs.readFileSync(path.join(scene, 'projections.json'), 'utf8')) };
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

function assemble(files, indexes, quality, width, label) {
  const dimensions = pngDimensions(files.frames['12']);
  const outputWidth = width || dimensions[0];
  const outputHeight = width ? Math.round(width * 9 / 16) : dimensions[1];
  const assets = { width: outputWidth, height: outputHeight, frames: {} };
  indexes.forEach(index => {
    const key = String(index);
    assets.frames[key] = { url: encode(files.frames[key], `${label}-${key}`, quality, width), ball: files.positions[key.padStart(2, '0')] };
  });
  for (const key of ['sleep', 'wish']) {
    assets[key] = { url: encode(files[key], `${label}-${key}`, quality, width), ball: files.positions[key] };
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

const files = sourceFiles();
if (preview) {
  const content = assemble(files, [0, 6, 12, 18, 24], scenePreview ? 76 : 60, scenePreview ? 960 : 640, 'preview');
  const fragment = path.join(directory, 'preview-fragment.html');
  fs.writeFileSync(fragment, content);
  wrap(fragment, path.join(directory, 'preview.html'));
  fs.writeFileSync(path.join(directory, 'preview-standalone.html'), standalone(content));
  console.log(JSON.stringify({ mode: 'temporary preview', bytes: Buffer.byteLength(content), frameCount: 5 }));
} else {
  const allIndexes = Array.from({ length: 25 }, (_, i) => i);
  const full = assemble(files, allIndexes, 90, null, 'full');
  const fullFragment = path.join(directory, 'full-fragment.html');
  fs.writeFileSync(fullFragment, full);
  fs.writeFileSync(path.join(directory, 'full.html'), standalone(full));
  const attempts = [
    { indexes: allIndexes, quality: 76, width: 960 },
    { indexes: allIndexes, quality: 74, width: 960 },
    { indexes: allIndexes, quality: 72, width: 960 },
    { indexes: [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24], quality: 82, width: 960 },
    { indexes: [0, 3, 6, 9, 12, 15, 18, 21, 24], quality: 76, width: 960 },
    { indexes: [0, 4, 8, 12, 16, 20, 24], quality: 65, width: 800 },
    { indexes: [0, 6, 12, 18, 24], quality: 65, width: 800 },
    { indexes: [0, 6, 12, 18, 24], quality: 55, width: 720 }
  ];
  let result = null;
  for (const attempt of attempts) {
    const content = assemble(files, attempt.indexes, attempt.quality, attempt.width, 'compact');
    if (Buffer.byteLength(content) < 1000000) {
      result = { ...attempt, content, bytes: Buffer.byteLength(content) };
      break;
    }
  }
  if (!result) throw new Error('Unable to meet the 1,000,000-byte conversation limit.');
  fs.writeFileSync(finalPath, result.content);
  const localPreview = path.join(directory, 'final-preview.html');
  wrap(finalPath, localPreview);
  console.log(JSON.stringify({ mode: 'final', bytes: result.bytes, frameCount: result.indexes.length, indexes: result.indexes, quality: result.quality, width: result.width, fullBytes: Buffer.byteLength(full), fullFrameCount: 25, fullDimensions: pngDimensions(files.frames['12']) }));
}
