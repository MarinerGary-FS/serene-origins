# SO-01 v2 preview verification (8 Dec 2026)

Branch `claude/project-thread-0esgrq`. Production stays on `main` at 9180648; nothing merged or promoted.

## Lighthouse 12 (local static server, Chromium headless, cold load)

| Run | Performance | Accessibility | LCP | CLS | TBT |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mobile (simulated slow 4G, 4x CPU) | 100 | 100 | 1.8 s | 0 | 0 ms |
| Desktop preset | 86 | 100 | 0.4 s | 0 | 330 ms |

Mobile meets every target (90+, 95+, LCP 2.5 s or less, CLS 0.1 or less). On desktop the 3D scene starts
right after load, which costs about 330 ms of blocking time; mobile defers it until the first scroll.
Reports: `lighthouse-mobile.json`, `lighthouse-desktop.json` in the project's so-01-v2/evidence folder.

## Payload

| Asset | Bytes |
| --- | ---: |
| jar.glb (meshopt geometry + WebP label) | 215,762 |
| scene.js (Three.js 0.180 bundle, loaded after first scroll on mobile) | 591,293 |
| Seven ingredient images | ~124,000 |
| Initial page load (mobile) | ~300 KiB |

3D model + textures are 0.22 MB against the 3 MB budget.

## Functional checks (Playwright, Chromium with SwiftShader WebGL)

```
PASS  320px 3D model loads after scroll
PASS  320px no horizontal overflow  (0px)
PASS  320px all seven ingredient images loaded during scroll  (7/7)
PASS  320px rotate and reset controls respond
PASS  320px purchase panel marked preview-only, no live checkout
PASS  320px no page errors
PASS  390px 3D model loads after scroll
PASS  390px no horizontal overflow  (0px)
PASS  390px all seven ingredient images loaded during scroll  (7/7)
PASS  390px rotate and reset controls respond
PASS  390px purchase panel marked preview-only, no live checkout
PASS  390px no page errors
PASS  768px 3D model loads after scroll
PASS  768px no horizontal overflow  (0px)
PASS  768px all seven ingredient images loaded during scroll  (7/7)
PASS  768px rotate and reset controls respond
PASS  768px purchase panel marked preview-only, no live checkout
PASS  768px no page errors
PASS  1024px 3D model loads after scroll
PASS  1024px no horizontal overflow  (0px)
PASS  1024px all seven ingredient images loaded during scroll  (7/7)
PASS  1024px rotate and reset controls respond
PASS  1024px purchase panel marked preview-only, no live checkout
PASS  1024px no page errors
PASS  1440px 3D model loads after scroll
PASS  1440px no horizontal overflow  (0px)
PASS  1440px all seven ingredient images loaded during scroll  (7/7)
PASS  1440px rotate and reset controls respond
PASS  1440px purchase panel marked preview-only, no live checkout
PASS  1440px no page errors
PASS  reduced motion keeps the static poster, no 3D
PASS  JavaScript off: poster, ingredient amounts and price still readable
PASS  WebGL unavailable: falls back to poster
PASS  Stripe TEST link shows the test checkout button
PASS  Stripe LIVE link is refused (button stays hidden)
PASS  Chromium Pixel 7 emulation: model activates on scroll
```

Not covered: real iOS Safari and Android hardware (WebKit is not installed in this environment), field INP.
