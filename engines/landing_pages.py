"""Landing page change detection engine.

Snapshots competitor landing pages, detects meaningful changes,
and uses AI to summarise what changed and why it matters.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

from engines.llm import query_json, query_openai, DEFAULT_MODEL
from storage.store import (
    get_latest_page_snapshot,
    save_page_snapshot,
    save_analysis,
    hash_text,
)


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-AU,en;q=0.9",
}


def fetch_page(url: str, timeout: int = 20) -> Tuple[str, str, str]:
    """Fetch a URL and return (title, text_content, html_hash)."""
    resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
    resp.raise_for_status()
    html = resp.text

    soup = BeautifulSoup(html, "lxml")

    # Remove scripts, styles, nav, footer
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "iframe"]):
        tag.decompose()

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    text = soup.get_text("\n", strip=True)

    # Collapse whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)

    html_hash = hashlib.sha256(html.encode("utf-8")).hexdigest()[:16]

    return title, text, html_hash


def snapshot_page(
    competitor_id: str,
    url: str,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Snapshot a landing page, detect changes, and analyse if changed."""

    title, text_content, html_hash = fetch_page(url)

    # Check previous snapshot
    previous = get_latest_page_snapshot(competitor_id, url)
    changed = False
    change_summary = ""

    if previous:
        if previous.html_hash != html_hash:
            # Content has changed — determine if it's meaningful
            changed, change_summary = _detect_meaningful_change(
                previous.text_content, text_content, url, model
            )
        else:
            change_summary = "No change detected."
    else:
        change_summary = "First snapshot — no comparison available."

    snapshot_id = save_page_snapshot(
        competitor_id=competitor_id,
        url=url,
        title=title,
        text_content=text_content[:50000],  # cap storage
        html_hash=html_hash,
        changed_from_previous=changed,
        change_summary=change_summary,
    )

    return {
        "snapshot_id": snapshot_id,
        "url": url,
        "title": title,
        "changed": changed,
        "change_summary": change_summary,
        "text_length": len(text_content),
    }


def _detect_meaningful_change(
    old_text: str, new_text: str, url: str, model: str
) -> Tuple[bool, str]:
    """Use AI to determine if a page change is meaningful for competitive intel."""

    # Quick heuristic: if text similarity is very high, skip the LLM call
    old_words = set(old_text.lower().split())
    new_words = set(new_text.lower().split())
    if old_words and new_words:
        overlap = len(old_words & new_words) / max(len(old_words), len(new_words))
        if overlap > 0.97:
            return False, "Cosmetic change only (>97% word overlap)."

    # Truncate for LLM
    old_truncated = old_text[:3000]
    new_truncated = new_text[:3000]

    prompt = f"""You are a competitive intelligence analyst for an Australian financial publisher.

A competitor's landing page at {url} has changed. Compare the old and new versions and determine:

1. Is this a MEANINGFUL change (new headline, different offer, changed pricing, new positioning, restructured CTA) or a COSMETIC change (date update, minor rewording, layout tweak)?

2. If meaningful, what specifically changed and what does it signal about their strategy?

OLD VERSION (truncated):
{old_truncated}

NEW VERSION (truncated):
{new_truncated}

Return JSON:
{{
  "meaningful": true/false,
  "change_type": "headline|offer|pricing|positioning|cta|layout|cosmetic|multiple",
  "summary": "<1-2 sentence summary of what changed>",
  "strategic_signal": "<what this might mean for their marketing strategy — or empty if cosmetic>",
  "elements_changed": ["<specific element>", ...]
}}

Return ONLY JSON.
"""

    result = query_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.2,
    )

    if not result or result.get("error"):
        return True, "Change detected but analysis failed."

    meaningful = bool(result.get("meaningful", True))
    summary = result.get("summary", "Change detected.")
    signal = result.get("strategic_signal", "")

    full_summary = summary
    if signal:
        full_summary += f" Signal: {signal}"

    if meaningful:
        save_analysis(
            source_type="landing_page",
            analysis_type="page_change",
            competitor_id="",
            content_json=result,
            content_text=full_summary,
            model=model,
        )

    return meaningful, full_summary


def analyze_landing_page(
    competitor_id: str,
    competitor_name: str,
    url: str,
    text_content: str,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Deep analysis of a landing page's persuasion structure."""

    prompt = f"""You are a direct-response marketing expert and competitive intelligence analyst for The Motley Fool Australia.

Analyse this competitor landing page from {competitor_name} ({url}) and return a detailed JSON breakdown:

{{
  "headline": "<the main headline>",
  "subheadline": "<subheadline if present>",
  "value_proposition": "<core value prop in one sentence>",
  "target_audience": "<who this page is targeting>",
  "offer_structure": {{
    "product": "<what's being sold>",
    "price": "<price if visible>",
    "guarantee": "<any guarantee mentioned>",
    "bonuses": ["<any extras>"]
  }},
  "persuasion_tactics": ["<tactic: description>", ...],
  "proof_elements": ["<type of social proof used>", ...],
  "urgency_scarcity": ["<any urgency or scarcity tactics>", ...],
  "cta_analysis": {{
    "primary_cta": "<main CTA text>",
    "cta_count": <number of CTAs>,
    "cta_strength": "<weak|moderate|strong>"
  }},
  "trust_signals": ["<trust elements>", ...],
  "weaknesses": ["<gaps or vulnerabilities we could exploit>", ...],
  "competitive_opportunity": "<2-3 sentences: how Motley Fool AU could differentiate or win against this page>"
}}

PAGE CONTENT (truncated):
{text_content[:5000]}

Return ONLY JSON.
"""

    result = query_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.3,
    )

    if result and not result.get("error"):
        save_analysis(
            source_type="landing_page",
            analysis_type="deep_teardown",
            competitor_id=competitor_id,
            content_json=result,
            content_text=result.get("competitive_opportunity", ""),
            model=model,
        )

    return result or {"error": "Analysis failed."}
