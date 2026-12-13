#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const HERE = __dirname;

function build({ scene = path.join(HERE, '../portrait'), poster, out = path.join(HERE, '小屋.html') } = {}) {
  const clips = {};
  for (const name of ['attention', 'greet', 'play']) {
    const file = path.join(scene, `${name}.mp4`);
    if (fs.existsSync(file)) clips[name] = `data:video/mp4;base64,${fs.readFileSync(file).toString('base64')}`;
  }
  if (!clips.attention) throw new Error('缺少必需素材 attention.mp4，尚不能构建。');
  const firstFrame = poster ? fs.readFileSync(poster) : execFileSync(process.env.FFMPEG || 'ffmpeg', [
    '-loglevel', 'error', '-i', path.join(scene, 'attention.mp4'), '-frames:v', '1', '-f', 'image2pipe', '-vcodec', 'png', 'pipe:1',
  ], { maxBuffer: 32 * 1024 * 1024 });
  const nap = path.join(scene, 'nap.png');
  const assets = {
    clips,
    poster: `data:image/png;base64,${firstFrame.toString('base64')}`,
    nap: fs.existsSync(nap) ? `data:image/png;base64,${fs.readFileSync(nap).toString('base64')}` : null,
  };
  const template = fs.readFileSync(path.join(HERE, 'src/template.html'), 'utf8');
  const code = fs.readFileSync(path.join(HERE, 'src/app.js'), 'utf8');
  const document = template.replace('__ASSETS__', JSON.stringify(assets)).replace('__APP__', code);
  fs.writeFileSync(out, document);
  const missing = ['greet', 'play'].filter((name) => !clips[name]);
  if (!assets.nap) missing.push('nap');
  return { out, bytes: Buffer.byteLength(document), included: [...Object.keys(clips), ...(assets.nap ? ['nap'] : [])], missing };
}

if (require.main === module) {
  try {
    const args = process.argv.slice(2);
    const options = {};
    for (let i = 0; i < args.length; i += 2) {
      const key = { '--scene': 'scene', '--poster': 'poster', '--out': 'out' }[args[i]];
      if (!key || !args[i + 1]) throw new Error(`参数无效：${args[i]}`);
      options[key] = path.resolve(args[i + 1]);
    }
    console.log(JSON.stringify(build(options), null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
module.exports = { build };
