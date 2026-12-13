const fs = require('fs');
const path = require('path');
const fallback = path.resolve(__dirname, '../../../node_modules');
const nodeModules = process.env.SNOWDROP_NODE_MODULES || fallback;
let esbuild;
try {
  esbuild = require('esbuild');
} catch (_) {
  esbuild = require(path.join(nodeModules, 'esbuild'));
}
const root = __dirname;
(async () => {
  const result = await esbuild.build({
    entryPoints: [path.join(root, 'app/main.js')],
    bundle: true,
    write: false,
    format: 'iife',
    platform: 'browser',
    target: ['chrome100', 'safari15'],
    nodePaths: [nodeModules],
    loader: { '.png': 'dataurl', '.jpg': 'dataurl', '.jpeg': 'dataurl', '.webp': 'dataurl' },
  });
  const html = fs.readFileSync(path.join(root, 'app/index.html'), 'utf8');
  const css = fs.readFileSync(path.join(root, 'app/style.css'), 'utf8');
  const license = fs.readFileSync(path.join(root, 'LICENSE.three.txt'), 'utf8');
  const js = result.outputFiles[0].text.replace(/<\/script/gi, '<\\/script');
  const output = html.replace('<!doctype html>', () => `<!doctype html>\n<!--\n${license}\n-->`)
    .replace('/* STYLES */', () => css)
    .replace('/* SCRIPT */', () => js);
  fs.writeFileSync(path.join(root, '小屋.html'), output);
  console.log('Built 小屋.html');
})().catch(error => { console.error(error); process.exit(1); });
