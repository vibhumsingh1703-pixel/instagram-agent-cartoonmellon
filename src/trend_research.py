from __future__ import annotations

import logging
import xml.etree.ElementTree as ET

import requests

logger = logging.getLogger(__name__)

# Public RSS feeds: no API key, account, subscription, or paid search service.
_FEEDS = (
    ("Google Trends India", "https://trends.google.com/trending/rss?geo=IN"),
    ("Reddit animation", "https://www.reddit.com/r/animation/.rss"),
    ("Reddit cartoons", "https://www.reddit.com/r/cartoons/.rss"),
)
_HEADERS = {
    "User-Agent": "CartoonMellonTrendResearch/1.0 (public RSS reader)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
}


def _text(element: ET.Element, *namespaces: str) -> str:
    for name in namespaces:
        found = element.find(name)
        if found is not None and found.text:
            return " ".join(found.text.split())
    return ""


def research_instagram_trends(session: requests.Session | None = None) -> str | None:
    """Collect recent public trend signals from free RSS feeds without API credentials."""
    http = session or requests.Session()
    entries: list[str] = []
    for source, url in _FEEDS:
        try:
            response = http.get(url, headers=_HEADERS, timeout=15)
            response.raise_for_status()
            root = ET.fromstring(response.content)
        except (requests.RequestException, ET.ParseError) as exc:
            logger.warning("Public trend feed %s unavailable (%s).", source, type(exc).__name__)
            continue

        items = root.findall(".//item")
        if not items:  # Atom feeds use a namespace.
            items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for item in items[:8]:
            title = _text(item, "title", "{http://www.w3.org/2005/Atom}title")
            if not title:
                continue
            link = _text(item, "link")
            if not link:
                link_element = item.find("{http://www.w3.org/2005/Atom}link")
                if link_element is not None:
                    link = link_element.attrib.get("href", "")
            published = _text(item, "pubDate", "published", "{http://www.w3.org/2005/Atom}published")
            summary = _text(item, "description", "summary", "{http://www.w3.org/2005/Atom}summary")
            # Keep only short public metadata; the story writer must independently create original content.
            line = f"- [{source}] {title}"
            if published:
                line += f" ({published})"
            if summary:
                line += f" — {summary[:280]}"
            if link:
                line += f" — {link}"
            entries.append(line)

    if not entries:
        logger.info("No public trend feed entries available; continuing without trend context.")
        return None

    return (
        "Recent public trend signals collected from free RSS feeds. These are discovery hints, "
        "not verified Instagram engagement metrics or proof of virality. Use only as inspiration "
        "for original ideas; do not copy creators' content.\n\n" + "\n".join(entries[:18])
    )
