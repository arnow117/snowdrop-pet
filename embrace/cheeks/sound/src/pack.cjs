/*
 * Pack the sound into the client.
 *
 *   node pack.cjs
 *
 * Reads the built client from ../../embrace/client/index.html, reads the
 * foley from ../assets, and writes a single ../index.html that carries the
 * voice and the sounds inside itself.  The result runs from a double click:
 * no network, no local server, no module loading.
 *
 * The sounds travel as data URLs inside a small script, so the browser
 * never asks for a file.
 */

const fs = require('fs');
const path = require('path');

const HERE = __dirname;
const CLIENT_HTML = path.resolve(HERE, '..', '..', 'embrace', 'client', 'index.html');
const VOICE_JS = path.join(HERE, 'voice.js');
const ASSETS = path.resolve(HERE, '..', 'assets');
const OUTPUT = path.resolve(HERE, '..', 'index.html');

const SOUNDS = ['touch', 'ask', 'swish', 'bounce', 'catch', 'sniff', 'happy', 'rustle'];

function fail(message) {
  console.error(`[pack] ${message}`);
  process.exit(1);
}

/** The header of a wav file: how many channels, how fast, how wide, how long. */
function readWavHeader(buffer) {
  if (buffer.length < 44) return null;
  if (buffer.toString('ascii', 0, 4) !== 'RIFF') return null;
  if (buffer.toString('ascii', 8, 12) !== 'WAVE') return null;
  let offset = 12;
  let format = null;
  let dataBytes = 0;
  while (offset + 8 <= buffer.length) {
    const id = buffer.toString('ascii', offset, offset + 4);
    const size = buffer.readUInt32LE(offset + 4);
    const body = offset + 8;
    if (id === 'fmt ') {
      format = {
        channels: buffer.readUInt16LE(body + 2),
        rate: buffer.readUInt32LE(body + 4),
        bits: buffer.readUInt16LE(body + 14),
      };
    } else if (id === 'data') {
      dataBytes = size;
    }
    offset = body + size + (size % 2);
  }
  if (!format) return null;
  return Object.assign(format, { dataBytes });
}

function loadSounds() {
  const voices = {};
  const report = [];
  for (const name of SOUNDS) {
    const file = path.join(ASSETS, `${name}.wav`);
    if (!fs.existsSync(file)) fail(`missing ${file}; run foley.py first`);
    const buffer = fs.readFileSync(file);
    const header = readWavHeader(buffer);
    if (!header) fail(`${file} is not a wav file`);
    if (header.channels !== 1 || header.rate !== 48000 || header.bits !== 16) {
      fail(
        `${file} must be 48 kHz, one channel, 16 bit; it is ` +
          `${header.rate} Hz, ${header.channels} channel(s), ${header.bits} bit`,
      );
    }
    const seconds = header.dataBytes / (header.rate * header.channels * (header.bits / 8));
    voices[name] = `data:audio/wav;base64,${buffer.toString('base64')}`;
    report.push({ name, seconds, bytes: buffer.length });
  }
  return { voices, report };
}

function main() {
  if (!fs.existsSync(CLIENT_HTML)) fail(`missing ${CLIENT_HTML}; build the client first`);
  if (!fs.existsSync(VOICE_JS)) fail(`missing ${VOICE_JS}`);

  const { voices, report } = loadSounds();
  const html = fs.readFileSync(CLIENT_HTML, 'utf8');
  const voice = fs.readFileSync(VOICE_JS, 'utf8');

  const voicesScript =
    '<script>window.__snowVoices = ' + JSON.stringify(voices) + ';</script>';
  const voiceScript = '<script>' + voice.replace(/<\/script/gi, '<\\/script') + '</script>';

  const marker = html.lastIndexOf('</body>');
  if (marker < 0) fail('the client page has no </body> to add the voice to');
  const output = html.slice(0, marker) + voicesScript + voiceScript + html.slice(marker);

  fs.writeFileSync(OUTPUT, output);

  // --- the static check ---------------------------------------------------
  const problems = [];
  const voicesBlock = 'window.__snowVoices = ' + JSON.stringify(voices) + ';';
  if (!output.includes(voicesBlock)) problems.push('the voices are not in the page');
  for (const name of SOUNDS) {
    if (!voices[name]) problems.push(`${name} was not packed`);
  }
  if (!output.includes('window.__snowVoices')) problems.push('the voices are not set');
  if (!output.includes('window.__snow')) problems.push('the animal is not in the page');
  if (/<script[^>]+src=/i.test(output)) problems.push('the page still loads a script from a file');
  if (/<link[^>]+href=/i.test(output)) problems.push('the page still loads a style from a file');
  const fetches = output.match(/fetch\(\s*['"]([^'"]+)['"]/g) || [];
  for (const item of fetches) {
    if (!item.includes('data:')) problems.push(`the page still fetches ${item}`);
  }

  console.log(`[pack] wrote ${OUTPUT} (${(Buffer.byteLength(output) / 1048576).toFixed(2)} MB)`);
  for (const item of report) {
    console.log(
      `[pack]   ${item.name.padEnd(8)} ${item.seconds.toFixed(3)}s  ${item.bytes} bytes`,
    );
  }
  if (problems.length) {
    console.error('[pack] the page is not ready:');
    for (const problem of problems) console.error(`[pack]   ${problem}`);
    process.exit(1);
  }
  console.log('[pack] the page carries the voice and the eight sounds, and nothing else');
}

main();
