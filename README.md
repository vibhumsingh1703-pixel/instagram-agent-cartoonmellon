# Instagram Agent — @cartoonmellon

Automated daily publishing for the Instagram Creator account @cartoonmellon using Meta's official Instagram API with Unified Login. The content-generation path is designed to use no paid API services.

## What it does

- Creates original, family-friendly short-story episodes and matching AI illustrations.
- Maintains continuity across five-part story arcs.
- Converts generated artwork to JPEG and publishes one illustrated feed post per day directly to Instagram.
- Records successful publication dates to reduce accidental duplicate runs.
- Keeps credentials in GitHub Actions Secrets.

The editorial direction is cinematic microfiction, mystery/fantasy twists and cliffhangers. Stories and characters are original.

## Free AI generation providers

- **Story text:** Google's Gemini Developer API, using the gemini-3.5-flash-lite model on Google's Free Tier. A Google AI Studio API key is required, but no billing account or payment method should be added. Free-tier quotas and model availability are controlled by Google and can change.
- **Illustrations:** Pollinations' documented Classic image endpoint at image.pollinations.ai. It requires no account, API key or payment. The documented limit is one image per 45 seconds per IP; service availability and rate limits are controlled by Pollinations.
- **Trend research:** Perplexity Agent API, using the official Python SDK and live web search. This is a paid, pay-as-you-go API (model tokens plus tool calls); it is optional and the publisher continues without it when `PERPLEXITY_API_KEY` is not configured.
- **Publishing:** Meta's official Instagram Graph API. Meta permissions, access-token validity and platform limits still apply.
- **Scheduling/runtime:** GitHub Actions. Usage is subject to GitHub's plan and runner limits.

There is no OpenAI dependency and no OpenAI API key is required.

## Create the free Gemini API key

1. Open [Google AI Studio API keys](https://aistudio.google.com/apikey).
2. Sign in with your Google account.
3. Create an API key in a project eligible for the Gemini API Free Tier.
4. Do not enable billing or attach a paid billing account for this project.
5. Add the key to GitHub as the GEMINI_API_KEY Actions secret. Never paste it into chat, source code, issues or commits.

The selected model is gemini-3.5-flash-lite. If Google changes free-tier availability or quotas, the workflow may need a model update. Free-tier usage is not guaranteed unlimited.

## Meta setup

This repository is configured for **Instagram API with Unified Login**, not the older Instagram Login API.

The app must be owned by a Meta business portfolio and use the **Manage messaging & content on Instagram** use case. The Unified Login setup uses Facebook Login for Business, the graph.facebook.com API host, and a Business Integration System User Access Token.

For this one-account publisher:

1. In Meta for Developers, open the app and go to **Use cases → Manage messaging & content on Instagram → Customize → API setup with Unified Login**.
2. Create or select a configuration that requests the minimum publishing permissions: instagram_basic and instagram_content_publish. Do not request ads, messaging or comment permissions unless the project later needs them.
3. Under **Generate access tokens**, authorize the Instagram professional account @cartoonmellon and generate its access token.
4. Keep the token private. Check its expiry and replace the GitHub secret before it expires.
5. The agent resolves the shared Instagram account ID at runtime by calling GET /me/assigned_instagram_accounts?fields=id,username and selecting the exact username cartoonmellon.

## Required GitHub Actions secrets

Open **Repository → Settings → Secrets and variables → Actions**:

- GEMINI_API_KEY — generates story text using Google's free tier.
- INSTAGRAM_ACCESS_TOKEN — the access token generated for this app's Unified Login configuration.

The workflow supplies INSTAGRAM_USERNAME=cartoonmellon, timezone and Graph API version. An optional INSTAGRAM_USER_ID secret, if present from an earlier setup, is checked against Meta's runtime account lookup; remove it if stale.

The old OPENAI_API_KEY secret is no longer read by this repository and can be deleted if you wish. It is not needed for this agent.

Never paste tokens, app secrets or API keys into chat, source code, issues, or commits. Do not add the Meta App Secret to this publisher unless a server-side OAuth code-exchange flow is deliberately implemented.

## Publishing flow and schedule

GitHub Actions runs daily at 04:20 UTC (09:50 India time). It generates a story with Gemini, requests one illustration from Pollinations Classic, converts it to JPEG, makes the image publicly reachable from this repository, creates an Instagram media container, checks that the container is ready, and calls media_publish through graph.facebook.com.

Run manually from **Actions → Daily Instagram Agent → Run workflow**. A manual run can publish immediately; do not run it just to test credentials unless you are ready for a real post.

The separate **Validate Instagram and Gemini Credentials** workflow checks API-key access and the Meta account mapping without generating an image or publishing a post.

## Webhooks

The publisher does not consume DMs, comments or real-time event notifications, so it does not use webhook subscriptions. Webhooks are separate from the publishing calls. If Meta requires webhook configuration for a future app feature or onboarding flow, implement a real HTTPS callback and verification endpoint before enabling subscriptions; do not use a normal website URL as a callback.

## Boundaries and operational notes

- No Instagram password is stored.
- No OpenAI API or paid image-generation API is used.
- Free-tier providers can impose quotas, throttling, model changes or outages; fully free and unlimited daily generation cannot be guaranteed.
- This version publishes feed image posts only. It does not automate comment replies, DMs, moderation, or comprehensive insights.
- It does not mass-follow, mass-like, send unsolicited DMs, or spam comments.
- Instagram API publishing is subject to Meta's permissions, token validity, media requirements and rate limits.
- A manual workflow run can publish a real post. Do not use it as a harmless credential test.
- If a publish request times out after Meta accepted it, check the Instagram account before manually rerunning; a network timeout can leave the outcome uncertain.

## Local development

Python 3.11+. Install requirements, copy .env.example to .env, fill the Gemini and Instagram credentials, then run python -m src.agent. Never commit .env.

## Perplexity trend research

The daily agent can optionally research current public trends relevant to short-form cartoon storytelling before writing an episode. It uses the official Perplexity Python SDK and Agent API with the `low` effort preset, which enables web-grounded research, and passes the concise research summary to Gemini as inspiration. Research is not treated as a guarantee of virality, and the agent does not claim access to private competitor analytics.

Add a GitHub Actions secret named `PERPLEXITY_API_KEY` from the [Perplexity API Console](https://console.perplexity.ai/project/keys). Never paste the key into chat, source code or commits. If the secret is absent, trend research is skipped and the existing publishing flow continues. Perplexity API usage is pay-as-you-go, not a free unlimited service; Agent API requests incur model-token charges and web-search tool fees. Review current [Perplexity pricing](https://docs.perplexity.ai/docs/getting-started/pricing) before enabling it.

Local invocation: `PERPLEXITY_API_KEY=... python -c 'from src.trend_research import research_instagram_trends; print(research_instagram_trends())'` (set the environment variable in your own terminal; do not share it).
