"""Meta Ad Library collector.

Uses the Meta Ad Library API (or web scraping fallback) to monitor
competitor ads across Facebook and Instagram.

Requires a Meta access token in secrets:
  [meta]
  access_token = "..."
"""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

import requests

from engines.llm import query_json, query_openai, DEFAULT_MODEL
from storage.store import save_ad_snapshot, save_analysis
from utils import get_secret


META_AD_LIBRARY_URL = "https://graph.facebook.com/v19.0/ads_archive"


def get_meta_token() -> Optional[str]:
    return get_secret("meta.access_token") or get_secret("META_ACCESS_TOKEN")


def fetch_ads_for_page(
    page_id: str,
    search_terms: Optional[str] = None,
    ad_reached_countries: str = "AU",
    limit: int = 25,
) -> List[Dict[str, Any]]:
    """Fetch active ads from Meta Ad Library API."""
    token = get_meta_token()
    if not token:
        raise ValueError("Meta access token not configured. Add meta.access_token to secrets.")

    params = {
        "access_token": token,
        "ad_type": "ALL",
        "ad_reached_countries": ad_reached_countries,
        "fields": "id,ad_creative_bodies,ad_creative_link_titles,ad_creative_link_captions,ad_creative_link_descriptions,ad_delivery_start_time,ad_delivery_stop_time,page_id,page_name,publisher_platforms,estimated_audience_size",
        "limit": limit,
        "search_page_ids": page_id,
    }
    if search_terms:
        params["search_terms"] = search_terms

    resp = requests.get(META_AD_LIBRARY_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data.get("data", [])


def fetch_ads_by_keyword(
    keyword: str,
    ad_reached_countries: str = "AU",
    limit: int = 25,
) -> List[Dict[str, Any]]:
    """Search Meta Ad Library by keyword (e.g., 'investing' or 'stock tips')."""
    token = get_meta_token()
    if not token:
        raise ValueError("Meta access token not configured.")

    params = {
        "access_token": token,
        "ad_type": "ALL",
        "ad_reached_countries": ad_reached_countries,
        "fields": "id,ad_creative_bodies,ad_creative_link_titles,ad_creative_link_captions,ad_creative_link_descriptions,ad_delivery_start_time,ad_delivery_stop_time,page_id,page_name,publisher_platforms,estimated_audience_size",
        "limit": limit,
        "search_terms": keyword,
    }

    resp = requests.get(META_AD_LIBRARY_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data.get("data", [])


def parse_and_store_ads(
    competitor_id: str,
    raw_ads: List[Dict[str, Any]],
) -> int:
    """Parse raw Meta API responses and store in the database. Returns count saved."""
    saved = 0
    for ad in raw_ads:
        ad_id = ad.get("id", "")
        bodies = ad.get("ad_creative_bodies") or []
        titles = ad.get("ad_creative_link_titles") or []
        captions = ad.get("ad_creative_link_captions") or []
        descriptions = ad.get("ad_creative_link_descriptions") or []
        platforms = ad.get("publisher_platforms") or []

        headline = titles[0] if titles else ""
        body_text = bodies[0] if bodies else ""
        cta_text = captions[0] if captions else ""
        link_desc = descriptions[0] if descriptions else ""
        started = ad.get("ad_delivery_start_time", "")
        stopped = ad.get("ad_delivery_stop_time")
        status = "inactive" if stopped else "active"
        platform = ", ".join(platforms) if platforms else "unknown"

        save_ad_snapshot(
            competitor_id=competitor_id,
            ad_id=ad_id,
            page_id=ad.get("page_id", ""),
            headline=headline,
            body_text=body_text,
            cta_text=cta_text,
            link_url=link_desc,
            media_type="text",
            platform=platform,
            started_running=started,
            status=status,
            raw_json=ad,
        )
        saved += 1
    return saved


def analyze_ad_creative(
    competitor_id: str,
    competitor_name: str,
    ads: List[Dict[str, Any]],
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Use AI to analyse a batch of competitor ads and extract patterns."""
    if not ads:
        return {"error": "No ads to analyse."}

    ad_summaries = []
    for i, ad in enumerate(ads[:20], 1):
        titles = ad.get("ad_creative_link_titles") or []
        bodies = ad.get("ad_creative_bodies") or []
        ad_summaries.append(
            f"Ad {i}:\n  Headline: {titles[0] if titles else '(none)'}\n  Body: {(bodies[0] if bodies else '(none)')[:300]}\n  Started: {ad.get('ad_delivery_start_time', 'unknown')}"
        )

    prompt = f"""You are a competitive intelligence analyst for an Australian financial subscription publisher (The Motley Fool Australia).

Analyse these {len(ad_summaries)} active ads from {competitor_name} and return JSON with this schema:

{{
  "total_ads_analysed": <int>,
  "primary_angles": ["<angle1>", "<angle2>", ...],
  "offer_structures": ["<description of offers/CTAs seen>", ...],
  "emotional_triggers": ["<trigger>", ...],
  "proof_tactics": ["<social proof / authority / data tactics used>", ...],
  "urgency_tactics": ["<any scarcity or time-pressure used>", ...],
  "target_audience_signals": ["<who they seem to be targeting based on language/framing>", ...],
  "notable_headlines": ["<headline that stands out>", ...],
  "strategic_takeaway": "<2-3 sentences: what is this competitor's current paid strategy and what should Motley Fool AU consider in response?>",
  "threat_level": "<low|medium|high — how aggressively are they competing for our audience?>"
}}

ADS:
{chr(10).join(ad_summaries)}

Return ONLY JSON.
"""

    result = query_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.3,
    )

    if result and not result.get("error"):
        save_analysis(
            source_type="meta_ads",
            analysis_type="ad_creative_analysis",
            competitor_id=competitor_id,
            content_json=result,
            content_text=result.get("strategic_takeaway", ""),
            model=model,
        )

    return result or {"error": "Failed to parse analysis."}


def manual_ad_entry(
    competitor_id: str,
    headline: str,
    body_text: str,
    cta_text: str = "",
    link_url: str = "",
    platform: str = "facebook",
    started_running: str = "",
) -> str:
    """Manually enter an ad (for when API isn't available)."""
    return save_ad_snapshot(
        competitor_id=competitor_id,
        ad_id=f"manual_{int(time.time())}",
        headline=headline,
        body_text=body_text,
        cta_text=cta_text,
        link_url=link_url,
        platform=platform,
        started_running=started_running,
        status="active",
    )
