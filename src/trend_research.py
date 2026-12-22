from __future__ import annotations

import logging
import os

from perplexity import Perplexity

logger = logging.getLogger(__name__)

_TREND_RESEARCH_PROMPT = """Research current public trends relevant to the Instagram account @cartoonmellon, which publishes original, family-friendly cinematic cartoon microfiction and short story episodes.

Find recent, evidence-backed signals about short-form storytelling and cartoon/animation Reels: recurring themes, opening-hook structures, pacing, narrative formats, audience engagement patterns, and timely cultural topics that could inspire an original story. Prioritize recent sources and distinguish observed evidence from speculation. Do not claim access to private Instagram analytics or private competitor data. Do not recommend copying another creator's work, characters, scripts, or distinctive creative assets.

Return a concise research brief with: (1) 3-5 current story/theme opportunities, (2) 3 hook or format patterns worth testing, (3) practical ideas for adapting them into original CartoonMellon stories, and (4) source URLs/citations with dates where available. If reliable recent evidence is sparse, say so rather than inventing trends."""


def research_instagram_trends() -> str | None:
    """Return a web-grounded trend brief, or None when the optional service is unavailable."""
    if not os.getenv("PERPLEXITY_API_KEY", "").strip():
        logger.info("PERPLEXITY_API_KEY is not configured; skipping optional trend research.")
        return None

    try:
        client = Perplexity(timeout=60.0)
        response = client.responses.create(
            effort="low",
            input=_TREND_RESEARCH_PROMPT,
            instructions=(
                "You are a careful social-content trend researcher. Browse the live web before answering. "
                "Use recent, public, attributable sources; include URLs and dates when available. "
                "Never fabricate metrics, sources, dates, or claims about Instagram's private data."
            ),
            max_output_tokens=1100,
        )
    except Exception as exc:
        # Keep the existing daily publisher operational if optional research is rate-limited or unavailable.
        status = getattr(exc, "status_code", None)
        logger.warning(
            "Perplexity trend research unavailable (%s%s); continuing without trend context.",
            type(exc).__name__,
            f", HTTP {status}" if status else "",
        )
        return None

    brief = (getattr(response, "output_text", None) or "").strip()
    if not brief:
        logger.warning("Perplexity returned no text; continuing without trend context.")
        return None
    logger.info("Perplexity trend research completed (response id: %s).", getattr(response, "id", "unknown"))
    return brief
