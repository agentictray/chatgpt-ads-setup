# Launch it, then look after it

## Before Ads Manager

The person does these. You can't, and shouldn't:

1. Open an account at [ads.openai.com](https://ads.openai.com) with a work email. Get the country, currency and time zone right: they're locked after.
2. Brand name, logo and site icon. Changing the brand name later stops the ads until it's approved again.
3. Card and billing details. OpenAI may ask to verify the company.

OpenAI can draft a campaign from the website during sign-up. Don't launch it by accident. One advertiser found theirs set to the United States and 100 a day, though they sold in another country. Check country, budget and status.

## By hand

`launch.html` shows the ads first, then the settings. In Ads Manager you go the other way: Create > Create campaign > settings > ad group > ads. Dates may only be editable after the campaign exists, so keep it paused until they're right.

## You create it, paused

1. The person makes a key in Ads Manager > Settings > API keys and sets `OPENAI_ADS_API_KEY` on their own computer.
2. Run `send`. Show them what it would create: country, budget a day, groups, ads.
3. After a clear yes, run `send --go`.

Everything arrives paused, and the script has no way to turn it on. It stops if the account's currency isn't the campaign's. If it breaks halfway, run it again: it continues from `sent.json` and doesn't create anything twice.

For a conversions campaign, add `"event_setting_id": "ces_..."` to `campaign.json`. "Conversion bidding is not enabled" means OpenAI hasn't opened it for that account yet: start on clicks.

Then they check it in Ads Manager and turn on the ads, the groups and last the campaign.

## Nothing is showing

Go down this list and stop at the first yes:

1. Is the ad still in review, or rejected? Hold the mouse over "Not serving".
2. Rejected because of the page? Run `page` on it. 403 is the firewall, 404 a wrong link, 429 too many visits at once.
3. Is the account, the brand or the card waiting for approval?
4. Is something above it paused? Campaign, group and ad must all be on.
5. Is the target too low? Raise it a little, never over the limit from `price`.
6. Are the hints too narrow, or about something nobody asks? Write them again from a real moment.

After a fix, edit the ad and save it. That sends it back to review.

## Clicks, but no visits

Count visits tagged `utm_source=chatgpt` and compare them with the clicks they paid for. One agency was billed for 886 clicks and found 497 visits. Some gap is normal: people close the page before it loads, or say no to cookies. A big one? Send ads-support@openai.com the days and both numbers.

## Visits, but no sales

In this order:

1. Does the code count a sale? Buy once and look.
2. Does the page open on what the ad said?
3. Is it a slow purchase? Count the step before the sale.
4. Enough clicks to judge? `price` says how many.
5. Still nothing? The moment is wrong. Pause the group and try another.

## Each week

- Export the ads table, run `results`, pause what it says.
- One new ad for each one you paused, with a new reason to click.
- Change one thing at a time. A new ad and a new page in the same week teach you nothing.
- Raise a budget only on a group that sells under the limit, about 20% at a time.
- Ads Manager and Google Analytics won't match. Pick one to decide with and stay with it.
