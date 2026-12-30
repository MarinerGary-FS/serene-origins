# SO-01 card checkout on the site

Customers can pay by card on the jar page without leaving it. Stripe's embedded payment form opens inside
the jar page (`/jar`, served from `product.html`); card details go to Stripe and never touch this site. It is separate from the LaunchPass membership
on `community.html`, and sits beside the eBay button (item 227682035057).

The card button is hidden until Stripe keys are added in Vercel, so deploying this code changes nothing on its own.

| File | Job |
| --- | --- |
| `api/checkout.mjs` | Vercel function. Holds the price, shipping charge and countries, and starts the payment |
| `public/ingredient-preview/checkout.js`, `checkout.css` | The button and the payment panel on the jar page |
| `tests/checkout.test.mjs` | Run with `node --test tests/*.test.mjs` |

An earlier plan used Stripe Payment Links, which send the customer to a Stripe page. The noindexed homepage preview at
`/preview/product-experience` still has that test link slot (`checkout-config.js`); it is unused.

## 1. Create the account

Sign up at <https://dashboard.stripe.com/register>. Describe the business as what it is: a botanical and nutrient dietary
supplement sold online. Stripe [prohibits](https://stripe.com/legal/restricted-businesses) "nutraceuticals that are not
safe or make harmful claims", so keep the site's copy free of treatment claims. Choose a discreet statement
descriptor, because it appears on customers' card statements.

## 2. Try it with test keys

In Stripe, open the sandbox or test mode, then Developers > API keys. In Vercel, open the `serene-origins`
project > Settings > Environment Variables and add these for **Preview** only:

| Name | Value |
| --- | --- |
| `STRIPE_PUBLISHABLE_KEY` | `pk_test_…` |
| `STRIPE_SECRET_KEY` | `sk_test_…`, marked Sensitive |

Never put keys in the repository, a chat or an email. Redeploy the preview, then pay with card
`4242 4242 4242 4242`, any future date and any CVC. The real site ignores test keys.

## 3. Go live

1. Finish Stripe's account activation (identity and bank details).
2. Check the price and shipping in `api/checkout.mjs`. Shipping is $14.33 flat per order, whatever the quantity (Leo, 30 Dec 2026).
3. In Stripe, turn on customer emails for successful payments, and your own notification for each payment.
4. Decide on sales tax. After setting up Stripe Tax with your origin address and registrations, add `STRIPE_TAX` = `on`.
   Until then no tax is charged.
5. In Vercel, add the live `pk_live_…` and `sk_live_…` keys for **Production** only, plus `STRIPE_LIVE_ORDERS` = `on`,
   and redeploy. Removing `STRIPE_LIVE_ORDERS` and redeploying closes card ordering again.

Each paid order appears in Stripe under Payments with the delivery address. Shipping it is manual, and stock is not
shared with eBay, so keep the eBay quantity in step with card orders.
