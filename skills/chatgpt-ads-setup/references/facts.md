# How ChatGPT ads work today

Read on 28 December 2026. Pages at help.openai.com move often: if a link fails, search for its title.

## Who can buy

- Anyone with a company in a listed country, at [ads.openai.com](https://ads.openai.com). OpenAI still calls it a beta. ([FAQ](https://help.openai.com/en/articles/20001220-chatgpt-ads-faq-for-advertisers))
- "The legal entity" that runs the ads and pays the bill has to be in one of the countries below. Where the customers are is a separate setting. ([availability](https://help.openai.com/articles/20001245))
- Not listed? You can open an account and wait, or go through one of OpenAI's partners.
- Country, currency and time zone can't be changed once the account exists. ([account setup](https://help.openai.com/articles/20001213))

**Europe:** Austria, Belgium, Bulgaria, Croatia, Cyprus, Czech Republic, Denmark, Estonia, Finland, France, Germany, Greece, Hungary, Iceland, Ireland, Italy, Latvia, Liechtenstein, Lithuania, Luxembourg, Malta, Netherlands, Norway, Poland, Portugal, Romania, Serbia, Slovakia, Slovenia, Spain, Sweden, Switzerland, Turkey, Ukraine, United Kingdom

**Americas:** Argentina, Bolivia, Brazil, Canada, Chile, Colombia, Costa Rica, Dominican Republic, Ecuador, El Salvador, Guatemala, Mexico, Panama, Paraguay, Peru, Puerto Rico, United States, Uruguay

**Asia and Pacific:** Australia, Azerbaijan, Bangladesh, Cambodia, India, Indonesia, Japan, Kazakhstan, Korea, Malaysia, New Zealand, Pakistan, Philippines, Singapore, Sri Lanka, Taiwan, Thailand, Uzbekistan, Vietnam

**Middle East and Africa:** Algeria, Bahrain, Egypt, Iraq, Israel, Jordan, Kenya, Kuwait, Lebanon, Morocco, Nigeria, Oman, Qatar, Saudi Arabia, South Africa, Tunisia, United Arab Emirates

## Who sees them

- Logged-in adults on Free and Go. Plus, Pro, Business, Enterprise and Education have no ads. ([OpenAI](https://openai.com/index/testing-ads-in-chatgpt/))
- The ad sits apart from the answer and doesn't change it. You never see the chat.
- ChatGPT writes its own short line above your ad, saying why it fits. You don't write that line. ([how it works](https://openai.com/index/building-chatgpt-ad-stack/))
- Often no ad is shown at all. That's normal.

## What it costs

- You pay per click, or per 1,000 views. Never per sale, even when the goal is sales. ([budgets](https://help.openai.com/articles/20001210))
- Smallest daily budget: $25 US, €15, £15, 25 AUD, 25 CAD, 20 CHF, ¥2,500, ₹725. The script knows the other 29.
- One day can spend twice the daily budget. A week, Sunday to Saturday, never more than 7 times.
- **Target CPC** is the average you want to pay for a click, **Target CPA** for a sale. They're goals, not ceilings. ([bidding](https://help.openai.com/articles/20001634))
- Max Bid and Max CPC are going away: 1 January 2027 for software, the week of 4 January for old campaigns in Ads Manager. Don't set up anything new on them.

## Sizes

| Part | Limit | OpenAI suggests |
|---|---|---|
| Title | 3 to 50 characters | 16 to 24 |
| Text | up to 100 | 32 to 48 |
| Picture | square, PNG or JPG, at least 640 x 640 | up to 1200 x 1200 for bulk upload |
| Link | up to 2,048 characters, one page per ad | the page that sells exactly that |

([launching](https://help.openai.com/articles/20001209), [ads](https://help.openai.com/articles/20001212), [campaigns by API](https://developers.openai.com/ads/campaign-management)). Ads with 4 to 6 pictures exist too, as an open beta. Start with one picture.

## What you can't advertise

From the [ad policies](https://openai.com/policies/ad-policies/), updated 21 December 2026:

- **Banned:** adult content and dating apps, alcohol, tobacco and vaping, gambling, cannabis, politics, single job or house listings, counterfeits, weight-loss and detox claims.
- **Only with OpenAI's approval, US only:** health, dental, supplements, insurance, credit cards, loans, mortgages, brokers. Lawyers: licensed, US only.
- **The page counts too.** It has to match the ad. "Advertiser URLs and ad landing pages may not link to Instagram", or straight into a messaging chat. A contact button for messages on a normal site is fine.
- An ad can't look like ChatGPT wrote it. No claims you can't back up.
- Collecting leads for someone else? Say so before you take anyone's details.

This is a summary. Close call? Read the policy itself.

## The robot that checks your page

`OAI-AdsBot` opens every page you advertise. Block it and the ad can't be approved. Its addresses are at [openai.com/adsbot.json](https://openai.com/adsbot.json). robots.txt can say yes while the firewall says no. ([crawler help](https://help.openai.com/articles/20001243))
