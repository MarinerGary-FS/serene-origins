// Run with: node --test tests/
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { afterEach, test } from 'node:test';
import { GET, POST, PRICE_CENTS, settings } from '../api/checkout.mjs';

const TEST = { STRIPE_SECRET_KEY: 'sk_test_x', STRIPE_PUBLISHABLE_KEY: 'pk_test_x', VERCEL_ENV: 'preview' };
const LIVE = { STRIPE_SECRET_KEY: 'sk_live_x', STRIPE_PUBLISHABLE_KEY: 'pk_live_x', VERCEL_ENV: 'production', STRIPE_LIVE_ORDERS: 'on' };
const realFetch = globalThis.fetch;
const realEnv = { ...process.env };
afterEach(() => { globalThis.fetch = realFetch; process.env = { ...realEnv }; });

const stub = (body, ok = true) => {
  const calls = [];
  globalThis.fetch = async (url, options) => { calls.push({ url, options }); return Response.json(body, { status: ok ? 200 : 400 }); };
  return calls;
};
const post = body => POST(new Request('https://site.test/api/checkout', { method: 'POST', body: JSON.stringify(body) }));

test('ordering stays closed unless the keys fit the environment', () => {
  assert.equal(settings({}), null);
  assert.equal(settings({ ...TEST, STRIPE_PUBLISHABLE_KEY: 'pk_live_x' }), null, 'mixed keys');
  assert.equal(settings({ ...TEST, VERCEL_ENV: 'production' }), null, 'test keys on the real site');
  assert.equal(settings({ ...LIVE, STRIPE_LIVE_ORDERS: undefined }), null, 'live keys without the switch');
  assert.equal(settings({ ...LIVE, VERCEL_ENV: 'preview' }), null, 'live keys on a preview');
  assert.equal(settings(TEST).mode, 'test');
  assert.equal(settings(LIVE).mode, 'live');
});

test('the price comes from the server, whatever the browser sends', async () => {
  Object.assign(process.env, TEST);
  const calls = stub({ client_secret: 'cs_secret' });
  const response = await post({ quantity: 2, price: 1, unit_amount: 1 });
  assert.deepEqual(await response.json(), { clientSecret: 'cs_secret' });
  const sent = calls[0].options.body;
  assert.equal(sent.get('line_items[0][price_data][unit_amount]'), '5499');
  assert.equal(sent.get('line_items[0][quantity]'), '2');
  assert.equal(sent.get('ui_mode'), 'embedded_page');
  assert.equal(sent.get('return_url'), 'https://site.test/product.html?order={CHECKOUT_SESSION_ID}');
});

test('bad quantities never reach Stripe', async () => {
  Object.assign(process.env, TEST);
  const calls = stub({});
  for (const quantity of [0, -1, 11, 1.5, '2', null, undefined]) assert.equal((await post({ quantity })).status, 400);
  assert.equal(calls.length, 0);
});

test('the secret key and Stripe errors are not exposed', async () => {
  Object.assign(process.env, TEST);
  const open = await (await GET(new Request('https://site.test/api/checkout'))).text();
  assert.ok(!open.includes('sk_test_x'));
  stub({ error: { code: 'account_problem' } }, false);
  const log = console.error; console.error = () => {};
  const failed = await post({ quantity: 1 });
  console.error = log;
  assert.equal(failed.status, 502);
  assert.ok(!(await failed.text()).includes('account_problem'));
});

test('order lookup returns only the status and rejects odd ids', async () => {
  Object.assign(process.env, TEST);
  const calls = stub({ status: 'complete', customer_details: { email: 'private' } });
  const look = id => GET(new Request('https://site.test/api/checkout?session_id=' + encodeURIComponent(id)));
  assert.deepEqual(await (await look('cs_test_abc')).json(), { status: 'complete' });
  assert.equal((await look('../customers')).status, 400);
  assert.equal(calls.length, 1);
});

test('the price shown on the pages is the price charged', () => {
  for (const page of ['index.html', 'product.html']) {
    const html = readFileSync(new URL(`../public/ingredient-preview/${page}`, import.meta.url), 'utf8');
    const prices = html.match(/\$\d+\.\d{2}/g);
    assert.deepEqual([...new Set(prices)], [`$${(PRICE_CENTS / 100).toFixed(2)}`], page);
  }
});
