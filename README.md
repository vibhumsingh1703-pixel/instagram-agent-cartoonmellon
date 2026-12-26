# Sanatan Stories — Hindu Wisdom & Epic Stories

Automated Hindi Instagram Reels for the Sanatan Stories brand (currently published from @cartoonmellon until the Instagram profile is renamed)., focused on Hindu scriptures, epics, devotion and spiritual wisdom.

## Editorial identity

**Sanatan Stories — Ancient Wisdom. Timeless Stories.**

Every scheduled Reel belongs to this theme:
- **Ramayana** — Rama, Sita, Lakshmana, Hanuman, Bharata and the deeper meaning of key episodes.
- **Mahabharata** — Krishna, Arjuna, Karna, Bhishma, Draupadi, Vidura and questions of dharma.
- **Bhagavad Gita** — karma, duty, detachment, devotion and steady wisdom.
- **Puranas and divine stories** — Ganesha, Shiva, Vishnu, Devi, Prahlada, Govardhan and more.
- **Bhakti and spiritual wisdom** — devotion, compassion, self-discipline and practical teachings.

The bot uses a curated topic queue, avoids reusing an already-published idea, and no longer chooses unrelated horror, town, science or trend topics for scheduled Reels.

## Story and accuracy standards

- Hindi narration, concise hooks, a clear story arc and a meaningful takeaway.
- Respectful, family-friendly storytelling.
- Never invent Sanskrit verses, chapter/verse references or direct quotations.
- Distinguish a source-based account from a regional or later retelling when relevant.
- Where traditions differ, acknowledge that variation instead of presenting one interpretation as universal.
- Do not claim that a story is independently verified history merely because it appears in a religious tradition.
- Public trend feeds are not used to choose the subject; the editorial queue controls the theme.

## Visual and audio format

The existing custom animated scene renderer, voice generation and offline eSpeak fallback remain in use. Reels use dramatic scene pacing, character/action descriptions, Hindi narration and captions. Visual fidelity depends on the renderer's supported scene vocabulary; it is not a photorealistic or scripture-illustration guarantee.

## Free-first generation and publishing

- **Story text and optional voice:** Google Gemini Developer API, using the configured free-tier key and quotas. Do not enable billing or paid services.
- **Offline voice fallback:** eSpeak NG on the GitHub Actions runner.
- **Video rendering:** local Python/Pillow/FFmpeg code in GitHub Actions.
- **Publishing:** Meta's official Instagram API.
- **Scheduling:** existing GitHub Actions schedule is preserved.

Free-tier availability and platform limits can change. No paid APIs, subscriptions, credits or billing are intentionally introduced.

## Required GitHub Actions secrets

- `GEMINI_API_KEY`
- `INSTAGRAM_ACCESS_TOKEN`

Never paste credentials into chat, source code, issues or commits.

## Schedule and safety

The existing two daily publishing slots and retry windows are unchanged. A dry run does not publish. A live scheduled run publishes only after the video is rendered and Meta accepts the media container. Check the Instagram account if a request times out before manually retrying.

## Development

Python 3.11+. Install `requirements.txt`, then run the workflow's dry-run option to preview without publishing. CI runs `python -m compileall -q src` and `python -m pytest -q`.
