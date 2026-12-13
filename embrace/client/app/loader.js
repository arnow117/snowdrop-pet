/**
 * Read the exported scene: the JSON manifest and the packed mesh binary.
 *
 * The binary holds, for every mesh, the positions, normals, uvs, colours and
 * uint32 indices, all in one block.  The manifest says where each block
 * starts, so nothing has to be guessed about the order.
 */

import * as THREE from 'three';

const FLOAT = 4;

export function decodeBase64(base64) {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
}

export function parseManifest(sceneJson) {
  const manifest = JSON.parse(sceneJson);
  if (!manifest || !manifest.meshes || !manifest.nodes) {
    throw new Error('the manifest does not describe a scene');
  }
  return manifest;
}

/** The plate camera, in the same terms the exporter used. */
export function plateCamera(manifest) {
  const camera = manifest.camera;
  return {
    position: new THREE.Vector3().fromArray(camera.position),
    forward: new THREE.Vector3().fromArray(camera.forward),
    right: new THREE.Vector3().fromArray(camera.right),
    up: new THREE.Vector3().fromArray(camera.up),
    lens: camera.lens,
    sensor: camera.sensor,
    fov: camera.fov,
    resolution: camera.resolution,
  };
}

/**
 * The screen position of a world point, in the same 0..1 frame the plates
 * use: x from the left, y from the bottom.
 */
export function projectPoint(camera, point, scratch) {
  const offset = scratch || new THREE.Vector3();
  offset.copy(point).sub(camera.position);
  const depth = offset.dot(camera.forward);
  if (depth <= 1e-6) return null;
  const half = (depth * camera.sensor) / (2 * camera.lens);
  const right = offset.dot(camera.right);
  const up = offset.dot(camera.up);
  return { u: 0.5 + (0.5 * right) / half, v: 0.5 + (0.5 * up) / half, depth };
}

/** The half height of the frame at a given depth, in world units. */
export function halfHeightAt(camera, depth) {
  return (depth * camera.sensor) / (2 * camera.lens);
}

/**
 * Cut one mesh out of the binary.  Everything is 32 bit, so the block can be
 * read as typed array views straight out of the buffer.
 */
function readMesh(buffer, info) {
  const { offset, vertexCount, indexCount } = info;
  const base = buffer.byteOffset + offset;
  const positions = new Float32Array(buffer.buffer, base, vertexCount * 3);
  const normals = new Float32Array(buffer.buffer, base + vertexCount * 3 * FLOAT, vertexCount * 3);
  const uvs = new Float32Array(buffer.buffer, base + vertexCount * 6 * FLOAT, vertexCount * 2);
  const colours = new Float32Array(buffer.buffer, base + vertexCount * 8 * FLOAT, vertexCount * 4);
  const indices = new Uint32Array(buffer.buffer, base + vertexCount * 12 * FLOAT, indexCount);
  return { positions, normals, uvs, colours, indices };
}

function isFlat(uvs) {
  if (!uvs || uvs.length === 0) return true;
  for (let index = 2; index < uvs.length; index += 2) {
    if (Math.abs(uvs[index] - uvs[0]) > 1e-6 || Math.abs(uvs[index + 1] - uvs[1]) > 1e-6) {
      return false;
    }
  }
  return true;
}

/**
 * Build every mesh in the manifest.
 *
 * A mesh whose uvs are all in one place carries no projection, so it is
 * projected here through the plate camera instead.  That is the same maths
 * the exporter used, which means the browser and the still agree.
 */
export function buildGeometries(manifest, buffer) {
  const geometries = new Map();
  for (const [name, info] of Object.entries(manifest.meshes)) {
    const { positions, normals, uvs, colours, indices } = readMesh(buffer, info);
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
    geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    geometry.setAttribute('color', new THREE.BufferAttribute(colours, 4));
    geometry.setIndex(new THREE.BufferAttribute(indices, 1));
    geometry.computeBoundingSphere();
    geometries.set(name, { geometry, flatUV: isFlat(uvs) });
  }
  return geometries;
}

/** Give the meshes that carry no projection the camera's own projection. */
export function projectMissingUVs(geometries, nodes, camera) {
  const scratch = new THREE.Vector3();
  for (const node of nodes) {
    const entry = geometries.get(node.mesh);
    if (!entry || !entry.flatUV) continue;
    const positions = entry.geometry.getAttribute('position');
    const uvs = entry.geometry.getAttribute('uv');
    const matrix = new THREE.Matrix4().compose(node.position, node.quaternion, node.scale);
    for (let index = 0; index < positions.count; index += 1) {
      scratch.fromBufferAttribute(positions, index).applyMatrix4(matrix);
      const projected = projectPoint(camera, scratch);
      if (projected) uvs.setXY(index, projected.u, projected.v);
      else uvs.setXY(index, 0.5, 0.5);
    }
    uvs.needsUpdate = true;
    entry.flatUV = false;
  }
}

/** The nodes of the manifest, with their transforms ready to use. */
export function buildNodes(manifest) {
  return manifest.nodes.map(node => ({
    name: node.name,
    mesh: node.mesh,
    group: node.group,
    material: node.material,
    position: new THREE.Vector3().fromArray(node.position),
    quaternion: new THREE.Quaternion(
      node.quaternion[1],
      node.quaternion[2],
      node.quaternion[3],
      node.quaternion[0],
    ),
    scale: new THREE.Vector3().fromArray(node.scale),
  }));
}
