const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const directory = __dirname;
const scene = path.resolve(directory, '../scene');
const build = path.join(directory, '.build');
const template = fs.readFileSync(path.join(directory, 'template.html'), 'utf8');
const marker = '__SNOW_ASSETS__';

fs.mkdirSync(build, { recursive: true });
if (template.split(marker).length !== 2) throw new Error('The template must contain exactly one asset marker.');

function pngDimensions(file) {
  const buffer = fs.readFileSync(file);
  if (buffer.subarray(1, 4).toString() !== 'PNG') throw new Error(`Not a PNG file: ${file}`);
  return [buffer.readUInt32BE(16), buffer.readUInt32BE(20)];
}

function sourceFiles() {
  const frames = Object.fromEntries(Array.from({ length: 25 }, (_, i) => [String(i), path.join(scene, 'frames', `${String(i).padStart(2, '0')}.png`)]));
  const files = { frames, sleep: path.join(scene, 'sleep.png'), wish: path.join(scene, 'wish.png'), positions: JSON.parse(fs.readFileSync(path.join(scene, 'projections.json'), 'utf8')) };
  const all = [...Object.values(frames), files.sleep, files.wish];
  const dimensions = pngDimensions(all[0]);
  if (Math.abs(dimensions[0] / dimensions[1] - 4 / 3) > .002) throw new Error('Scene frames must be 4:3.');
  all.forEach(file => {
    const size = pngDimensions(file);
    if (size[0] !== dimensions[0] || size[1] !== dimensions[1]) throw new Error(`Mismatched scene dimensions: ${file}`);
  });
  for (const key of [...Array.from({ length: 25 }, (_, i) => String(i).padStart(2, '0')), 'sleep', 'wish']) {
    const ball = files.positions[key];
    if (!Array.isArray(ball) || ball.length !== 2 || ball.some(value => !Number.isFinite(value) || value < 0 || value > 1)) throw new Error(`Invalid ball projection: ${key}`);
  }
  const candidates = [path.join(scene, 'motion', 'hello'), path.resolve(directory, '../motion/hello')];
  const motionDirectory = candidates.find(candidate => fs.existsSync(candidate));
  files.hello = {};
  files.helloStatus = 'unavailable';
  if (motionDirectory) {
    const motionFrames = Array.from({ length: 12 }, (_, index) => path.join(motionDirectory, `${String(index).padStart(2, '0')}.png`));
    const complete = motionFrames.every(file => fs.existsSync(file));
    const motionDimensions = complete ? pngDimensions(motionFrames[0]) : null;
    if (complete && Math.abs(motionDimensions[0] / motionDimensions[1] - 4 / 3) < .002 && motionFrames.every(file => {
      const size = pngDimensions(file);
      return size[0] === motionDimensions[0] && size[1] === motionDimensions[1];
    })) {
      files.hello = Object.fromEntries(motionFrames.map((file, index) => [String(index), file]));
      files.helloStatus = 'available';
    } else {
      files.helloStatus = 'incomplete or dimensions differ';
    }
  }
  const rollFrames = Array.from({ length: 8 }, (_, index) => path.join(scene, 'motion', 'roll', `${String(index).padStart(2, '0')}.png`));
  const rollComplete = rollFrames.every(file => fs.existsSync(file));
  const rollDimensions = rollComplete ? pngDimensions(rollFrames[0]) : null;
  files.roll = {};
  files.rollStatus = 'unavailable or incomplete';
  if (rollComplete && Math.abs(rollDimensions[0] / rollDimensions[1] - 4 / 3) < .002 && rollFrames.every(file => {
    const size = pngDimensions(file);
    return size[0] === rollDimensions[0] && size[1] === rollDimensions[1];
  })) {
    files.roll = Object.fromEntries(rollFrames.map((file, index) => [String(index), file]));
    files.rollStatus = 'available';
  }
  return files;
}

function encode(file, label, quality, width) {
  const destination = path.join(build, `${label}.webp`);
  const args = ['-quiet', '-mt', '-q', String(quality)];
  if (width) args.push('-resize', String(width), '0');
  args.push(file, '-o', destination);
  execFileSync((process.env.CWEBP || 'cwebp'), args, { stdio: 'inherit' });
  return `data:image/webp;base64,${fs.readFileSync(destination).toString('base64')}`;
}

function assemble(files, indexes, quality, width, label, focusQuality = quality, stillQuality = quality, helloIndexes = [], rollIndexes = []) {
  const dimensions = pngDimensions(files.frames['12']);
  const outputWidth = width || dimensions[0];
  const outputHeight = width ? Math.round(width * 3 / 4) : dimensions[1];
  const assets = { width: outputWidth, height: outputHeight, frames: {} };
  indexes.forEach(index => {
    const key = String(index);
    const frameQuality = index === 12 ? focusQuality : quality;
    assets.frames[key] = { url: encode(files.frames[key], `${label}-${key}`, frameQuality, width), ball: files.positions[key.padStart(2, '0')] };
  });
  for (const key of ['sleep', 'wish']) {
    assets[key] = { url: encode(files[key], `${label}-${key}`, stillQuality, width), ball: files.positions[key] };
  }
  if (helloIndexes.length) {
    assets.hello = {};
    helloIndexes.forEach(index => {
      const key = String(index);
      assets.hello[key] = { url: encode(files.hello[key], `${label}-hello-${key}`, quality, width) };
    });
  }
  if (rollIndexes.length) {
    assets.roll = {};
    rollIndexes.forEach(index => {
      const key = String(index);
      assets.roll[key] = { url: encode(files.roll[key], `${label}-roll-${key}`, quality, width) };
    });
  }
  return template.replace(marker, JSON.stringify(assets));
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
    main { width: min(100%, 1200px); padding: 16px; margin: auto; }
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
  const motionIndexes = files.helloStatus === 'available' ? [1, 3, 5, 7, 9, 11] : [];
  const attempts = [
    ...(motionIndexes.length ? [
      { quality: 75, focusQuality: 90, stillQuality: 85, width: 960, helloIndexes: motionIndexes },
      { quality: 70, focusQuality: 90, stillQuality: 85, width: 960, helloIndexes: motionIndexes },
      { quality: 64, focusQuality: 88, stillQuality: 83, width: 960, helloIndexes: motionIndexes },
      { quality: 64, focusQuality: 88, stillQuality: 83, width: 900, helloIndexes: motionIndexes }
    ] : []),
    { quality: 75, focusQuality: 90, stillQuality: 85, width: 960, helloIndexes: [] },
    { quality: 72, focusQuality: 90, stillQuality: 85, width: 960, helloIndexes: [] },
    { quality: 68, focusQuality: 90, stillQuality: 85, width: 960, helloIndexes: [] },
    { quality: 64, focusQuality: 88, stillQuality: 83, width: 960, helloIndexes: [] },
    { quality: 70, focusQuality: 90, stillQuality: 85, width: 900, helloIndexes: [] },
    { quality: 60, focusQuality: 85, stillQuality: 80, width: 900, helloIndexes: [] },
    { quality: 55, focusQuality: 80, stillQuality: 78, width: 800, helloIndexes: [] },
    { quality: 45, focusQuality: 75, stillQuality: 75, width: 800, helloIndexes: [] },
    { quality: 45, focusQuality: 75, stillQuality: 75, width: 720, helloIndexes: [] },
    { quality: 40, focusQuality: 72, stillQuality: 72, width: 640, helloIndexes: [] }
  ];
  for (const attempt of attempts) {
    const content = assemble(files, indexes, attempt.quality, attempt.width, 'compact', attempt.focusQuality, attempt.stillQuality, attempt.helloIndexes);
    if (Buffer.byteLength(content) < 1000000) {
      return { ...attempt, indexes, content, bytes: Buffer.byteLength(content) };
    }
  }
  throw new Error('Unable to fit all 25 views within the 1,000,000-byte conversation limit.');
}

const files = sourceFiles();
{
  const allIndexes = Array.from({ length: 25 }, (_, i) => i);
  const fullHello = files.helloStatus === 'available' ? Array.from({ length: 12 }, (_, index) => index) : [];
  const fullRoll = files.rollStatus === 'available' ? Array.from({ length: 8 }, (_, index) => index) : [];
  const full = assemble(files, allIndexes, 90, null, 'full', 90, 90, fullHello, fullRoll);
  const fullFragment = path.join(directory, 'full-fragment.html');
  fs.writeFileSync(fullFragment, full);
  fs.writeFileSync(path.join(directory, 'full.html'), standalone(full));
  console.log(JSON.stringify({ mode: 'offline-3d', helloStatus: files.helloStatus, rollStatus: files.rollStatus, fullBytes: Buffer.byteLength(full), fullFrameCount: 25, fullHelloCount: fullHello.length, fullRollCount: fullRoll.length, fullDimensions: pngDimensions(files.frames['12']) }));
}
