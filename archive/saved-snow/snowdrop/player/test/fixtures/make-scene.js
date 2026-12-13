#!/usr/bin/env node

/**
 * Build a synthetic scene for the automated tests.
 *
 * The real frames come from the 3D scene and are not ready yet, so the
 * tests use this stand in instead: a small 4:3 frame per rendered view,
 * each with a colour signature in the top left corner so a test can tell
 * which frame is on screen.
 *
 * It is a test fixture, never a product asset.
 *
 *   node test/fixtures/make-scene.js [outputDir]
 */

import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const FIXTURE_WIDTH = 240;
export const FIXTURE_HEIGHT = 180;

/**
 * The signature is a row of black and white blocks in the top left
 * corner, one bit per block. Black and white survive lossy webp far
 * better than a colour ramp, so a test can tell the frames apart.
 */
export const SIGNATURE_BITS = 6;
const BLOCK = 3;
const WIDTH = FIXTURE_WIDTH;
const HEIGHT = FIXTURE_HEIGHT;

function chunk(type, data) {
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length);
  const typed = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(zlib.crc32(typed) >>> 0);
  return Buffer.concat([length, typed, crc]);
}

function encodePng(width, height, paint) {
  const raw = Buffer.alloc((width * 3 + 1) * height);
  let offset = 0;
  for (let y = 0; y < height; y += 1) {
    raw[offset] = 0;
    offset += 1;
    for (let x = 0; x < width; x += 1) {
      const [r, g, b] = paint(x, y);
      raw[offset] = r;
      raw[offset + 1] = g;
      raw[offset + 2] = b;
      offset += 3;
    }
  }
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header[8] = 8;
  header[9] = 2;
  header[10] = 0;
  header[11] = 0;
  header[12] = 0;
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', header),
    chunk('IDAT', zlib.deflateSync(raw, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

/**
 * Paint one frame.
 *
 * The top left corner carries the signature of the frame as a row of black
 * and white blocks, the rest is a soft gradient with a marker that moves
 * with the frame index.
 */
function paintFrame(signature, markerX) {
  return (x, y) => {
    if (y < 4 && x < SIGNATURE_BITS * BLOCK) {
      const bit = Math.floor(x / BLOCK);
      const on = (signature >> (SIGNATURE_BITS - 1 - bit)) & 1;
      return on ? [252, 252, 252] : [8, 8, 8];
    }
    const base = 200 - Math.round((y / HEIGHT) * 60);
    const offset = Math.round((x - markerX) * 0.4);
    const value = Math.max(0, Math.min(255, base + offset));
    if (Math.abs(x - markerX) < 6 && Math.abs(y - HEIGHT / 2) < 18) return [240, 120, 90];
    return [value, value + 10, 255 - value];
  };
}

function writeFrame(file, signature, markerX) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, encodePng(WIDTH, HEIGHT, paintFrame(signature, markerX)));
}

export function makeScene(outputDir) {
  const target = outputDir || path.join(HERE, 'scene');
  fs.rmSync(target, { recursive: true, force: true });
  const signatures = {};

  for (let index = 0; index < 25; index += 1) {
    const key = String(index).padStart(2, '0');
    signatures[key] = index;
    writeFrame(path.join(target, 'frames', `${key}.png`), index, 20 + index * 8);
  }
  signatures.sleep = 30;
  signatures.wish = 31;
  writeFrame(path.join(target, 'sleep.png'), 30, 60);
  writeFrame(path.join(target, 'wish.png'), 31, 110);

  const projections = {};
  for (let index = 0; index < 25; index += 1) {
    projections[String(index).padStart(2, '0')] = [0.5, 0.69];
  }
  projections.sleep = [0.5, 0.667];
  projections.wish = [0.5, 0.69];
  fs.writeFileSync(path.join(target, 'projections.json'), `${JSON.stringify(projections, null, 2)}\n`);

  const motions = { hello: 12, nap: 3, blink: 2, idle: 4, chime: 6 };
  let next = 32;
  for (const [name, count] of Object.entries(motions)) {
    for (let index = 0; index < count; index += 1) {
      const signature = next;
      next += 1;
      signatures[`${name}:${index}`] = signature;
      writeFrame(
        path.join(target, 'motion', name, `${String(index).padStart(2, '0')}.png`),
        signature,
        30 + index * 12,
      );
    }
  }

  fs.writeFileSync(
    path.join(target, 'signatures.json'),
    `${JSON.stringify(signatures, null, 2)}\n`,
  );

  return target;
}

if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url))) {
  const target = makeScene(process.argv[2]);
  process.stdout.write(`${target}\n`);
}
