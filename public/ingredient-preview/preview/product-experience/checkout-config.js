// SO-01 physical product checkout (preview). Separate from the LaunchPass/Discord membership.
// Paste a Stripe Payment Link created in TEST mode (it starts with https://buy.stripe.com/test_).
// Live links are refused here on purpose: live payments stay off until pricing and
// fulfilment are approved. Setup steps: docs/so-01-checkout.md
export const checkout = {
  paymentLink: '',
  price: '$49.99', // plus shipping
};
