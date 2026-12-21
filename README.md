# Instagram Agent — @cartoonmellon

A separate automation workspace for the Instagram Creator account `@cartoonmellon`.

## Product goals

1. Discover relevant trends and turn them into original content ideas.
2. Draft short-form video concepts, hooks, scripts, captions and hashtag sets.
3. Build a consistent content calendar for the account.
4. Prepare media and schedule or publish through an authorised provider integration where supported.
5. Review available account and post analytics and produce daily, weekly and monthly reports.
6. Triage comments and DMs, draft replies, and request approval before sending.

## Integrations

- **Metricool:** the connected workspace has a brand labelled `cartoonmellon` with timezone `Asia/Kolkata`. At runtime, verify the Instagram channel and each supported operation before relying on it.
- **Instagram / Meta:** use only supported, authorised APIs and provider capabilities. Creator-account permissions and available endpoints must be checked explicitly.

A connected Metricool brand is not proof that every Instagram action (especially DMs, comments, or publishing formats) is enabled.

## Safety and account controls

- Never store Instagram passwords, session cookies, access tokens, or provider secrets in source control.
- Use OAuth/provider-managed authorisation and environment secrets.
- Do not automate mass-follow/unfollow, spam, unsolicited bulk DMs, fake engagement, or private-data scraping.
- Keep publishing, sending messages, and deleting content approval-gated until the owner explicitly enables a narrowly defined action.
- Respect platform policies, scopes, rate limits, and account restrictions.
- Keep an audit trail of generated content, approvals, scheduled actions, results, and failures.

## Architecture direction

The project should separate trend research, content planning, creative generation, publishing adapters, engagement triage, analytics, and scheduling. Provider-specific functionality must sit behind adapters so unavailable capabilities can be disabled without breaking the rest of the agent.

## Current status

This branch establishes the product scope and safety boundaries. Runtime code, deployment, secrets, live publishing, and scheduled jobs are not configured yet.
