const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright-core');

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 320, height: 800 }, hasTouch: true, reducedMotion: 'reduce', offline: true });
    const page = await context.newPage();
    const errors = [];
    const requests = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => { if (/^https?:/.test(request.url())) requests.push(request.url()); });
    await page.evaluate(() => {
      window.openai = {
        widgetState: null,
        setWidgetState: async state => {
          window.openai.widgetState = state;
          window.dispatchEvent(new CustomEvent('openai:set_globals', { detail: { globals: { widgetState: state } } }));
        }
      };
    });
    const urls = await page.evaluate(() => {
      const sample = document.createElement('canvas');
      sample.width = 1;
      sample.height = 1;
      const context = sample.getContext('2d');
      return ['#ffffff', '#e2e2e2', '#b8e6ba', '#e6bdba', '#dfc6ba', '#d8cfba', '#d1d8ba', '#cae1ba', '#c3eaba'].map(color => {
        context.fillStyle = color;
        context.fillRect(0, 0, 1, 1);
        return sample.toDataURL('image/png');
      });
    });
    const asset = { url: urls[0], ball: [.2, .82] };
    const frames = Object.fromEntries(Array.from({ length: 25 }, (_, index) => [String(index), asset]));
    const hello = Object.fromEntries([1, 3, 5, 7, 9, 11].map((index, position) => [String(index), { url: urls[position + 3] }]));
    const template = fs.readFileSync(path.join(__dirname, 'template.html'), 'utf8');
    const fragment = template.replace('__SNOW_ASSETS__', JSON.stringify({ width: 960, height: 720, frames, sleep: { ...asset, url: urls[1] }, wish: { ...asset, url: urls[2] }, hello }));
    await page.setContent(`<style>:root{--font-size-base:16px}body{margin:0}canvas{max-width:100%}[hidden]{display:none!important}</style>${fragment}`);
    const canvas = page.locator('#snowdrop-cinema');
    await page.getByText('你好，今天想一起玩什么？').waitFor();
    await page.waitForTimeout(100);
    const dimensions = await canvas.evaluate(element => ({ width: element.width, height: element.height, client: element.clientWidth, scroll: document.documentElement.scrollWidth }));
    if (dimensions.width !== 960 || dimensions.height !== 720 || dimensions.scroll > 320) throw new Error(`Unexpected canvas dimensions: ${JSON.stringify(dimensions)}`);
    const box = await canvas.boundingBox();
    await page.touchscreen.tap(box.x + box.width * .03, box.y + box.height * .03);
    await page.getByText('你好，今天想一起玩什么？').waitFor();
    await page.touchscreen.tap(box.x + box.width * .35, box.y + box.height * .16);
    await page.getByText('嗨，和你击个掌！').waitFor();
    await page.getByRole('button', { name: '回到小屋' }).click();
    await page.touchscreen.tap(box.x + box.width * .2, box.y + box.height * .82);
    await page.getByText('嗨，和你击个掌！').waitFor();
    await page.getByRole('button', { name: '回到小屋' }).click();
    await page.getByRole('button', { name: '玩彩球' }).click();
    await page.getByText('彩球在一旁，它开心地举起爪爪。').waitFor();
    await page.getByRole('button', { name: '休息一会' }).click();
    await page.getByText('它安静地抱着彩球休息。').waitFor();
    await page.getByRole('button', { name: '醒一醒' }).click();
    await page.mouse.move(box.x + box.width * .5, box.y + box.height * .5);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width * .8, box.y + box.height * .5, { steps: 5 });
    await page.mouse.up();
    if (await page.locator('#snowdrop-angle').inputValue() === '12') throw new Error('Drag did not change angle');
    await page.getByText('你好，今天想一起玩什么？').waitFor();
    await page.locator('summary').click();
    await page.getByRole('button', { name: '我在开会' }).click();
    await page.getByText('它没出声，把雪收进了彩虹球。').waitFor();
    await page.getByRole('button', { name: '我忙完了' }).click();
    await page.getByText('刚才下雪了。我给你留了一场。').waitFor();
    await page.getByRole('textbox').fill('愿你岁岁常欢愉呀');
    await page.getByRole('textbox').press('Enter');
    if (!(await canvas.getAttribute('aria-label')).includes('愿你岁岁常欢愉呀')) throw new Error('Eight-character text failed');
    const ink = await canvas.evaluate(element => {
      const data = element.getContext('2d').getImageData(0, 0, element.width, element.height).data;
      let count = 0;
      let lowest = -1;
      for (let y = 0; y < element.height; y++) {
        for (let x = 0; x < element.width; x++) {
          const index = (y * element.width + x) * 4;
          if (data[index] < 140 && data[index + 1] < 140 && data[index + 2] < 140) {
            count++;
            lowest = Math.max(lowest, y);
          }
        }
      }
      return { count, lowest };
    });
    if (ink.count < 200 || ink.lowest >= 130) throw new Error(`Text contrast or height failed: ${JSON.stringify(ink)}`);
    await page.evaluate(() => window.dispatchEvent(new CustomEvent('openai:set_globals', { detail: { globals: { widgetState: { privateContent: { phase: 'meeting', words: '恢复', angle: 7, input: '恢复' } } } } })));
    await page.getByText('它没出声，把雪收进了彩虹球。').waitFor();
    await page.getByRole('button', { name: '我忙完了' }).click();
    await page.getByRole('button', { name: '重新选择' }).click();
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await page.getByRole('button', { name: '击个掌' }).click();
    await page.waitForTimeout(250);
    const during = await canvas.evaluate(element => Array.from(element.getContext('2d').getImageData(0, 0, 1, 1).data));
    await page.waitForTimeout(950);
    const finished = await canvas.evaluate(element => Array.from(element.getContext('2d').getImageData(0, 0, 1, 1).data));
    if (during.join() === finished.join() || finished.join() !== '184,230,186,255') throw new Error(`Greeting sequence did not reach wish: ${during} => ${finished}`);
    if (errors.length || requests.length) throw new Error(JSON.stringify({ errors, requests }));
    console.log(JSON.stringify({ result: 'pass', dimensions, ink, errors, requests }));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
