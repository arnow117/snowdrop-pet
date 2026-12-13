import * as THREE from 'three';

// A single scene/depth capture feeds a small, depth-aware lens pass. Keep the
// subject within a generous in-focus range so the effect reads as atmosphere.
export function createLens({ renderer, scene }) {
  const target = new THREE.WebGLRenderTarget(1, 1, {
    depthBuffer: true,
    stencilBuffer: false,
    samples: renderer.capabilities.isWebGL2 ? 2 : 0,
  });
  target.depthTexture = new THREE.DepthTexture(1, 1, THREE.UnsignedIntType);
  target.depthTexture.minFilter = THREE.NearestFilter;
  target.depthTexture.magFilter = THREE.NearestFilter;
  const uniforms = {
    colorMap: { value: target.texture },
    depthMap: { value: target.depthTexture },
    resolution: { value: new THREE.Vector2(1, 1) },
    inverseProjection: { value: new THREE.Matrix4() },
    nearPlane: { value: 0.1 },
    farPlane: { value: 100 },
    focusDistance: { value: 5.5 },
    pixelScale: { value: 1 },
  };
  const material = new THREE.ShaderMaterial({
    uniforms,
    depthTest: false,
    depthWrite: false,
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = vec4(position.xy, 0.0, 1.0);
      }
    `,
    fragmentShader: `
      #include <common>
      uniform sampler2D colorMap;
      uniform sampler2D depthMap;
      uniform vec2 resolution;
      uniform mat4 inverseProjection;
      uniform float nearPlane;
      uniform float farPlane;
      uniform float focusDistance;
      uniform float pixelScale;
      varying vec2 vUv;

      float distanceAt(vec2 uv) {
        float depth = texture2D(depthMap, uv).x;
        return (nearPlane * farPlane) / (farPlane - depth * (farPlane - nearPlane));
      }
      vec3 viewPosition(vec2 uv, float depth) {
        vec4 p = inverseProjection * vec4(uv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
        return p.xyz / p.w;
      }
      void main() {
        float depth = texture2D(depthMap, vUv).x;
        vec3 color = texture2D(colorMap, vUv).rgb;
        if (depth < 0.99999) {
          vec3 center = viewPosition(vUv, depth);
          vec3 normal = normalize(cross(dFdx(center), dFdy(center)));
          if (normal.z < 0.0) normal = -normal;
          float occlusion = 0.0;
          for (int i = 0; i < 8; i++) {
            float angle = float(i) * 0.78539816;
            vec2 direction = vec2(cos(angle), sin(angle));
            for (int j = 0; j < 2; j++) {
              float pixels = (j == 0 ? 3.0 : 7.0) * pixelScale;
              vec2 uv = clamp(vUv + direction * pixels / resolution, vec2(0.001), vec2(0.999));
              float sampleDepth = texture2D(depthMap, uv).x;
              if (sampleDepth < 0.99999) {
                vec3 delta = viewPosition(uv, sampleDepth) - center;
                float separation = length(delta);
                float facing = max(dot(normal, delta / max(separation, 0.0001)) - 0.12, 0.0);
                float locality = 1.0 - smoothstep(0.035, 0.28, separation);
                occlusion += facing * locality;
              }
            }
          }
          color *= 1.0 - min(occlusion * 0.028, 0.065);
        }
        // Samples at a different depth do not bleed across the silhouette.
        float distance = distanceAt(vUv);
        float blur = smoothstep(0.85, 2.8, abs(distance - focusDistance)) * 2.7 * pixelScale;
        vec3 sum = color * 4.0;
        float total = 4.0;
        for (int i = 0; i < 8; i++) {
          float angle = float(i) * 0.78539816;
          vec2 uv = clamp(vUv + vec2(cos(angle), sin(angle)) * blur / resolution, vec2(0.001), vec2(0.999));
          float difference = abs(distanceAt(uv) - distance);
          float weight = 1.0 - smoothstep(0.12, 0.45, difference);
          sum += texture2D(colorMap, uv).rgb * weight;
          total += weight;
        }
        gl_FragColor = vec4(sum / total, 1.0);
        #include <colorspace_fragment>
      }
    `,
  });
  const quadScene = new THREE.Scene();
  const quadCamera = new THREE.Camera();
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  quad.frustumCulled = false;
  quadScene.add(quad);
  const dimensions = new THREE.Vector2();
  const focus = new THREE.Vector3();

  function render(camera, focusWorld) {
    renderer.getDrawingBufferSize(dimensions);
    const scale = Math.min(1, 1440 / Math.max(dimensions.x, dimensions.y));
    const width = Math.max(1, Math.round(dimensions.x * scale));
    const height = Math.max(1, Math.round(dimensions.y * scale));
    if (target.width !== width || target.height !== height) target.setSize(width, height);
    uniforms.resolution.value.set(width, height);
    uniforms.pixelScale.value = Math.max(0.6, height / 720);
    uniforms.inverseProjection.value.copy(camera.projectionMatrixInverse);
    uniforms.nearPlane.value = camera.near;
    uniforms.farPlane.value = camera.far;
    camera.updateMatrixWorld();
    focus.copy(focusWorld || scene.position).y += 0.8;
    focus.applyMatrix4(camera.matrixWorldInverse);
    uniforms.focusDistance.value = Math.max(camera.near, -focus.z);
    const previousTarget = renderer.getRenderTarget();
    renderer.setRenderTarget(target);
    renderer.render(scene, camera);
    renderer.setRenderTarget(previousTarget);
    renderer.render(quadScene, quadCamera);
  }
  render.dispose = () => {
    target.dispose();
    quad.geometry.dispose();
    material.dispose();
  };
  return render;
}
