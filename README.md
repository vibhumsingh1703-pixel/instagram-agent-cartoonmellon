# Instagram Agent — @cartoonmellon

Autonomous daily publishing for the Instagram Creator account @cartoonmellon, using Meta's official Instagram API with Instagram Login. Metricool is not used.

## What it does
- Creates original, family-friendly short-story episodes and matching AI illustrations.
- Maintains continuity across five-part story arcs.
- Converts generated artwork to JPEG and publishes one illustrated feed post per day directly to Instagram.
- Records successful publication dates to reduce accidental duplicate runs.
- Keeps credentials in GitHub Actions Secrets.

The editorial direction is cinematic microfiction, mystery/fantasy twists and cliffhangers. Stories and characters are original.

## Meta setup required

The Instagram API with Instagram Login supports Instagram professional accounts, including Creator accounts, and does not require a Facebook Page to be linked.

1. Open [Meta for Developers](https://developers.facebook.com/apps/) and create a **Business** type app.
2. Add the **Instagram** product and choose **API setup with Instagram business login** (the current dashboard wording may vary).
3. Configure the Instagram login flow and request these permissions:
   - `instagram_business_basic`
   - `instagram_business_content_publish`
4. In the app's Instagram API setup, add/authorize the @cartoonmellon account and generate an access token.
5. Use the account's Instagram professional user ID shown by the setup, or call `GET https://graph.instagram.com/v27.0/me?fields=user_id,username` with the token. Confirm the username is `cartoonmellon`.
6. Add the three repository secrets below. Never paste tokens into chat, source code, issues, or commits.

For an app used only by its own app-role/test account, follow the dashboard's Standard Access setup. If Meta requires Advanced Access/App Review for the intended use, complete Meta's review before enabling external users. This project is for one account.

## Required GitHub Actions secrets

Open Repository → Settings → Secrets and variables → Actions:

- `OPENAI_API_KEY` — generates story text and illustrations.
- `INSTAGRAM_ACCESS_TOKEN` — long-lived Instagram User access token from the Meta app.
- `INSTAGRAM_USER_ID` — Instagram professional account ID for @cartoonmellon.

The app-dashboard token is documented by Meta as long-lived (60 days). It must be refreshed/replaced before expiry; this first version does not automatically rotate the GitHub secret. Keep the token private.

## Publishing flow and schedule

GitHub Actions runs daily at 04:20 UTC (09:50 India time). It generates a story and JPEG image, makes the image publicly reachable from this repository, creates an Instagram media container, checks that the container is ready, and calls `media_publish`.

Meta requires the image URL to be publicly accessible and supports JPEG for image publishing. The agent therefore converts the generated artwork to JPEG before publishing.

Run manually from Actions → Daily Instagram Agent → Run workflow. A manual run can publish immediately; do not run it just to test credentials unless you are ready for a real post.

## Boundaries and operational notes

- No Instagram password is stored.
- No Metricool API or subscription is required.
- This version publishes feed image posts only. It does not yet automate comment replies, DMs, moderation, or comprehensive insights.
- It does not mass-follow, mass-like, send unsolicited DMs, or spam comments.
- Instagram API publishing is subject to Meta's permissions, token validity, media requirements and rate limits.
- If a publish request times out after Meta accepted it, check the Instagram account before manually rerunning; a network timeout can leave the outcome uncertain.

## Local development

Python 3.11+. Install requirements, copy `.env.example` to `.env`, fill credentials, then run `python -m src.agent`. Never commit `.env`.
