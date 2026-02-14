"""Weekly competitive intelligence briefing generator.

Aggregates data from all sources and produces a structured
strategic briefing for the marketing team.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from engines.llm import query_openai, query_json, DEFAULT_MODEL
from storage.store import (
    list_ad_snapshots,
    list_page_changes,
    list_content_items,
    list_email_items,
    list_analyses,
    save_briefing,
    get_counts,
)


def _week_label() -> str:
    today = datetime.now()
    start = today - timedelta(days=today.weekday())
    return start.strftime("W%U %Y (%d %b)")


def gather_briefing_inputs(days: int = 7) -> Dict[str, Any]:
    """Collect all data from the past N days for briefing generation."""

    ads = list_ad_snapshots(limit=50, days=days)
    page_changes = list_page_changes(days=days)
    content = list_content_items(limit=100, days=days)
    emails = list_email_items(limit=50, days=days)
    analyses = list_analyses(limit=30, days=days)
    counts = get_counts(days=days)

    return {
        "period_days": days,
        "counts": counts,
        "ads": [
            {
                "competitor": a.competitor_id,
                "headline": a.headline,
                "body": a.body_text[:200],
                "platform": a.platform,
                "started": a.started_running,
            }
            for a in ads[:30]
        ],
        "page_changes": [
            {
                "competitor": p.competitor_id,
                "url": p.url,
                "summary": p.change_summary,
            }
            for p in page_changes[:20]
        ],
        "content": [
            {
                "competitor": c.competitor_id,
                "title": c.title,
                "published": c.published,
            }
            for c in content[:40]
        ],
        "emails": [
            {
                "competitor": e.competitor_id,
                "subject": e.subject,
                "type": (e.analysis_json or {}).get("email_type", "unknown"),
                "angle": (e.analysis_json or {}).get("primary_angle", ""),
            }
            for e in emails[:30]
        ],
        "recent_analyses": [
            {
                "type": a.analysis_type,
                "competitor": a.competitor_id,
                "summary": a.content_text[:200],
            }
            for a in analyses[:15]
        ],
    }


def generate_weekly_briefing(
    days: int = 7,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Generate the weekly competitive intelligence briefing."""

    inputs = gather_briefing_inputs(days=days)

    # Check if we have enough data
    total_data = sum(inputs["counts"].values())
    if total_data == 0:
        return {
            "error": "No competitive data collected in the last {days} days. Run some collection first.",
            "week_label": _week_label(),
        }

    prompt = f"""You are the Head of Competitive Intelligence for The Motley Fool Australia, preparing the weekly briefing for the marketing team.

Using the data below, write a strategic competitive intelligence briefing. This will be read by the Head of New Member Marketing and their team.

DATA FROM THE LAST {days} DAYS:

VOLUME:
- Ads tracked: {inputs['counts'].get('ad_snapshots', 0)}
- Landing page snapshots: {inputs['counts'].get('page_snapshots', 0)}
- Content items: {inputs['counts'].get('content_items', 0)}
- Competitor emails: {inputs['counts'].get('email_items', 0)}

COMPETITOR ADS:
{_format_list(inputs['ads'], 'No ads tracked this period.')}

LANDING PAGE CHANGES:
{_format_list(inputs['page_changes'], 'No meaningful landing page changes detected.')}

COMPETITOR CONTENT:
{_format_list(inputs['content'], 'No content tracked this period.')}

COMPETITOR EMAILS:
{_format_list(inputs['emails'], 'No emails collected this period.')}

RECENT ANALYSES:
{_format_list(inputs['recent_analyses'], 'No analyses run this period.')}

Write the briefing in Markdown format with these sections:

# Competitive Intelligence Briefing — {_week_label()}

## Executive Summary
(3-5 sentences: the single most important thing the team needs to know this week)

## Key Moves This Week
(What competitors did — new ads, page changes, content shifts, email campaigns. Be specific.)

## Patterns & Trends
(Themes emerging across multiple competitors. What's the landscape moving toward?)

## Threats to Watch
(Aggressive moves or positioning that could impact Motley Fool AU's acquisition)

## Opportunities
(Gaps competitors are leaving open. Angles they're not covering. Weaknesses we could exploit.)

## Recommended Actions
(3-5 specific, actionable recommendations for the marketing team this week)

## Data Coverage
(Brief note on what data sources were active this week and any gaps)

Be direct, specific, and opinionated. The team wants actionable intelligence, not a data dump.
"""

    briefing_text = query_openai(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.4,
        max_tokens=4000,
    )

    if briefing_text.startswith("Error:"):
        return {"error": briefing_text, "week_label": _week_label()}

    # Also generate structured JSON summary
    json_prompt = f"""Based on this competitive intelligence briefing, extract a structured JSON summary:

{briefing_text[:3000]}

Return JSON:
{{
  "week_label": "{_week_label()}",
  "executive_summary": "<the executive summary>",
  "threat_level": "<low|moderate|elevated|high>",
  "top_threat": "<the single biggest competitive threat>",
  "top_opportunity": "<the single biggest opportunity>",
  "action_items": ["<action 1>", "<action 2>", ...],
  "competitors_most_active": ["<competitor name>", ...],
  "dominant_themes": ["<theme>", ...]
}}

Return ONLY JSON.
"""

    structured = query_json(
        [{"role": "user", "content": json_prompt}],
        model=model,
        temperature=0.2,
    ) or {}

    # Store
    week_label = _week_label()
    save_briefing(
        week_label=week_label,
        content_text=briefing_text,
        content_json=structured,
        model=model,
    )

    return {
        "week_label": week_label,
        "briefing_text": briefing_text,
        "structured": structured,
        "inputs_summary": {
            "ads": len(inputs["ads"]),
            "page_changes": len(inputs["page_changes"]),
            "content": len(inputs["content"]),
            "emails": len(inputs["emails"]),
        },
    }


def _format_list(items: List[Dict], empty_msg: str) -> str:
    if not items:
        return empty_msg
    lines = []
    for item in items:
        parts = [f"{k}: {v}" for k, v in item.items() if v]
        lines.append("- " + " | ".join(parts))
    return "\n".join(lines)
