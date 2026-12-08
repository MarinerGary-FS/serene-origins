// SO-01 preview: cinematic ingredient reveal.
// A pinned, full-screen stage scrubs a pre-rendered Blender sequence (design/so-01/reveal.py) with
// scroll position: close-up on the label, pull back as the jar turns and the cap lifts, seven
// ingredients fall in one by one with their breakdowns, then a wide shot of all seven together.
// Fallbacks: live 3D (scene.js) if the frames can't load; a still with tappable ingredients when
// the visitor prefers reduced motion.
/* global ingredients */
const section = document.getElementById('journey');
const stage = section?.querySelector('.rv-stage');
const film = stage?.querySelector('.rv-film');
const live = stage?.querySelector('.rv-live');
const layer = stage?.querySelector('.rv-layer');
const shadow = stage?.querySelector('.rv-shadow');
const glow = stage?.querySelector('.rv-glow');
const detail = stage?.querySelector('.rv-detail');
const intro = stage?.querySelector('.rv-intro');
const outro = stage?.querySelector('.rv-outro');
const veil = stage?.querySelector('.rv-veil');
const tabs = document.getElementById('rv-tabs');
const fill = stage?.querySelector('.rv-progress span');
const loadingNote = stage?.querySelector('.rv-loading');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const LIST = typeof ingredients !== 'undefined' ? ingredients : [];
const N = 7;
const T0 = 0.34, T1 = 0.84, SEG = (T1 - T0) / N;
const FALL0 = 0.06, LAND = 0.6;
const SLUGS = ['lysine', 'olive-leaf', 'reishi', 'astragalus', 'zinc', 'vitamin-d3', 'selenium'];
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const smooth = (a, b, t) => { const x = clamp((t - a) / (b - a)); return x * x * (3 - 2 * x); };
const lerp = (a, b, x) => a + (b - a) * x;

let mode = 'film'; // film | live | static
let set = null;    // { name, frames: Image[], ready: bool[], track, size }
let scene = null;
let pending = false;
let shown = -1;

/* ---------- ingredient UI ---------- */
function orbHTML(item) { return `<div class="orb-image botanical ${item.visual}"></div>`; }
const falling = []; const grains = []; const ring = [];
function buildUI() {
  if (!layer || falling.length || LIST.length !== N) return;
  LIST.forEach((item, i) => {
    const o = document.createElement('div'); o.className = 'rv-orb'; o.innerHTML = orbHTML(item); layer.append(o); falling.push(o);
    const g = []; for (let k = 0; k < 7; k++) { const d = document.createElement('i'); d.className = 'rv-grain'; layer.append(d); g.push(d); }
    grains.push(g);
    const r = document.createElement('div'); r.className = 'rv-ring';
    r.innerHTML = `${orbHTML(item)}<p></p>`; r.querySelector('p').textContent = item.name;
    const amt = document.createElement('span'); amt.textContent = item.amount; r.querySelector('p').append(amt);
    layer.append(r); ring.push(r);
    const b = document.createElement('button'); b.type = 'button'; b.textContent = String(i + 1);
    b.setAttribute('aria-label', `${item.name}, ${item.amount} per serving`);
    b.addEventListener('click', () => goTo(i)); tabs?.append(b);
  });
}
function show(i) {
  if (i === shown || !LIST[i]) return;
  const first = shown < 0; shown = i; const item = LIST[i];
  const apply = () => {
    const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    set('rv-kind', item.kind); set('rv-name', item.name); set('rv-amount', item.amount);
    set('rv-description', item.description); set('rv-note', item.note); set('rv-count', `${i + 1} of ${N}`);
    const a = document.getElementById('rv-link'); if (a) a.href = '/ingredients.html#' + SLUGS[i];
    detail?.classList.remove('changing');
  };
  if (first || mode === 'static') apply(); else { detail?.classList.add('changing'); setTimeout(apply, 180); }
  tabs?.querySelectorAll('button').forEach((b, k) => b.setAttribute('aria-current', String(k === i)));
}
function goTo(i) {
  if (mode === 'static') { show(i); return; }
  const t = T0 + (i + LAND + 0.15) * SEG;
  const top = section.getBoundingClientRect().top + scrollY;
  scrollTo({ top: top + t * (section.offsetHeight - stage.clientHeight), behavior: 'smooth' });
}

/* ---------- frames ---------- */
function portrait() { return innerWidth <= 850 || innerWidth / innerHeight < 0.9; }
async function loadSet(name) {
  const base = `/preview/product-experience/reveal/${name}/`;
  const meta = await fetch(base + 'track.json').then(r => { if (!r.ok) throw new Error('track'); return r.json(); });
  const s = { name, track: meta.track, size: meta.size, frames: new Array(meta.frames), ready: new Array(meta.frames).fill(false), failed: 0 };
  set = s;
  // Coarse pass first (every 8th, then 4th, 2nd, all) so scrubbing works almost at once.
  const order = []; const seen = new Set();
  for (const step of [8, 4, 2, 1]) for (let f = 0; f < meta.frames; f += step) if (!seen.has(f)) { seen.add(f); order.push(f); }
  if (!seen.has(meta.frames - 1)) order.splice(1, 0, meta.frames - 1);
  let done = 0; let next = 0;
  const worker = async () => {
    while (next < order.length && set === s) {
      const f = order[next++]; const img = new Image(); img.decoding = 'async';
      img.src = `${base}${String(f).padStart(3, '0')}.webp`;
      try { await img.decode(); s.frames[f] = img; s.ready[f] = true; } catch { s.failed++; }
      done++;
      if (loadingNote) { loadingNote.hidden = done > order.length * 0.3; loadingNote.textContent = `Loading ${Math.round(done / order.length * 100)}%`; }
      if (s.failed > 6 && !s.ready[0]) throw new Error('frames');
      schedule();
    }
  };
  await Promise.all([worker(), worker(), worker(), worker()]);
  if (!s.ready.some(Boolean)) throw new Error('frames');
}
function nearest(f) {
  if (!set) return null;
  for (let d = 0; d < set.frames.length; d++) {
    if (set.ready[f - d]) return f - d;
    if (set.ready[f + d]) return f + d;
  }
  return null;
}

/* ---------- live 3D fallback ---------- */
async function startLive() {
  mode = 'live'; if (film) film.hidden = true; if (live) live.hidden = false; stage.classList.add('live');
  try { const { createScene } = await import('./scene.js'); scene = await createScene(live); schedule(); }
  catch { goStatic(); }
}
function goStatic() {
  mode = 'static'; section.classList.add('static'); schedule();
}

/* ---------- drawing ---------- */
function progress() {
  if (mode === 'static') return 0.6;
  const distance = section.offsetHeight - stage.clientHeight;
  return distance > 0 ? clamp(-section.getBoundingClientRect().top / distance) : 0;
}
function view(t, W, H, iw, ih) {
  // On phones, push in a little and lift the jar during the pour so the breakdown has room below.
  const k = portrait() && mode === 'film' ? smooth(.2, .33, t) * (1 - smooth(.86, .95, t)) : 0;
  const s = Math.max(W / iw, H / ih) * (1 + .2 * k);
  return { s, dx: (W - iw * s) / 2, dy: (H - ih * s) / 2 - H * .1 * k };
}
function anchors(t, W, H) {
  if (mode !== 'live' && set) {
    const n = set.track.length; const x = t * (n - 1); const i = Math.floor(x); const j = Math.min(n - 1, i + 1); const u = x - i;
    const A = set.track[i]; const B = set.track[j];
    const [iw, ih] = set.size; const { s, dx, dy } = view(t, W, H, iw, ih);
    const P = k => ({ x: dx + lerp(A[k][0], B[k][0], u) * iw * s, y: dy + lerp(A[k][1], B[k][1], u) * ih * s });
    const m = P('m'); const l = P('l'); const w = lerp(A.w, B.w, u) * iw * s;
    const b = A.b ? P('b') : { x: l.x, y: l.y + (l.y - m.y) * 0.95 };
    return { m, l, b, w };
  }
  const box = live.getBoundingClientRect(); const host = stage.getBoundingClientRect();
  const f = scene?.mouth?.() ?? { x: .5, y: .3 };
  const m = { x: box.left - host.left + box.width * f.x, y: box.top - host.top + box.height * f.y };
  const w = Math.min(box.width, box.height) * 0.38;
  return { m, l: { x: m.x, y: m.y + w * 0.75 }, b: { x: m.x, y: m.y + w * 1.45 }, w };
}
function drawFrame(t) {
  const W = stage.clientWidth; const H = stage.clientHeight; const dpr = Math.min(devicePixelRatio || 1, 2);
  if (mode === 'live') { scene?.draw(-t * Math.PI * 2, smooth(.22, .34, t) * (1 - smooth(.84, .95, t))); return; }
  if (!film || !set) return;
  if (film.width !== Math.round(W * dpr) || film.height !== Math.round(H * dpr)) { film.width = Math.round(W * dpr); film.height = Math.round(H * dpr); }
  const f = nearest(Math.round(t * (set.frames.length - 1))); if (f === null) return;
  const img = set.frames[f]; const ctx = film.getContext('2d');
  const v = view(t, W, H, img.naturalWidth, img.naturalHeight);
  ctx.clearRect(0, 0, film.width, film.height);
  ctx.drawImage(img, v.dx * dpr, v.dy * dpr, img.naturalWidth * v.s * dpr, img.naturalHeight * v.s * dpr);
}
function place(el, x, y, extra = '') { el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0) ${extra}`; }

function draw() {
  pending = false;
  if (!stage) return;
  buildUI();
  const want = portrait() ? 'mobile' : 'desktop';
  if (mode === 'film' && set && set.name !== want) { const keep = set; loadSet(want).catch(() => { set = keep; }); }
  const t = progress();
  const W = stage.clientWidth; const H = stage.clientHeight;
  drawFrame(t);
  const a = anchors(t, W, H);
  stage.style.setProperty('--jx', `${(a.l.x / W * 100).toFixed(1)}%`);

  // Contact shadow under the jar.
  if (shadow) { shadow.style.opacity = String(smooth(.1, .3, t)); shadow.style.width = `${a.w * 1.5}px`; shadow.style.marginLeft = `${-a.w * .75}px`; shadow.style.height = `${a.w * .22}px`; shadow.style.marginTop = `${-a.w * .11}px`; place(shadow, a.b.x, a.b.y); }

  // Copy layers.
  if (intro) { const o = mode === 'static' ? 0 : 1 - smooth(.08, .15, t); intro.style.opacity = String(o); intro.style.transform = `translateY(${(1 - o) * -24}px)`; intro.style.visibility = o < .01 ? 'hidden' : 'visible'; }
  if (veil) veil.style.opacity = String(mode === 'static' ? 0 : 1 - smooth(.12, .2, t));
  const dOp = mode === 'static' ? 1 : smooth(.27, .33, t) * (1 - smooth(.86, .9, t));
  if (detail) { detail.style.opacity = String(dOp); detail.style.visibility = dOp < .01 ? 'hidden' : 'visible'; }
  const oOp = mode === 'static' ? 0 : smooth(.9, .96, t);
  if (outro) { outro.style.opacity = String(oOp); outro.style.visibility = oOp < .01 ? 'hidden' : 'visible'; }
  if (fill) fill.style.width = `${(t * 100).toFixed(2)}%`;

  // Which ingredient, and how far through its fall.
  const seg = (t - T0) / SEG; const index = clamp(Math.floor(seg), 0, N - 1); const u = seg - index;
  if (mode !== 'static') show(index);
  tabs?.querySelectorAll('button').forEach((b, k) => b.classList.toggle('done', mode !== 'static' && (k < index || (k === index && u > LAND)) && t >= T0));

  // Falling orb and trailing grains.
  const mobile = portrait();
  falling.forEach((el, i) => {
    const active = mode !== 'static' && !reduced.matches && i === index && t >= T0 && t < T1 && u > FALL0 && u < LAND + 0.04;
    if (!active) { el.style.opacity = '0'; grains[i].forEach(g => { g.style.opacity = '0'; }); return; }
    const k = smooth(FALL0, LAND, u);
    const sx = mobile ? a.m.x + W * (i % 2 ? .3 : -.3) : a.m.x + W * .2 + (i % 3) * W * .04;
    const sy = -80;
    const x = lerp(sx, a.m.x, k) + Math.sin(k * Math.PI) * (mobile ? 10 : 40) * (i % 2 ? 1 : -1);
    const y = lerp(sy, a.m.y - a.w * 0.05, k * k);
    const scale = lerp(1, .22, smooth(.55, 1, k));
    el.style.opacity = String(k < .9 ? 1 : (1 - k) / .1 + (u > LAND ? 0 : 0));
    place(el, x, y, `scale(${scale.toFixed(3)}) rotate(${(k * 120).toFixed(1)}deg)`);
    grains[i].forEach((g, j) => {
      const kk = Math.max(0, k - (j + 1) * .06);
      const gx = lerp(sx, a.m.x, kk) + Math.sin(kk * Math.PI) * 30 * (i % 2 ? 1 : -1) + (j % 2 ? 6 : -6) * (j / 2);
      const gy = lerp(sy, a.m.y, kk * kk) - j * 4;
      g.style.opacity = String(kk > 0 && k < .97 ? .8 - j * .09 : 0);
      place(g, gx, gy);
    });
  });

  // Soft glow on the label as each ingredient lands.
  if (glow) {
    let gl = 0;
    if (mode !== 'static' && t >= T0 && t < T1 + SEG) { const v = u - LAND; gl = v > 0 ? Math.sin(clamp(v / .38) * Math.PI) : 0; }
    glow.style.opacity = String((gl * .75).toFixed(3));
    const size = a.w * 1.6; glow.style.width = glow.style.height = `${size}px`; glow.style.margin = `${-size / 2}px 0 0 ${-size / 2}px`;
    place(glow, a.l.x, a.l.y, `scale(${(0.8 + gl * .3).toFixed(3)})`);
  }

  // Wide finish: all seven gathered around the jar.
  const fin = mode === 'static' ? 0 : smooth(.89, .97, t);
  const left = 4; const cx = a.l.x; const cy = (a.m.y + a.b.y) / 2 + (mobile ? 0 : 10);
  const short = mobile && H < 720;
  const span = short ? H * .6 : Math.min((a.b.y - a.m.y) * (mobile ? 2.6 : 1.7), H * (mobile ? .62 : .6));
  const gap = a.w * .5 + (mobile ? 44 : 120); const bow = mobile ? 8 : 54;
  ring.forEach((r, i) => {
    const side = i < left ? -1 : 1; const n = side < 0 ? left : N - left; const j = side < 0 ? i : i - left;
    const v = (j + .5) / n - .5;
    const x = cx + side * (gap + bow * (1 - (2 * v) ** 2) + (j % 2 && !mobile ? 64 : 0));
    const y = Math.min(cy + v * span + (short ? 18 : 0), H - (mobile ? 150 : 170));
    const k = smooth(i * .06, i * .06 + .5, fin);
    r.style.opacity = String(k);
    place(r, lerp(a.m.x, x, k), lerp(a.m.y, y, k) - (mobile ? 35 : 56), `scale(${lerp(.3, 1, k).toFixed(3)})`);
  });
}
function schedule() { if (!pending) { pending = true; requestAnimationFrame(draw); } }

/* ---------- start ---------- */
if (section && stage) {
  if (reduced.matches) goStatic();
  buildUI(); show(0);
  let started = false;
  const start = () => {
    if (started) return; started = true;
    const name = portrait() ? 'mobile' : 'desktop';
    loadSet(name).catch(() => { if (mode === 'film') startLive(); });
  };
  new IntersectionObserver(([e]) => { if (e.isIntersecting) start(); }, { rootMargin: '1500px 0px' }).observe(section);
  addEventListener('scroll', schedule, { passive: true });
  addEventListener('resize', schedule);
  reduced.addEventListener('change', () => { if (reduced.matches) goStatic(); else { mode = scene ? 'live' : 'film'; section.classList.remove('static'); schedule(); } });
  schedule();
}

// Physical product test checkout stays switched off unless a Stripe TEST link is configured.
import('./checkout-config.js').then(({ checkout }) => {
  if (!/^https:\/\/buy\.stripe\.com\/test_/.test(checkout.paymentLink)) return;
  const a = document.createElement('a'); a.className = 'availability'; a.href = checkout.paymentLink; a.textContent = 'Try the test checkout';
  document.querySelector('.moment-copy .availability')?.after(a);
}).catch(() => {});
