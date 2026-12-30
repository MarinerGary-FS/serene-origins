# SO-01 physical product checkout (test mode)

## What exists today (audit, Dec 2026)

- The live site is static: Vercel serves `public/ingredient-preview` with no build step and no server
  functions (`vercel.json`). The Next.js app in the repo is not what production serves.
- Membership checkout is LaunchPass (embed on `community.html`), which then connects members to Discord.
  It is a subscription product and is not touched by anything below.
- The product page (`product.html`) sends buyers to the eBay listing (item 227682035057) in a new tab. Its
  preview-only order dialog is still in the markup but nothing opens it. It takes no payment and says
  ordering is not open.
- No Stripe, Shopify or other product checkout code, keys or webhooks exist in the repo.

## Recommendation: Stripe Payment Links

It needs no server and no new code beyond a link, which suits the static site. Stripe's hosted page covers
everything Leo listed:

| Need | Payment Link setting |
| --- | --- |
| Shipping information | *Collect customers' addresses → Shipping address*, limited to the countries you ship to |
| Shipping charge | Add one or more *shipping rates* (flat rate is simplest) |
| Taxes | *Collect tax automatically* (Stripe Tax). Needs your origin address and registrations in Stripe Tax first |
| Order confirmation | Stripe receipt email (Settings → Customer emails → successful payments) plus the confirmation page below |
| Fulfilment | Each paid order appears in Stripe with the shipping address. Turn on email notifications for successful payments. A webhook or fulfilment app can come later |

It stays separate from the membership: different Stripe product, different link, and the button only appears in the
product preview, never on `community.html`.

## Steps for Leo (test mode only)

1. In the Stripe Dashboard, switch on **Test mode**.
2. Product catalogue → add **Serene Origins Botanical + Nutrient Blend**, one-off price **$54.99 USD**, with shipping charged on top through the shipping rate below.
3. Payment Links → New → that product. Set quantity adjustable (1–6), shipping address collection, a test shipping rate,
   and automatic tax if Stripe Tax is set up.
4. After payment → **Don't show confirmation page → redirect** to
   `https://<preview-domain>/preview/product-experience/order-confirmed.html`.
5. Copy the link (it starts with `https://buy.stripe.com/test_`) into
   `public/ingredient-preview/preview/product-experience/checkout-config.js` → `paymentLink`, or send it to Claude.

The preview code refuses any link that is not a test link, so a live link cannot be switched on by accident.
Pay with test card `4242 4242 4242 4242`, any future date, any CVC.

## Before going live (needs approval)

Final price, shipping rates and regions, Stripe Tax registrations, who fulfils orders and how fast, refund and
returns policy, and the regulatory review of the product copy.

Stripe references: [Payment Links](https://docs.stripe.com/payment-links),
[customise checkout](https://docs.stripe.com/payment-links/customize),
[tax on Payment Links](https://docs.stripe.com/tax/payment-links),
[collect addresses](https://docs.stripe.com/payments/collect-addresses).
