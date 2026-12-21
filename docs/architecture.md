# Architecture and delivery plan

## Components

- `research`: collect public trend signals from permitted sources; store source URL, timestamp and confidence.
- `planner`: turn signals and account goals into a weekly content plan.
- `creative`: produce original Reel concepts, scripts, captions, cover text and asset briefs.
- `review`: validate brand fit, factual claims, rights/safety and duplicate content; require owner approval.
- `publishing`: provider adapter for drafts, scheduling and publishing. Each operation must check live capability and account permissions.
- `engagement`: classify incoming comments/DMs and draft replies. Sending is disabled by default and must be explicitly approved.
- `analytics`: ingest available post/account metrics and calculate period-over-period changes.
- `scheduler`: run configured jobs with idempotency keys, retries, rate limits and audit logs.

## Provider boundary

Do not couple business logic directly to Metricool or Meta. Define a small provider interface for `getCapabilities`, `listScheduledPosts`, `createDraftOrSchedule`, and `getAnalytics`. Implement only methods supported by the authorised provider and the account's current permissions. A capability check must fail closed; unsupported operations return a clear `not_supported` result.

Metricool currently has a connected workspace brand labelled `cartoonmellon` in `Asia/Kolkata`. The brand identifier and network capabilities must be verified from the provider at runtime. Do not hard-code an assumed API endpoint or treat ChatGPT's connected Metricool access as an API credential for this standalone application.

## Approval policy

- Trend research, planning, caption/script drafting and analytics reports may run automatically.
- Saving drafts may run automatically only after provider support is confirmed.
- Scheduling/publishing, sending DMs/comments, and deleting content require explicit owner approval by default.
- Never use mass-follow/unfollow, fake engagement, unsolicited bulk messaging or private-data scraping.

## First implementation milestones

1. Read-only account/provider capability check and health status.
2. Content-plan and creative-draft workflow with persisted audit records.
3. Analytics report from supported metrics.
4. Draft/scheduling integration after credentials and permissions are configured.
5. Approval-gated engagement tools only if the provider exposes supported endpoints.
6. Deployment and recurring jobs after the owner selects a hosting environment and confirms credentials.

## Operational requirements

Use UTC internally and display `Asia/Kolkata`; validate scheduled times; redact tokens from logs; use encrypted secret storage; provide a kill switch; and make scheduled actions idempotent to prevent duplicate posts.
