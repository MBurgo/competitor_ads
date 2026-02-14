"""Load competitor configuration from competitors.json."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class Competitor:
    id: str
    name: str
    category: str = ""
    meta_page_id: str = ""
    landing_pages: List[str] = field(default_factory=list)
    rss_feeds: List[str] = field(default_factory=list)
    email_label: str = ""
    notes: str = ""


_CONFIG_PATH = Path(__file__).resolve().parent.parent / "competitors.json"


def load_competitors(path: Optional[Path] = None) -> List[Competitor]:
    p = path or _CONFIG_PATH
    if not p.exists():
        return []

    with open(p, "r") as f:
        data = json.load(f)

    comps = []
    for c in data.get("competitors", []):
        comps.append(Competitor(
            id=c.get("id", ""),
            name=c.get("name", ""),
            category=c.get("category", ""),
            meta_page_id=c.get("meta_page_id", ""),
            landing_pages=c.get("landing_pages", []),
            rss_feeds=c.get("rss_feeds", []),
            email_label=c.get("email_label", ""),
            notes=c.get("notes", ""),
        ))
    return comps


def get_competitor(competitor_id: str) -> Optional[Competitor]:
    for c in load_competitors():
        if c.id == competitor_id:
            return c
    return None


def competitor_name_map() -> Dict[str, str]:
    return {c.id: c.name for c in load_competitors()}
