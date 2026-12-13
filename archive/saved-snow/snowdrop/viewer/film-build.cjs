const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const directory = __dirname;
const portrait = path.resolve(directory, '../portrait');
const output = path.join(directory, 'film-fragment.html');
// Optional historical iframe renderer, supplied by the local environment.
const renderer = process.env.SNOWDROP_RENDERER;
const python = process.env.PYTHON || 'python3';
const template = fs.readFileSync(path.join(directory, 'film-template.html'), 'utf8');
const names = ['attention', 'greet', 'play'];
if (!renderer) throw new Error('Set SNOWDROP_RENDERER to the optional historical render.py path.');
if (template.split('__FILM_ASSETS__').length !== 2) throw new Error('Expected one asset marker.');

function execute(command, args) {
  execFileSync(command, args, { stdio: 'inherit' });
}

const input = Object.fromEntries(names.map(name => [name, path.join(portrait, `${name}.mp4`)]));
names.forEach(name => {
  if (!fs.existsSync(input[name])) throw new Error(`Missing source clip: ${name}`);
});
const posterPng = path.join(directory, 'film-poster.png');
const posterWebp = path.join(directory, 'film-poster.webp');
execute((process.env.FFMPEG || 'ffmpeg'), ['-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', input.attention, '-vf', 'scale=480:480:flags=lanczos', '-frames:v', '1', posterPng]);
execute((process.env.CWEBP || 'cwebp'), ['-quiet', '-q', '55', posterPng, '-o', posterWebp]);
const poster = `data:image/webp;base64,${fs.readFileSync(posterWebp).toString('base64')}`;
const profiles = [
  { width: 720, crf: 25 },
  { width: 720, crf: 26 },
  { width: 720, crf: 27 },
  { width: 640, crf: 25 },
  { width: 640, crf: 26 },
  { width: 640, crf: 27 },
  { width: 640, crf: 28 },
  { width: 600, crf: 27 },
  { width: 600, crf: 29 },
  { width: 540, crf: 29 },
  { width: 480, crf: 30 }
];
let result;
for (const profile of profiles) {
  const assets = { poster };
  const sizes = {};
  names.forEach(name => {
    const encoded = path.join(directory, `film-${name}.mp4`);
    execute((process.env.FFMPEG || 'ffmpeg'), [
      '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', input[name],
      '-vf', `scale=${profile.width}:${profile.width}:flags=lanczos`,
      '-an', '-c:v', 'libx264', '-threads', '3', '-preset', 'slow',
      '-crf', String(profile.crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', encoded
    ]);
    const data = fs.readFileSync(encoded);
    sizes[name] = data.length;
    assets[name] = `data:video/mp4;base64,${data.toString('base64')}`;
  });
  const content = template.replace('__FILM_ASSETS__', JSON.stringify(assets));
  const bytes = Buffer.byteLength(content);
  if (bytes < 1000000) {
    result = { ...profile, content, bytes, sizes };
    break;
  }
}
if (!result) throw new Error('Unable to fit all three clips in the 1 MB fragment budget.');
fs.writeFileSync(output, result.content);
execute(python, [renderer, '--force', output, path.join(directory, 'film-preview.html')]);
console.log(JSON.stringify({ bytes: result.bytes, width: result.width, crf: result.crf, clips: result.sizes, posterBytes: fs.statSync(posterWebp).size }));
