# Pet implementation checks

Snapshot: `pet/index.js` after the attachment and blue coat adjustment. No Git operation was performed. The environment uses Three.js 0.180, esbuild and playwright-core from the directories named in `realtime/contract.md`, and local Google Chrome headless with SwiftShader.

- `esbuild checks/preview.js --bundle --loader:.png=dataurl`: exit 0.
- `node checks/render.cjs`: exit 0. Grip reach coordinates, root ownership, sleep eye visibility, head volume, finite transforms, and asynchronous texture completion passed. Captured hug, greet, reach, sleep, turn, profile, pat and hug-plus-wave screenshots.
- `esbuild checks/integrated.js --bundle --loader:.png=dataurl`: exit 0.
- `node checks/integrated.cjs`: exit 0. Captured `world-hug.png`, `world-reach.png`, `world-profile.png` using the current world module, not the final app.
- The high-quality standalone preview reported 142,466 triangles and 55 draw calls including the preview ground and ball. CPU-side render submissions averaged 0.165 ms over 20 calls; this is not GPU timing or a frame-rate measurement.

Known visual limitations: the material and silhouette remain stylized rather than photorealistic, the sleeping pose is not a fully curled animal, and the far eye can be visible as a narrow strip at the profile edge. The real app and its interactions need independent integrated acceptance.

## Shell-fur and reclining-sleep experiment

The 12:34:26 baseline is `index-before-shell-sleep.js`. Same-camera comparisons use `ab.js` with the actual `world.render` lens path at 720×720. `ab-baseline-*.png` and `ab-current-*.png` compare the baseline with the final current implementation; `bat-{back,contact,follow}.png` show the three stroke phases. Sleep is tested at the app's bed position and height.

The eight-layer instanced shell experiment is preserved in `index-shell-experiment.js` and `ab-shell-hug.png`. Its first iteration introduced visible speckle and eye stripes. Masking removed the stripes, but normal-size fur did not show a clear visual improvement. Its standalone high-quality triangle count was 401,570 versus 142,466 in the retained ribbon version. Consequently the final implementation restores the previous ribbon fur and retains the new low, side-lying sleep pose. This does not establish a measurable photorealism improvement.

Final snapshot: both esbuild bundles exited 0; `node checks/ab.cjs` exited 0 without page or console errors; `node checks/render.cjs` exited 0. The latter checked grip, root ownership, sleep eye visibility, head volume, finite transforms, asynchronous texture load, `bat`/`strike` positions, and alternating turn steps. For `reach=1`, the right paw strike center is `(0.275, 0.22, 0.55/0.68/0.81)` for bat `-1/0/+1`; full turn step z separation is 0.26 m. The standalone final preview reports 142,466 triangles and 55 calls including its floor and test ball. The SwiftShader world A/B sample was only three frames and is not evidence of real-device frame rate. Final app integration, collision timing and real-device performance remain for the app owner to verify.

## Gait, blink and smile corrections

Final code rebuilt and tested after the gait and expression changes. `ab.cjs` and `render.cjs` both exited 0; the latter reports planted stride, swing stride, turning, socket blink, greeting smile, hug smile and closed-eye checks as passing in addition to the previous interface checks. For full walking, tests sample the planted foot at phase 0, π/2 and π: local z is +0.13, 0 and -0.13 relative to its rest position, with the foot on the floor. Advancing the root by 0.13 m through the first quarter-cycle leaves its planted position unchanged. The opposite foot swings smoothly through the reverse z sequence with a 0.09 m peak lift. Turn-only stride is 0.045 m in each direction; stationary feet retain their original positions.

Socket and eye shrink together; after 0.90 closure both are hidden while the lid is fully visible. The new crescent smile is enabled by smile > 0.5 outside sleep, including while hugging. World-lens previews are `smile-front.png`, `smile-tilt.png` and `smile-hug.png`. `index-before-smile.js` preserves the prior facial expression and includes the gait corrections. The test harness does not validate collision timing or animation in the final app.
