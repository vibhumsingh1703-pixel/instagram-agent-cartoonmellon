# Instagram Agent — @cartoonmellon

Autonomous daily publishing for the Instagram Creator account @cartoonmellon using Meta's official Instagram API with Unified Login. Metricool is not used.

## What it does

- Creates original, family-friendly short-story episodes and matching AI illustrations.
- Maintains continuity across five-part story arcs.
- Converts generated artwork to JPEG and publishes one illustrated feed post per day directly to Instagram.
- Records successful publication dates to reduce accidental duplicate runs.
- Keeps credentials in GitHub Actions Secrets.

The editorial direction is cinematic microfiction, mystery/fantasy twists and cliffhangers. Stories and characters are original.

## Meta setup

This repository is configured for **Instagram API with Unified Login**, not the older Instagram Login API.

The app must be owned by a Meta business portfolio and use the **Manage messaging & content on Instagram** use case. The Unified Login setup uses Facebook Login for Business, the `graph.facebook.com` API host, and a Business Integration System User Access Token.

For this one-account publisher:

1. In Meta for Developers, open the app and go to **Use cases → Manage messaging & content on Instagram → Customize → API setup with Unified Login**.
2. Create or select a configuration that requests the minimum publishing permissions: `instagram_basic` and `instagram_content_publish`. Do not request ads, messaging or comment permissions unless the project later needs them.
3. Under **Generate access tokens**, authorize the Instagram professional account @cartoonmellon and generate its test access token.
4. Keep the token private. The app dashboard shows the token type and expiry for the selected configuration; check that expiry and replace the GitHub secret before it expires.
5. The agent resolves the shared Instagram account ID at runtime by calling `GET /me/assigned_instagram_accounts?fields=id,username` and selecting the exact username `cartoonmellon`. No hard-coded account ID is required.

Meta's Unified Login onboarding flow also supports customer-facing login via an HTTPS redirect URL and server-side code exchange. This repository is a single-account scheduled publisher, not a multi-client onboarding website; it does not implement a public OAuth callback or customer login flow.

## Required GitHub Actions secrets

Open **Repository → Settings → Secrets and variables → Actions**:

- `OPENAI_API_KEY` — generates story text and illustrations.
- `INSTAGRAM_ACCESS_TOKEN` — the access token generated for this app's Unified Login configuration.

The workflow supplies `INSTAGRAM_USERNAME=cartoonmellon`, timezone and Graph API version. An optional `INSTAGRAM_USER_ID` secret, if present from an earlier setup, is checked against Meta's runtime account lookup; remove it if stale.

Never paste tokens, app secrets or API keys into chat, source code, issues, or commits. Do not add the Meta App Secret to this publisher unless a server-side OAuth code-exchange flow is deliberately implemented.

## Publishing flow and schedule

GitHub Actions runs daily at 04:20 UTC (09:50 India time). It generates a story and JPEG image, makes the image publicly reachable from this repository, creates an Instagram media container, checks that the container is ready, and calls `media_publish` through `graph.facebook.com`.

Meta requires the image URL to be publicly accessible and supports JPEG for image publishing. The agent therefore converts generated artwork to JPEG before publishing.

Run manually from **Actions → Daily Instagram Agent → Run workflow**. A manual run can publish immediately; do not run it just to test credentials unless you are ready for a real post.

## Webhooks

The publisher does not consume DMs, comments or real-time event notifications, so it does not use webhook subscriptions. Webhooks are separate from the publishing calls. If Meta requires webhook configuration for a future app feature or onboarding flow, implement a real HTTPS callback and verification endpoint before enabling subscriptions; do not use a normal website URL as a callback.

## Boundaries and operational notes

- No Instagram password is stored.
- No Metricool API or subscription is required.
- This version publishes feed image posts only. It does not automate comment replies, DMs, moderation, or comprehensive insights.
- It does not mass-follow, mass-like, send unsolicited DMs, or spam comments.
- Instagram API publishing is subject to Meta's permissions, token validity, media requirements and rate limits.
- A manual workflow run can publish a real post. Do not use it as a harmless credential test.
- If a publish request times out after Meta accepted it, check the Instagram account before manually rerunning; a network timeout can leave the outcome uncertain.

## Local development

Python 3.11+. Install requirements, copy `.env.example` to `.env`, fill credentials, then run `python -m src.agent`. Never commit `.env`.
