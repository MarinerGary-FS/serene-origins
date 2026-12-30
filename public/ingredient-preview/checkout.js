// On-site card checkout for the jar. Adds nothing to the page unless /api/checkout says ordering is open.
// The payment form is Stripe's, inside Stripe's own frame: card details never touch this site.
// It opens in the page, not in a <dialog>, because bank security checks can appear outside the form
// and an open modal would block them.
const STRIPE_JS = 'https://js.stripe.com/endive/stripe.js';
const layout = document.querySelector('.product-layout');
const panel = document.getElementById('checkout');
const title = document.getElementById('checkout-title');
const note = document.getElementById('checkout-note');
const mount = document.getElementById('checkout-form');
const retry = document.getElementById('checkout-retry');
const back = document.getElementById('checkout-back');
const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

let config;
let form = null; // The mounted Stripe form
let attempt = 0; // Ignores a slow response after the customer has gone back
let buyButton;

const api = async (path, options) => {
  const response = await fetch('/api/checkout' + path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
};

let stripeLoading;
function loadStripe() {
  stripeLoading ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = STRIPE_JS;
    script.onload = () => resolve(window.Stripe(config.publishableKey));
    script.onerror = () => { stripeLoading = undefined; script.remove(); reject(new Error('Stripe.js blocked')); };
    document.head.append(script);
  });
  return stripeLoading;
}

function show(heading, message, { canRetry = false } = {}) {
  title.textContent = heading;
  note.textContent = message;
  retry.hidden = !canRetry;
}

function clearForm() {
  attempt += 1;
  form?.destroy();
  form = null;
  mount.replaceChildren();
}

function openPanel() {
  layout.hidden = true;
  panel.hidden = false;
  panel.scrollIntoView({ block: 'start', behavior: 'instant' });
  title.focus({ preventScroll: true });
}

function closePanel() {
  clearForm();
  panel.hidden = true;
  layout.hidden = false;
  buyButton?.focus();
}

const testNote = () => (config.test ? ' This is a test checkout: no money moves and nothing ships.' : '');

function confirmed() {
  clearForm();
  show('Thank you. Your order is in.', 'We have your payment and delivery address, and will prepare your jar for shipping.' + testNote());
  back.textContent = 'Back to the jar';
  title.focus({ preventScroll: true });
}

async function start() {
  clearForm();
  const current = attempt;
  const quantity = Number(document.getElementById('quantity')?.textContent) || 1;
  show('Complete your order', 'Loading secure payment…');
  try {
    const stripe = await loadStripe();
    const { clientSecret } = await api('', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quantity }),
    });
    if (current !== attempt) return;
    const created = await stripe.createEmbeddedCheckoutPage({
      fetchClientSecret: async () => clientSecret,
      onComplete: confirmed,
    });
    if (current !== attempt) { created.destroy(); return; }
    form = created;
    form.mount(mount);
    show('Complete your order', 'Pay securely by card without leaving this page. Payments are handled by Stripe.' + testNote());
  } catch {
    if (current !== attempt) return;
    clearForm();
    show('Checkout did not load', 'You have not been charged. Check your connection and try again.', { canRetry: true });
  }
}

function addBuyButton() {
  const price = document.querySelector('.price-line');
  if (!price) return;
  const block = document.createElement('div');
  block.className = 'buy-block';
  buyButton = document.createElement('button');
  buyButton.type = 'button';
  buyButton.id = 'buy-now';
  buyButton.className = 'primary-button';
  buyButton.textContent = 'Buy now with card';
  const terms = document.createElement('p');
  terms.className = 'purchase-note';
  terms.textContent = `Pay by card on this page. ${usd.format(config.shippingCents / 100)} shipping per order, US addresses only.${testNote()}`;
  // Quantity belongs beside the button that uses it.
  const quantity = document.querySelector('.quantity-control');
  if (quantity) quantity.hidden = false;
  block.append(...(quantity ? [quantity] : []), buyButton, terms);
  price.after(block);
  // The page's own copy only describes eBay orders.
  const closed = document.getElementById('site-ordering-note');
  if (closed) closed.hidden = true;
  const ebayDelivery = document.getElementById('delivery-terms');
  if (ebayDelivery) {
    const cardDelivery = document.createElement('p');
    cardDelivery.textContent = `You can also pay by card on this page. Card orders ship within the United States for ${usd.format(config.shippingCents / 100)} per order.`;
    ebayDelivery.after(cardDelivery);
  }
  buyButton.addEventListener('click', () => {
    history.pushState({ checkout: true }, '', '#checkout');
    openPanel();
    start();
  });
}

async function showReturn(id) {
  // Remove the order reference so a refresh or shared link does not show it again.
  history.replaceState(null, '', location.pathname);
  openPanel();
  show('Checking your order', 'One moment.');
  try {
    const { status } = await api('?session_id=' + encodeURIComponent(id));
    if (status === 'complete') confirmed();
    else show('Payment not completed', 'Your payment did not go through. You can go back to the jar and try again.');
  } catch {
    show('We could not confirm your order here', 'If your payment went through, you do not need to pay again. Check your bank or email before retrying.');
  }
}

async function init() {
  if (!layout || !panel) return;
  try { config = await api(''); } catch { return; }
  if (!config.open) return;
  addBuyButton();
  retry.addEventListener('click', start);
  back.addEventListener('click', () => {
    if (history.state?.checkout) history.back(); // popstate closes the panel
    else closePanel();
  });
  addEventListener('popstate', () => {
    if (location.hash === '#checkout') { openPanel(); start(); }
    else if (!panel.hidden) closePanel();
  });
  const returned = new URLSearchParams(location.search).get('order');
  if (returned) showReturn(returned);
  else if (location.hash === '#checkout') history.replaceState(null, '', location.pathname);
}
init();
