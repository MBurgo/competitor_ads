"""RSS and editorial content monitoring engine.

Fetches competitor RSS feeds and articles, categorises themes,
and detects emerging content patterns across the competitive landscape.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

import feedparser
import requests
from bs4 import BeautifulSoup

from engines.llm import query_json, query_openai, DEFAULT_MODEL, FAST_MODEL
from storage.store import (
    save_content_item,
    content_exists,
    list_content_items,
    save_analysis,
)


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch_rss_feed(feed_url: str) -> List[Dict[str, Any]]:
    """Parse an RSS feed and return entries."""
    feed = feedparser.parse(feed_url)
    items = []
    for entry in feed.entries[:30]:
        items.append({
            "title": getattr(entry, "title", ""),
            "link": getattr(entry, "link", ""),
            "summary": getattr(entry, "summary", ""),
            "published": getattr(entry, "published", ""),
        })
    return items


def scrape_article_text(url: str, timeout: int = 15) -> str:
    """Scrape the main text content from an article URL."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
            tag.decompose()

        # Try to find main article content
        article = soup.find("article") or soup.find("main") or soup.find("div", class_=re.compile(r"content|article|post"))
        if article:
            text = article.get_text("\n", strip=True)
        else:
            text = soup.get_text("\n", strip=True)

        text = re.sub(r"\n{3,}", "\n\n", text)
        return text[:10000]
    except Exception:
        return ""


def collect_feed_items(
    competitor_id: str,
    feed_url: str,
    scrape_full: bool = False,
) -> int:
    """Fetch RSS feed and store new items. Returns count of new items."""
    items = fetch_rss_feed(feed_url)
    new_count = 0

    for item in items:
        url = item.get("link", "")
        if not url:
            continue

        # Skip if we already have this URL
        if content_exists(competitor_id, url):
            continue

        raw_text = ""
        if scrape_full and url:
            raw_text = scrape_article_text(url)

        save_content_item(
            competitor_id=competitor_id,
            source_url=url,
            title=item.get("title", ""),
            summary=item.get("summary", "")[:1000],
            published=item.get("published", ""),
            raw_text=raw_text,
        )
        new_count += 1

    return new_count


def classify_content_themes(
    items: List[Dict[str, str]],
    model: str = FAST_MODEL,
) -> Dict[str, Any]:
    """Classify a batch of content items into themes."""
    if not items:
        return {"themes": [], "items": []}

    item_summaries = []
    for i, item in enumerate(items[:30], 1):
        item_summaries.append(
            f"{i}. [{item.get('competitor', 'Unknown')}] {item.get('title', '(no title)')}"
        )

    prompt = f"""You are a competitive intelligence analyst for an Australian financial publisher.

Analyse these {len(item_summaries)} recent articles from competitors and identify the dominant themes and content angles being used across the landscape.

ARTICLES:
{chr(10).join(item_summaries)}

Return JSON:
{{
  "themes": [
    {{
      "theme": "<theme name>",
      "count": <number of articles covering this>,
      "competitors": ["<competitor names covering this>"],
      "angle": "<the framing or angle being used>",
      "example_title": "<best example headline>"
    }}
  ],
  "convergence_signals": ["<topics multiple competitors are covering simultaneously — signals market-wide interest or coordinated IR activity>"],
  "gaps": ["<topics/angles NOT being covered that represent an opportunity for Motley Fool AU>"],
  "trending_direction": "<1-2 sentences: what direction is competitor content moving overall?>"
}}

Return ONLY JSON.
"""

    return query_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.3,
    ) or {"error": "Theme classification failed."}


def analyze_content_landscape(
    days: int = 14,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Full landscape analysis of recent competitor content."""
    items = list_content_items(limit=100, days=days)

    if not items:
        return {"error": "No content items found for the period."}

    item_dicts = [
        {"competitor": it.competitor_id, "title": it.title, "summary": it.summary[:200]}
        for it in items
    ]

    result = classify_content_themes(item_dicts, model=model)

    if result and not result.get("error"):
        save_analysis(
            source_type="content",
            analysis_type="landscape_themes",
            content_json=result,
            content_text=result.get("trending_direction", ""),
            model=model,
        )

    return result
