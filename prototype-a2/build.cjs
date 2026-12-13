const fs = require('fs');
const path = require('path');
const root = __dirname;
const assets = {};
for (const set of ['sheet', 'attention']) {
  for (let i = 1; i <= 6; i++) {
    const name = `${set}-${String(i).padStart(2, '0')}.jpg`;
    assets[`${set}-${i}`] = `data:image/jpeg;base64,${fs.readFileSync(path.join(root, 'checks', 'frames', name)).toString('base64')}`;
  }
}
for (const [name, file] of [['clean', 'key-01.jpg'], ['ball', 'key-02.jpg'], ['ground', 'ground.jpg'], ['tilt', 'tilt.jpg'], ['neutral', 'neutral.jpg'], ['reach', 'reach.jpg']]) {
  assets[name] = `data:image/jpeg;base64,${fs.readFileSync(path.join(root, 'checks', 'frames', file)).toString('base64')}`;
}
const app = fs.readFileSync(path.join(root, 'app.js'), 'utf8');
const html = `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>松鼠小屋 · 一起玩球</title>
  <style>
    * { box-sizing: border-box; }
    html, body { margin: 0; width: 100%; height: 100%; overflow: hidden; background: #181c22; }
    body { display: grid; place-items: center; font-family: -apple-system, BlinkMacSystemFont, sans-serif; }
    main { position: relative; width: min(100vw, 100dvh); aspect-ratio: 1; overflow: hidden; }
    canvas { display: block; width: 100%; height: 100%; touch-action: none; cursor: grab; }
    canvas:active { cursor: grabbing; }
    .hint { position: absolute; left: 4%; top: 4%; width: max-content; max-width: 88%; padding: 8px 15px; border-radius: 30px; color: #fff; background: #25303c99; font-size: clamp(12px, 2.6vw, 15px); text-align: center; pointer-events: none; transition: opacity 1s; text-shadow: 0 1px 3px #333; }
    .hidden { opacity: 0; }
  </style>
</head>
<body>
  <main aria-label="松鼠小屋试玩">
    <canvas width="480" height="480" aria-label="拖动彩球，或轻点松鼠邀请玩球"></canvas>
    <div class="hint">拖动彩球，或轻点松鼠邀它一起玩</div>
  </main>
  <script>window.EMBEDDED_ASSETS = ${JSON.stringify(assets)};</script>
  <script>\n${app}\n</script>
</body>
</html>\n`;
fs.writeFileSync(path.join(root, 'index.html'), html);
