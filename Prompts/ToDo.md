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
