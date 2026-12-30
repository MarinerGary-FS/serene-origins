// On-site card checkout for the jar, using Stripe's embedded payment page. Setup: docs/so-01-checkout.md
// Calls Stripe over plain HTTPS because this site deploys without installing packages.
//
// GET  /api/checkout                 -> is ordering open, and the details the page needs
// GET  /api/checkout?session_id=...  -> status of a payment, for customers returning from their bank
// POST /api/checkout {quantity}      -> starts a payment

// Amounts live here, never in the browser, so a customer cannot change them.
export const PRICE_CENTS = 5499;
export const SHIPPING_CENTS = 1433; // Flat, per order, whatever the quantity. Matches the eBay listing.
export const MAX_QUANTITY = 10;
const SHIP_TO = ['US'];

const STRIPE_API = 'https://api.stripe.com/v1/checkout/sessions';
const STRIPE_VERSION = '2026-12-16.endive'; // Pairs with js.stripe.com/endive in checkout.js

const json = (body, status = 200) =>
  Response.json(body, { status, headers: { 'Cache-Control': 'no-store' } });

/** Returns the keys to use, or null while ordering is closed. */
export function settings(env = process.env) {
  const secret = env.STRIPE_SECRET_KEY?.trim() ?? '';
  const publishable = env.STRIPE_PUBLISHABLE_KEY?.trim() ?? '';
  const mode = /^(?:sk|rk)_(test|live)_/.exec(secret)?.[1];
  if (!mode || !publishable.startsWith(`pk_${mode}_`)) return null;
  // Real customers must never reach a test checkout: it would accept an order that is not real.
  if (mode === 'test' && env.VERCEL_ENV === 'production') return null;
  // Real charges need a deliberate switch as well as live keys, and only on the real site.
  if (mode === 'live' && (env.STRIPE_LIVE_ORDERS !== 'on' || env.VERCEL_ENV !== 'production')) return null;
  return { secret, publishable, mode, tax: env.STRIPE_TAX === 'on' };
}

export function sessionParams(quantity, origin, tax) {
  const params = new URLSearchParams({
    mode: 'payment',
    ui_mode: 'embedded_page',
    // Stay on the page unless the customer's bank or wallet needs a redirect.
    redirect_on_completion: 'if_required',
    return_url: `${origin}/product.html?order={CHECKOUT_SESSION_ID}`,
    'line_items[0][quantity]': String(quantity),
    'line_items[0][price_data][currency]': 'usd',
    'line_items[0][price_data][unit_amount]': String(PRICE_CENTS),
    'line_items[0][price_data][tax_behavior]': 'exclusive',
    'line_items[0][price_data][product_data][name]': 'Serene Origins Botanical + Nutrient Blend',
    'shipping_options[0][shipping_rate_data][type]': 'fixed_amount',
    'shipping_options[0][shipping_rate_data][display_name]': 'Standard shipping',
    'shipping_options[0][shipping_rate_data][fixed_amount][amount]': String(SHIPPING_CENTS),
    'shipping_options[0][shipping_rate_data][fixed_amount][currency]': 'usd',
    'shipping_options[0][shipping_rate_data][tax_behavior]': 'exclusive',
    'metadata[product]': 'SO-01',
  });
  SHIP_TO.forEach((country, i) => params.set(`shipping_address_collection[allowed_countries][${i}]`, country));
  if (tax) params.set('automatic_tax[enabled]', 'true');
  return params;
}

async function stripe(secret, path, body) {
  const response = await fetch(STRIPE_API + path, {
    method: body ? 'POST' : 'GET',
    headers: { Authorization: `Bearer ${secret}`, 'Stripe-Version': STRIPE_VERSION },
    body,
    signal: AbortSignal.timeout(15000),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(`Stripe ${response.status}: ${data.error?.code ?? data.error?.type ?? 'unknown'}`);
  return data;
}

export async function GET(request) {
  const config = settings();
  if (!config) return json({ open: false });

  const id = new URL(request.url).searchParams.get('session_id');
  if (id === null) {
    return json({
      open: true,
      test: config.mode === 'test',
      publishableKey: config.publishable,
      shippingCents: SHIPPING_CENTS,
    });
  }
  if (!/^cs_(test|live)_[A-Za-z0-9]+$/.test(id)) return json({ error: 'Unknown order.' }, 400);
  try {
    const session = await stripe(config.secret, `/${id}`);
    return json({ status: session.status });
  } catch (error) {
    console.error('checkout status failed:', error.message);
    return json({ error: 'We could not look up that order.' }, 502);
  }
}

export async function POST(request) {
  const config = settings();
  if (!config) return json({ error: 'Ordering is not open yet.' }, 503);

  const { quantity } = (await request.json().catch(() => null)) ?? {};
  if (!Number.isInteger(quantity) || quantity < 1 || quantity > MAX_QUANTITY) {
    return json({ error: `Choose between 1 and ${MAX_QUANTITY} jars.` }, 400);
  }
  try {
    const params = sessionParams(quantity, new URL(request.url).origin, config.tax);
    const session = await stripe(config.secret, '', params);
    return json({ clientSecret: session.client_secret });
  } catch (error) {
    console.error('checkout start failed:', error.message);
    return json({ error: 'Checkout could not start.' }, 502);
  }
}
