// Preview only: the physical product test checkout stays off unless a Stripe TEST link is configured.
import('./checkout-config.js').then(({ checkout }) => {
  if (!/^https:\/\/buy\.stripe\.com\/test_/.test(checkout.paymentLink)) return;
  const a = document.createElement('a'); a.className = 'availability'; a.href = checkout.paymentLink; a.textContent = 'Try the test checkout';
  document.querySelector('.moment-copy .availability')?.after(a);
}).catch(() => {});
