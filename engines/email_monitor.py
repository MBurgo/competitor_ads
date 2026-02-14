"""Competitor email intelligence engine.

Processes competitor emails (pasted or forwarded) and uses AI
to extract tactical intelligence about their email strategy.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup

from engines.llm import query_json, query_openai, DEFAULT_MODEL, FAST_MODEL
from storage.store import save_email_item, list_email_items, save_analysis


def clean_email_html(html: str) -> str:
    """Extract readable text from email HTML."""
    if not html or not html.strip():
        return ""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text("\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text[:10000]


def analyze_single_email(
    subject: str,
    body_text: str,
    competitor_name: str = "",
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """AI analysis of a single competitor email."""

    prompt = f"""You are a competitive intelligence analyst and direct-response email expert working for The Motley Fool Australia.

Analyse this competitor email{f' from {competitor_name}' if competitor_name else ''} and extract tactical intelligence.

SUBJECT: {subject}

BODY (truncated):
{body_text[:4000]}

Return JSON:
{{
  "email_type": "<promotional|editorial|nurture|onboarding|win-back|transactional|event>",
  "primary_angle": "<the core hook or angle of this email>",
  "offer": {{
    "product": "<what's being promoted>",
    "price": "<if mentioned>",
    "discount": "<if mentioned>",
    "deadline": "<if mentioned>"
  }},
  "subject_line_tactics": {{
    "technique": "<curiosity|urgency|benefit|news|personalization|question|number|fear>",
    "strength": "<weak|moderate|strong>",
    "notes": "<brief analysis>"
  }},
  "emotional_triggers": ["<emotions being targeted>"],
  "proof_elements": ["<types of social proof used>"],
  "urgency_tactics": ["<any scarcity or deadline tactics>"],
  "cta": {{
    "text": "<primary CTA text>",
    "count": <number of CTAs>,
    "placement": "<top|middle|bottom|multiple>"
  }},
  "tone": "<formal|conversational|urgent|educational|friendly|aggressive>",
  "target_segment": "<who this email seems aimed at>",
  "copywriting_techniques": ["<specific DR techniques: open loops, future pacing, loss aversion, etc.>"],
  "what_works": ["<elements Motley Fool AU could learn from>"],
  "weaknesses": ["<gaps or vulnerabilities in this email>"],
  "steal_worthy": "<the single most effective element we should consider adapting>"
}}

Return ONLY JSON.
"""

    return query_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.3,
    ) or {"error": "Email analysis failed."}


def store_and_analyze_email(
    competitor_id: str,
    subject: str,
    body_text: str = "",
    body_html: str = "",
    preheader: str = "",
    received_date: str = "",
    competitor_name: str = "",
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Store an email and run analysis."""

    # If we have HTML but no text, extract text
    if body_html and not body_text:
        body_text = clean_email_html(body_html)

    # Run analysis
    analysis = analyze_single_email(
        subject=subject,
        body_text=body_text,
        competitor_name=competitor_name,
        model=model,
    )

    # Store email with analysis
    email_id = save_email_item(
        competitor_id=competitor_id,
        subject=subject,
        preheader=preheader,
        body_text=body_text[:20000],
        body_html=body_html[:50000],
        received_date=received_date,
        analysis_json=analysis if not analysis.get("error") else {},
    )

    # Store analysis separately too
    if analysis and not analysis.get("error"):
        save_analysis(
            source_type="email",
            analysis_type="email_teardown",
            source_id=email_id,
            competitor_id=competitor_id,
            content_json=analysis,
            content_text=analysis.get("steal_worthy", ""),
            model=model,
        )

    return {"email_id": email_id, "analysis": analysis}


def analyze_email_patterns(
    competitor_id: Optional[str] = None,
    days: int = 30,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Analyse patterns across multiple competitor emails."""
    emails = list_email_items(competitor_id=competitor_id, days=days, limit=50)

    if not emails:
        return {"error": "No emails found for this period."}

    email_summaries = []
    for i, em in enumerate(emails[:30], 1):
        analysis = em.analysis_json or {}
        email_summaries.append(
            f"{i}. [{em.competitor_id}] Subject: {em.subject}\n"
            f"   Type: {analysis.get('email_type', '?')} | Angle: {analysis.get('primary_angle', '?')} | "
            f"Tone: {analysis.get('tone', '?')}"
        )

    prompt = f"""You are a competitive intelligence analyst for The Motley Fool Australia.

Analyse patterns across these {len(email_summaries)} competitor emails from the last {days} days.

EMAILS:
{chr(10).join(email_summaries)}

Return JSON:
{{
  "total_emails": {len(email_summaries)},
  "frequency_patterns": "<how often are competitors emailing and what's the cadence?>",
  "dominant_angles": ["<the most common hooks/angles being used>"],
  "offer_trends": ["<patterns in offers, pricing, promotions>"],
  "tone_shifts": "<any notable shifts in tone or approach vs what's typical?>",
  "subject_line_patterns": ["<common subject line techniques>"],
  "convergence": ["<angles or tactics multiple competitors are using simultaneously>"],
  "divergence": ["<where specific competitors are doing something different>"],
  "opportunities_for_mf": ["<specific opportunities for Motley Fool AU based on these patterns>"],
  "threats": ["<competitive threats or aggressive moves to watch>"],
  "executive_summary": "<3-4 sentence overview of the competitive email landscape>"
}}

Return ONLY JSON.
"""

    result = query_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.3,
    )

    if result and not result.get("error"):
        save_analysis(
            source_type="email",
            analysis_type="email_patterns",
            competitor_id=competitor_id or "",
            content_json=result,
            content_text=result.get("executive_summary", ""),
            model=model,
        )

    return result or {"error": "Pattern analysis failed."}
