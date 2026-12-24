# Goal

Create an online game based on an old board game.

## Server side

1. AWS Lambda(s)
    - Python prefered, Typescript second prefrence.
2. Should allow multiple games to be running at the same time.
3. Users need to register
    - Permission to see games to join.
    - Permission to create a game.
4. Minimize AWS charges.
5. Use edge services where appropriate.
6. All orders from clients verified for being allowed.
7. Use Terraform

## Client side

1. Browser based.
    - Should run on mobile browsers as well as desktop

# Context

1. Original rules and other information are in the "Origianl Game Specs" directory.
    - Read for design purposes.
    - Can have original star chart.
    - Would like option of star chart based on actual galaxy/galaxies.

# Request

1. Create directory structure to support development.
    - Tree for Client
    - Tree for Server
    - Tree for project management

---

---

# What is left

## Open questions

None right now.

## Planned: housekeeping and sharing

## Planned: platform

### 7a. Subscription sale (FastSpring)

Split out of item 7 on 2026-12-23: the actual sale, built after item 7's rules work.

**Status 2026-12-24:** on sale to everyone, on FastSpring's live store (US$12 a year), with the terms of 2026-12-24.
- The billing Lambda's code is in the private VirtualChurchMusician repo (`starfall_billing/`), not in KnG, which is public. It writes items of its own (`subscription#<sub>`), not the user record. It takes live orders only (`accept_test_orders` off).
- Only a yearly product exists (`starfall-annual-subscription`), its quantity locked to one.
- Tested on the test store: purchase (also by a signed-in player on the Subscribe page), declined card, update, cancel, un-cancel, end. The reminders of 30, 15 and 7 days and of the day itself were tested on the live site.
- Renewal is opt-in in the checkout (Gerald's choice). A daily EventBridge schedule sends messages from the admins: 30, 15 and 7 days before a subscription that does not renew is up, and on the day; 45 and 15 days before one that renews by itself (California's law: 15 to 45 days). None to players who cancelled. FastSpring also sends its own reminders.
- Terms, section 7: a new price has to be set here (`billing.price`) more than 45 days before the first renewal at that price, so that the reminder tells it in time.

Left:
1. A first real purchase, to see FastSpring's live webhook arrive.
2. Not tried: a pause that takes effect, a real renewal, a failed renewal.
3. FastSpring's fee for subscriptions in KnG's terms.

- The Subscribe page replaces "coming soon": the Subscribe button with FastSpring's popup checkout (monthly or yearly), and a link to FastSpring's own account page to cancel or change the card.
- Payments (decided 2026-12-23, after looking at how KnG sells the VCM Server and MIDI Player): FastSpring through KnG's existing store, not Stripe. FastSpring is the seller of record (it collects and pays sales tax and VAT); KnG's flow is tested in the sandbox (`~/Projects/KnG/Prompts/FastSpring_implementation.md`).
  - In the KnG store: a Starfall subscription product (monthly, yearly) and its own Popup Checkout.
  - The billing code and its Terraform live in the private KnG repo (e.g. `src/starfall_billing/`, `terraform/starfall_billing.tf`), never in this public repo; it reuses the FastSpring API credentials and webhook secret KnG already keeps in SSM. Written fresh on KnG's pattern, not copied into this repo.
  - A billing Lambda of its own (function URL):
    - after the checkout popup closes, the browser sends it the order reference with the player's Cognito token; it checks the token, confirms the order with FastSpring's Orders API, and marks that account subscribed;
    - FastSpring webhooks (signature checked, as KnG's) for renewal, failed payment and cancellation mark it subscribed or not (check the exact subscription event names in FastSpring's docs). A separate webhook from VCM's; each ignores the other's products.
  - The billing Lambda updates the player's own record in Starfall's users table directly (fields such as `subscribed_until` and `fastspring_subscription`), so the change shows at once. Its IAM role may update only those fields of that table (a `dynamodb:Attributes` condition). Starfall's Terraform puts the table's name and ARN in SSM for the KnG Terraform to read. Fallback if that is not workable: a Cognito group "subscriber".
  - Cancelling and card changes: FastSpring's own customer account page (a link from Account), no billing pages of ours.
  - This public repo has only the Subscribe button with FastSpring's popup script (the store name is public), the billing URL, and code that reads `subscribed_until`.
- Check before building: FastSpring's fee for subscriptions in KnG's terms; the privacy page updated for payments (FastSpring as seller), and checked.

### 8. Ads (AWS only)

- Ads only when running on AWS; never on the local server. Players with a subscription (item 7) see none.
- Where (R44-8 in Done.md): the games list, Help and between turns; never on the map while playing. Who: everyone without a subscription, guests included. The game is for 13 and up.
- Signing up for Google AdSense (once Starfall is live on AWS with its privacy page; the applicant must be 18 or older):
  1. Sign in at adsense.google.com with a Google account and add the site. AdSense takes a whole domain, not a subdomain: the KnG domain is the site, and once it is approved the `starfall.` subdomain can show ads too (check this in AdSense's help when applying). So the KnG site's own pages must meet the content rules as well.
  2. Payee details: name and address (KnG Consulting or you), and US tax information (W-9) in AdSense's Payments section.
  3. Prove the site is yours: the AdSense code snippet in the page head (or its meta tag), and an `ads.txt` file at the root of the KnG domain (on the KnG site, not on starfall.) with the line AdSense gives.
  4. Google reviews the site: days to a few weeks. It wants original content, clear navigation, a privacy page, and nothing against its policies.
  5. After approval: ad units placed by hand (Auto ads suit a single-page app badly). Ads between turns: apply to Google's H5 Games Ads (the Ad Placement API, made for web games), which needs its own approval; until then, ordinary ad units only.
  6. Consent: AdSense's own Privacy & messaging tool (a Google-certified consent banner, free) for players in the EU, UK and Switzerland, and its US state privacy messages.
  7. Payment: Google mails a PIN to the address once earnings reach US$10; it pays once the balance passes US$100.
- The Subscribe button and its wording gain "no ads" once this is done.
- Check before building: the privacy page rewritten for ads and cookies (the ad company's data use, consent), and checked.

---

New items go at the end of the matching section unless you say otherwise. The full question-and-answer history (rounds 1–40 and every "Decisions Added" note) is in `Prompts/Done.md`, section "Decision history".
