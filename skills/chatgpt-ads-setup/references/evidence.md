# Where the numbers come from

Say who measured it and what's weak about it. None of these is a promise.

## What a click costs

| Who | Paid per click | What came out |
|---|---|---|
| [StubGroup's client](https://stubgroup.com/case-study/chatgpt-ads-case-study/), compliance | $0.76 | leads at $92, but Google's leads bought far more often |
| [Workshop Digital](https://www.workshopdigital.com/blog/chatgpt-ads-for-b2b/), B2B | $3.14 | 739 clicks, 0 good leads |
| [SE Ranking](https://seranking.com/blog/how-to-advertise-on-chatgpt/), software | $3.16 | 1,263 clicks, almost no sign-ups |
| [SmartSites](https://www.alexmelen.com/insights/chatgpt-ads-cost/), agency | $7.79 | $31,521 spent, about $102 per action |
| Symphonic Digital, [reported here](https://rankscope.ai/blog/chatgpt-ads-cost) | about $9 | 0 leads |
| Grow My Ads, same page | $13 | 0 |

One account each, June to December 2026. That's why the script compares a US limit with $0.76 and $3.

## Free beats paid, for now

US online shops, data to August 2026: a visit from a normal ChatGPT answer brought $3.27 in sales, a paid ChatGPT ad visit $0.89, a paid Google visit $2.45. 73 of 87 shops that bought both kinds of ad sold nothing through ChatGPT's. ([study](https://ecommerceresearch.org/chatgpt-ads/Kaiser-Schulze-2026-Can-Advertising-Fund-Free-AI.pdf), [summary](https://www.searchenginejournal.com/google-search-chatgpt-ad-revenue-per-visit/595596/)) Not peer reviewed. Counts only same-visit sales.

## Changing the goal from clicks to sales

OpenAI's own customer stories, told by the company selling the ads:

- [VistaPrint](https://openai.com/ads/customers/vistaprint/): cost per order down about 90%, $5.90 back per $1. Two campaigns one after the other, not a split test.
- [Flipsnack](https://openai.com/ads/customers/flipsnack/): cost per sign-up down about 75%. One week against one week.
- [WeightWatchers](https://openai.com/ads/customers/weightwatchers/): about 30%.

The careful one: [Omnilux](https://openai.com/ads/customers/omnilux/) turned ads on in half the regions and off in the rest. New orders went up 1.7%.

## What works in an ad

- **Sell the moment.** [Loop](https://openai.com/ads/customers/loop/) got more from "festival earplugs" than "earplugs".
- **Match the page.** [Jotform](https://openai.com/ads/customers/jotform/) got 2.5 times the sign-ups with a page for each use.

OpenAI's own customer stories. Use them to choose what to try first.

## Missing clicks

One agency was billed for 886 clicks and found 497 visits. ([MediaPost](https://www.mediapost.com/publications/article/420085/missing-clicks-traffic-ai-hallucinations-still-r.html)) One account.

## How the script decides

- **Clicks before you can judge:** the number after which zero sales would happen less than 5% of the time if your rate were true. At 2 in 100 it's 149.
- **Pause:** the ad sold so little for its cost that luck explains it less than 5% of the time (Poisson). With many ads, one in 20 good ones can still look bad. Look before you pause.
