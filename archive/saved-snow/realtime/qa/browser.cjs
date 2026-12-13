const fs = require('fs');
const path = require('path');
const nodeModules = process.env.SNOWDROP_NODE_MODULES || path.resolve(__dirname, '../../../../node_modules');
const playwright = process.env.SNOWDROP_PLAYWRIGHT
  ? require(process.env.SNOWDROP_PLAYWRIGHT)
  : require(path.join(nodeModules, 'playwright-core'));
const candidates = [
  process.env.CHROME_PATH,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
  '/usr/bin/google-chrome',
].filter(Boolean);
const executablePath = candidates.find(candidate => fs.existsSync(candidate));
if (!executablePath) throw new Error('Set CHROME_PATH to a Chromium executable');
module.exports = { chromium: playwright.chromium, executablePath };
