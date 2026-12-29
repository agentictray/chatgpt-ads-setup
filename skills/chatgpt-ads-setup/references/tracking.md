# Count the sales

Set this up before the first dollar. You can't go back and count.

## Pick one event

| They sell | Count | Event |
|---|---|---|
| Something people buy the same day | the order | `order_created` |
| Software with a free trial | the trial | `trial_started` |
| Software with a free account | the sign-up | `registration_completed` |
| A service, or anything over a few hundred dollars | the booked call or the form | `appointment_scheduled`, `lead_created` |

Big or slow purchase? Count the step before the sale. People compare in ChatGPT and often pay weeks later, somewhere else. Counting only the sale can make a working ad look dead.

One event per campaign, and it can't be changed after. A custom event can't be the goal.

## Put the code in

`build` writes `chatgpt-ads/pixel.html` with both parts:

1. The loader, on every page, high up in `<head>`. The Pixel ID comes from Ads Manager > Conversions.
2. The event, on the page people see right after they buy, book or sign up. Never on the button: a click isn't a sale.

Then:

- Amounts are whole numbers in the smallest unit. $129.00 is `12900`.
- Put in the real total of each order, not the example.
- Ask for cookie consent? Load it only after a yes. In Europe and the UK that's usually the rule.
- Google Tag Manager works: loader on all pages, event on the thank-you page.
- Security policy (CSP) on the site? Allow `https://bzrcdn.openai.com` in `script-src` and `connect-src`, and `https://bzr.openai.com` in `connect-src` and `img-src`.
- Every ad click arrives with a tag called `oppref`. A redirect that drops it loses the sale. `page` checks this.
- A checkout on another domain needs the code there too.

Test it: add `debug: true` next to the Pixel ID, buy once, and look in the browser console, then in Ads Manager > Conversions. Take `debug` off after.

Have a developer? The [Conversions API](https://developers.openai.com/ads/conversions-api) sends the same event from the server, and OpenAI says it's more reliable than the pixel alone. Use both with the same `event_id`, so a sale isn't counted twice. The key stays on the server.

Exact code and events: [pixel](https://developers.openai.com/ads/measurement-pixel), [events](https://developers.openai.com/ads/supported-events).

## Clicks first, or sales first?

- **No sales counted yet:** goal `clicks`. OpenAI has nothing to learn from.
- **The pixel already counts real sales from your site every week:** goal `conversions`. You still pay per click, but OpenAI looks for people who buy.
- **Started on clicks and sales are coming in:** make a new campaign with the `conversions` goal and run it next to the old one for a few weeks. The goal can't be changed on the old one.

VistaPrint's sales got about 90% cheaper after that change. Read the limits of that number in [evidence.md](evidence.md) before you repeat it.
