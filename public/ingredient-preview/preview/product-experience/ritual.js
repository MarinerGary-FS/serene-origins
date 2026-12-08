const stage = document.querySelector('.stage');
const poster = stage.querySelector('.poster');
const canvas = stage.querySelector('canvas');
const loadButton = stage.querySelector('.load-model');
const touch = matchMedia('(pointer: coarse)');
const controls = stage.querySelector('.controls');
const chapters = [...document.querySelectorAll('.chapter')];
const art = [...stage.querySelectorAll('.ingredient-art img')];
const caption = stage.querySelector('.ingredient-caption');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const connection = navigator.connection;
let visible = false;
let requested = !touch.matches;
let pending = false;
let started = false;
let failed = false;
let scene;
let manual = 0;
let manualScroll = 0;

const clamp = value => Math.max(0, Math.min(value, 1));
const canAnimate = () => !failed && !reducedMotion.matches && !connection?.saveData &&
  !/2g/.test(connection?.effectiveType ?? '') && !(navigator.deviceMemory && navigator.deviceMemory < 3);

const smooth = value => {
  const t = clamp(value);
  return t * t * (3 - 2 * t);
};

function fallback() {
  scene?.dispose();
  scene = undefined;
  canvas.hidden = true;
  poster.hidden = false;
  controls.hidden = true;
  loadButton.hidden = !canAnimate();
  art.forEach(image => { image.style.opacity = 0; });
  if (caption) caption.style.opacity = 0;
  stage.dataset.view = 'poster';
}

function draw() {
  pending = false;
  if (!scene || !visible || document.hidden || reducedMotion.matches) return;
  if (Math.abs(scrollY - manualScroll) > 32) manual = 0;
  const compact = matchMedia('(max-width: 767px)').matches;
  const reserved = compact ? stage.clientHeight : 0;
  const probe = scrollY + reserved + (innerHeight - reserved) * .5;
  const center = chapter => {
    const bounds = chapter.getBoundingClientRect();
    return bounds.top + scrollY + bounds.height / 2;
  };
  const timing = index => {
    const current = center(chapters[index]);
    const previous = center(chapters[index - 1]);
    return smooth((probe - previous) / (current - previous));
  };
  const rotate = timing(1);
  const open = timing(2);
  const converge = timing(3);
  const close = timing(4);
  const angle = -2.95 * rotate - 1.28 * open - .75 * converge - .92 * close + manual;
  const lift = .80 * open * (1 - close);
  scene.draw(angle, lift);
  // Ingredients arrive one at a time on an arc around the jar, then gather into it.
  const count = art.length;
  let current = -1;
  art.forEach((image, index) => {
    const arrive = smooth((open * 1.15 - index / count) * count * .9);
    if (arrive > .01 && !image.hasAttribute('src')) image.src = image.dataset.src;
    if (arrive > .5) current = index;
    // four on the left, three on the right, clear of the jar and the lifted cap
    const left = index % 2 === 0;
    const slot = Math.floor(index / 2);
    const homeX = left ? (compact ? 11 : 13) : (compact ? 89 : 87);
    const homeY = left ? 22 + slot * 18 : 31 + slot * 18;
    const gather = smooth(converge * 1.1 - index * .02);
    image.style.setProperty('--x', String(homeX + (50 - homeX) * gather));
    image.style.setProperty('--y', String(homeY + (20 - homeY) * gather));
    image.style.setProperty('--scale', String((.7 + .3 * arrive) * (1 - .8 * gather)));
    image.style.opacity = String(arrive * (1 - smooth(gather * 1.4 - .3)));
  });
  if (caption) {
    caption.textContent = current >= 0 && converge < .15 ? art[current].dataset.name : '';
    caption.style.opacity = String(current >= 0 ? 1 - smooth(converge * 6) : 0);
  }
}

function schedule() {
  if (!pending && scene && visible && !document.hidden) {
    pending = true;
    requestAnimationFrame(draw);
  }
}

async function activate() {
  if (scene || started || !requested || !visible || document.hidden || !canAnimate()) return;
  started = true;
  loadButton.disabled = true;
  loadButton.textContent = 'Loading 3D jar…';
  try {
    const { createScene } = await import('./scene.js');
    if (reducedMotion.matches || failed) return;
    scene = await createScene(canvas);
    if (reducedMotion.matches || failed) return fallback();
    loadButton.hidden = true;
    canvas.hidden = false;
    controls.hidden = false;
    draw();
    poster.hidden = true;
    stage.dataset.view = 'model';
  } catch {
    failed = true;
    fallback();
  } finally {
    started = false;
    loadButton.disabled = false;
    loadButton.textContent = 'View jar in 3D';
  }
}

canvas.addEventListener('webglcontextlost', event => {
  event.preventDefault();
  failed = true;
  fallback();
});
controls.addEventListener('click', event => {
  const button = event.target.closest('button[data-turn]');
  if (!button) return;
  const direction = Number(button.dataset.turn);
  manual = direction ? manual + direction * Math.PI / 4 : 0;
  manualScroll = scrollY;
  schedule();
});

function requestModel() {
  requested = true;
  const idle = window.requestIdleCallback ?? (callback => setTimeout(callback, 100));
  idle(activate);
}

loadButton.hidden = !canAnimate();
loadButton.addEventListener('click', requestModel);

new IntersectionObserver(([entry]) => {
  visible = entry.isIntersecting;
  if (scene) schedule();
  else if (visible && requested) requestModel();
}).observe(stage);

addEventListener('scroll', () => {
  if (!requested && scrollY > 56 && canAnimate()) requestModel();
  schedule();
}, { passive: true });
new ResizeObserver(schedule).observe(stage);
document.addEventListener('visibilitychange', () => scene ? schedule() : activate());
reducedMotion.addEventListener('change', () => {
  if (reducedMotion.matches) fallback();
  else {
    loadButton.hidden = !canAnimate();
    activate();
  }
});
addEventListener('pagehide', fallback);
addEventListener('pageshow', activate);

// Test-mode Stripe checkout for the physical product only. Never shown for a live link.
import('./checkout-config.js').then(({ checkout }) => {
  const link = checkout.paymentLink;
  if (!/^https:\/\/buy\.stripe\.com\/test_/.test(link)) return;
  const button = document.querySelector('.test-checkout');
  button.href = link;
  button.hidden = false;
  document.querySelector('.order-preview')?.classList.add('secondary');
  const flag = document.querySelector('.preview-flag');
  if (flag) flag.textContent = 'Preview only. Checkout runs in Stripe test mode: use a test card, no money moves and nothing ships.';
}).catch(() => {});
