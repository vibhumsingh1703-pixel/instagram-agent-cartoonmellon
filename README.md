# Instagram Agent — @cartoonmellon

Autonomous publishing for the Creator account @cartoonmellon.

## What it does
- Creates original, family-friendly short-story episodes and matching AI illustrations.
- Maintains a continuity file for five-part story arcs.
- Publishes one illustrated Instagram feed post per day through the official Metricool API.
- Uses automatic publishing and duplicate protection.
- Keeps credentials in GitHub Actions Secrets.

The public profile describes CartoonMellon as an AI-generated short-stories page. The default editorial direction is cinematic microfiction, mystery/fantasy twists and cliffhangers. Stories and characters are original.

## Required repository secrets
In Repository → Settings → Secrets and variables → Actions, add:
- OPENAI_API_KEY — generate captions and illustrations.
- METRICOOL_API_TOKEN — authenticate to Metricool.

Connected Metricool brand:
- User ID: 6966252
- Blog ID: 8781450
- Timezone: Asia/Kolkata

Metricool API access is available on Advanced and Custom plans. If the connected plan does not include API access, publishing will fail until API access is enabled.

## Schedule
GitHub Actions runs daily at 04:20 UTC (09:50 India time) and schedules the post about 20 minutes later. Run manually from Actions → Daily Instagram Agent → Run workflow.

## Boundaries
The first version automates original content generation, scheduling and publishing. It does not mass-follow, mass-like, scrape private data, send unsolicited DMs, or spam comments. Generated content is marked AI-generated in Instagram metadata. No Instagram password is stored.

## Local development
Python 3.11+. Install requirements, copy .env.example to .env, fill secrets, then run python -m src.agent. Never commit .env or paste tokens into issues, commits, or chat.
