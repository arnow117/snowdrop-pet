const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');
const directory = __dirname;
const source = fs.readFileSync(path.join(directory, '../index.js'), 'utf8').replace('export function', 'function');
const html = `<!doctype html><html><head><style>#room { width: 200px; height: 200px; background: red }</style></head><body><main id="room"><canvas id="canvas"></canvas><div id="controls" class="open"></div></main><script>
${source}
window.stats = { hosts: [], keys: 0, resizes: 0, says: [] };
const room = document.querySelector('#room');
const canvas = document.querySelector('#canvas');
window.gl = canvas.getContext('webgl2');
canvas.addEventListener('webglcontextlost', () => { window.lost = true; });
setupFloating({ room, controls: document.querySelector('#controls'), onHostChange: win => stats.hosts.push(win === window ? 'main' : 'pip'), say: message => stats.says.push(message), onKeyDown: () => stats.keys++, resize: () => stats.resizes++ });
</script></body></html>`;
const pagePath = path.join(directory, 'harness.html');
fs.writeFileSync(pagePath, html);
(async () => {
  let browser;
  try {
    browser = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto(`file://${pagePath}`);
    const supports = await page.evaluate(() => !!window.documentPictureInPicture);
    if (!supports) throw new Error('Document PiP unavailable');
    await page.getByText('桌面悬浮').click();
    await page.waitForFunction(() => window.documentPictureInPicture.window?.document.querySelector('#room'));
    let result = await page.evaluate(() => {
      const pip = window.documentPictureInPicture.window;
      pip.document.dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyQ' }));
      pip.dispatchEvent(new Event('resize'));
      return { hosted: room.ownerDocument === pip.document, sameCanvas: pip.document.querySelector('canvas') === canvas, contextLost: gl.isContextLost(), hasStyle: getComputedStyle.call(pip, pip.document.querySelector('#room')).backgroundColor, placeholder: !document.querySelector('body > div').hidden, menuClosed: !pip.document.querySelector('#controls').classList.contains('open'), stats: { ...stats } };
    });
    if (!result.hosted || !result.sameCanvas || result.contextLost || result.hasStyle !== 'rgb(255, 0, 0)' || !result.placeholder || !result.menuClosed || result.stats.keys !== 1 || result.stats.resizes !== 1) throw new Error(`open failed: ${JSON.stringify(result)}`);
    await page.getByText('回到主窗').click();
    await page.waitForFunction(() => room.ownerDocument === document);
    result = await page.evaluate(() => ({ restored: room.ownerDocument === document, sameCanvas: document.querySelector('canvas') === canvas, contextLost: gl.isContextLost(), hosts: stats.hosts, button: document.querySelector('#controls button').textContent }));
    if (!result.restored || !result.sameCanvas || result.contextLost || result.hosts.join(',') !== 'pip,main' || result.button !== '桌面悬浮') throw new Error(`restore failed: ${JSON.stringify(result)}`);
    await page.getByText('桌面悬浮').click();
    await page.waitForFunction(() => window.documentPictureInPicture.window?.document.querySelector('#room'));
    await page.evaluate(() => window.documentPictureInPicture.window.document.querySelector('#controls button').click());
    await page.waitForFunction(() => room.ownerDocument === document);
    await page.getByText('桌面悬浮').click();
    await page.waitForFunction(() => window.documentPictureInPicture.window?.document.querySelector('#room'));
    await page.evaluate(() => window.documentPictureInPicture.window.close());
    await page.waitForFunction(() => room.ownerDocument === document);
    result = await page.evaluate(() => ({ hosts: stats.hosts, contextLost: gl.isContextLost(), lost: !!window.lost }));
    if (result.hosts.join(',') !== 'pip,main,pip,main,pip,main' || result.contextLost || result.lost) throw new Error(`pagehide failed: ${JSON.stringify(result)}`);
    const failure = await page.evaluate(async () => {
      const fixture = document.createElement('div');
      const testRoom = document.createElement('main');
      const testControls = document.createElement('div');
      fixture.append(testRoom, testControls);
      document.body.append(fixture);
      const messages = [];
      Object.defineProperty(window, 'documentPictureInPicture', { configurable: true, value: { requestWindow: () => Promise.reject(new Error('denied')) } });
      setupFloating({ room: testRoom, controls: testControls, onHostChange: () => { throw new Error('unexpected host change'); }, say: text => messages.push(text), onKeyDown: () => {}, resize: () => {} });
      testControls.querySelector('button').click();
      await new Promise(resolve => setTimeout(resolve, 0));
      const rejected = testRoom.parentNode === fixture && messages.length === 1 && !testControls.querySelector('button').disabled;
      const unsupportedControls = document.createElement('div');
      Object.defineProperty(window, 'documentPictureInPicture', { configurable: true, value: undefined });
      setupFloating({ room: testRoom, controls: unsupportedControls, onHostChange: () => {}, say: () => {}, onKeyDown: () => {}, resize: () => {} });
      return { rejected, unsupported: unsupportedControls.children.length === 0 };
    });
    if (!failure.rejected || !failure.unsupported) throw new Error(`failure paths failed: ${JSON.stringify(failure)}`);
    console.log(JSON.stringify({ result: 'PASS', ...result, ...failure }));
  } finally {
    if (browser) await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
