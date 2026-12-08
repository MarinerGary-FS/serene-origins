// SO-01 preview: the live "Seven ingredients" section, with the photo of the jar replaced by the
// 3D jar. As the visitor scrolls, the cap lifts, the jar turns, and each ingredient pours in while
// its breakdown (rendered by the live experience.js) is on screen. The photo stays as the fallback.
const journey = document.getElementById('journey');
const stage = journey?.querySelector('.stage');
const photo = stage?.querySelector('img.jar');
const canvas = stage?.querySelector('canvas.jar-3d');
const layer = stage?.querySelector('.pour-layer');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const touch = matchMedia('(pointer: coarse)');
const COUNT = 7;
let scene; let loading = false; let failed = false; let pending = false;

const clamp = v => Math.max(0, Math.min(1, v));
const ease = t => { t = clamp(t); return t * t * (3 - 2 * t); };
const canUse3D = () => !failed && !reduced.matches && !navigator.connection?.saveData;

// Where the section is not sticky (short phones), tapping an ingredient pours it in instead.
let virtual = 0; let virtualTarget = 0; let tweening = false;
const sticky = () => stage && getComputedStyle(stage).position === 'sticky';
function tween() {
  virtual += (virtualTarget - virtual) * .08;
  if (Math.abs(virtualTarget - virtual) < .001) { virtual = virtualTarget; tweening = false; } else requestAnimationFrame(tween);
  schedule();
}
document.getElementById('ingredient-tabs')?.addEventListener('click', event => {
  const button = event.target.closest('button'); if (!button || sticky()) return;
  const i = [...button.parentElement.children].indexOf(button);
  virtualTarget = (i + .9) / COUNT; if (virtualTarget < virtual) virtual = i / COUNT;
  if (!tweening) { tweening = true; requestAnimationFrame(tween); }
});
function progress() {
  if (!journey || !stage) return 0;
  if (!sticky()) return virtual;
  const distance = journey.offsetHeight - stage.clientHeight;
  return distance > 0 ? clamp(-journey.getBoundingClientRect().top / distance) : 0;
}

// One flying copy of each ingredient photo plus a few grains that follow it in.
const pours = []; const grains = [];
function buildPours() {
  const orbs = [...document.querySelectorAll('#ingredient-track .orb-image')];
  if (!layer || pours.length || orbs.length !== COUNT) return;
  orbs.forEach(orb => {
    const el = document.createElement('div'); el.className = 'pour';
    const img = orb.cloneNode(true); img.innerHTML = orb.innerHTML; el.append(img); layer.append(el); pours.push(el);
    const g = []; for (let k = 0; k < 6; k++) { const d = document.createElement('i'); d.className = 'grain'; layer.append(d); g.push(d); }
    grains.push(g);
  });
}

function mouth() {
  const box = (canvas && !canvas.hidden ? canvas : photo).getBoundingClientRect();
  const host = layer.getBoundingClientRect();
  const f = scene?.mouth?.() ?? { x: .5, y: .27 };
  return { x: box.left - host.left + box.width * f.x, y: box.top - host.top + box.height * f.y, w: box.width };
}

function draw() {
  pending = false;
  if (!stage) return;
  const p = progress();
  buildPours();
  const seg = p * COUNT; const index = Math.min(COUNT - 1, Math.floor(seg)); const local = seg - index;
  // Cap opens over the first part of the section and closes once the last ingredient is in.
  const lift = ease(p * 14) * (1 - ease((p - .9) * 14));
  // A full turn across the section, with a small settle each time an ingredient lands.
  const angle = -p * Math.PI * 2 + Math.sin(local * Math.PI) * 0.12;
  if (scene) scene.draw(angle, lift);

  const orbs = [...document.querySelectorAll('#ingredient-track .ingredient-orb')];
  const m = mouth(); const host = layer.getBoundingClientRect();
  orbs.forEach((orb, i) => {
    const poured = i < index || (i === index && local > .82) || p >= .999;
    orb.classList.toggle('poured', poured && !(i === index && local <= .82));
    const flying = i === index && local > .38 && local <= .82 && p < .999;
    orb.classList.toggle('pouring', flying);
    const el = pours[i]; if (!el) return;
    if (!flying || reduced.matches) { el.style.opacity = '0'; grains[i].forEach(g => { g.style.opacity = '0'; }); return; }
    const t = ease((local - .38) / .44);
    const from = orb.querySelector('.orb-image').getBoundingClientRect();
    const fx = from.left - host.left + from.width / 2; const fy = from.top - host.top + from.height / 2;
    // Arc up and over, then drop into the opening.
    const x = fx + (m.x - fx) * t;
    const y = fy + (m.y - fy) * t - Math.sin(t * Math.PI) * m.w * .28;
    const s = 1 - .82 * t;
    el.style.opacity = String(t < .85 ? 1 : (1 - t) / .15);
    el.style.transform = `translate3d(${x}px,${y}px,0) scale(${s}) rotate(${t * 140}deg)`;
    grains[i].forEach((g, k) => {
      const lag = Math.max(0, t - (k + 1) * .07); const gx = fx + (m.x - fx) * lag + (k % 2 ? 4 : -4) * k;
      const gy = fy + (m.y - fy) * lag - Math.sin(lag * Math.PI) * m.w * .28 + k * 3;
      g.style.opacity = String(lag > 0 && t < .95 ? .75 - k * .1 : 0);
      g.style.transform = `translate3d(${gx}px,${gy}px,0)`;
    });
  });
}

function schedule() { if (!pending) { pending = true; requestAnimationFrame(draw); } }

async function load3D() {
  if (scene || loading || !canUse3D() || !canvas) return;
  loading = true;
  try {
    const { createScene } = await import('./scene.js');
    canvas.hidden = false;
    scene = await createScene(canvas);
    photo.hidden = true;
    schedule();
  } catch { failed = true; fallback(); }
  finally { loading = false; }
}
function fallback() { scene?.dispose(); scene = undefined; if (canvas) canvas.hidden = true; if (photo) photo.hidden = false; }

if (stage) {
  canvas?.addEventListener('webglcontextlost', e => { e.preventDefault(); failed = true; fallback(); });
  // Start the 3D shortly before the section reaches the screen.
  new IntersectionObserver(([entry]) => { if (entry.isIntersecting) load3D(); }, { rootMargin: touch.matches ? '200px 0px' : '900px 0px' }).observe(journey);
  addEventListener('scroll', schedule, { passive: true });
  addEventListener('resize', schedule);
  reduced.addEventListener('change', () => { if (reduced.matches) fallback(); else load3D(); });
  schedule();
}

// Physical product test checkout stays switched off unless a Stripe TEST link is configured.
import('./checkout-config.js').then(({ checkout }) => {
  if (!/^https:\/\/buy\.stripe\.com\/test_/.test(checkout.paymentLink)) return;
  const a = document.createElement('a'); a.className = 'availability'; a.href = checkout.paymentLink; a.textContent = 'Try the test checkout';
  document.querySelector('.moment-copy .availability')?.after(a);
}).catch(() => {});
