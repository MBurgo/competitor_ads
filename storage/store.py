"""SQLite storage for the Competitive Intelligence Radar.

Tables:
  - ad_snapshots: Meta Ad Library captures
  - page_snapshots: Landing page HTML/text snapshots
  - content_items: RSS/editorial content items
  - email_items: Competitor email captures
  - analyses: AI-generated analyses of any snapshot type
  - briefings: Weekly generated briefings
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st


DEFAULT_DB_RELATIVE = Path("data") / "radar.db"


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AdSnapshot:
    id: str
    competitor_id: str
    ad_id: str
    page_id: str
    headline: str
    body_text: str
    cta_text: str
    link_url: str
    media_type: str
    platform: str
    started_running: str
    status: str
    raw_json: Dict[str, Any]
    created_at: float


@dataclass(frozen=True)
class PageSnapshot:
    id: str
    competitor_id: str
    url: str
    title: str
    text_content: str
    html_hash: str
    changed_from_previous: bool
    change_summary: str
    created_at: float


@dataclass(frozen=True)
class ContentItem:
    id: str
    competitor_id: str
    source_url: str
    title: str
    summary: str
    published: str
    themes: List[str]
    raw_text: str
    created_at: float


@dataclass(frozen=True)
class EmailItem:
    id: str
    competitor_id: str
    subject: str
    preheader: str
    body_text: str
    body_html: str
    received_date: str
    analysis_json: Dict[str, Any]
    created_at: float


@dataclass(frozen=True)
class Analysis:
    id: str
    source_type: str
    source_id: str
    competitor_id: str
    analysis_type: str
    content_json: Dict[str, Any]
    content_text: str
    model: str
    created_at: float


@dataclass(frozen=True)
class Briefing:
    id: str
    week_label: str
    content_text: str
    content_json: Dict[str, Any]
    model: str
    created_at: float


# ---------------------------------------------------------------------------
# Database connection
# ---------------------------------------------------------------------------

def _db_path() -> Path:
    import os
    env = os.getenv("RADAR_DB_PATH")
    if env:
        return Path(env).expanduser().resolve()
    return Path(__file__).resolve().parent.parent / DEFAULT_DB_RELATIVE


@st.cache_resource
def get_conn() -> sqlite3.Connection:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    _init_schema(conn)
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ad_snapshots (
            id TEXT PRIMARY KEY,
            competitor_id TEXT NOT NULL,
            ad_id TEXT NOT NULL,
            page_id TEXT DEFAULT '',
            headline TEXT DEFAULT '',
            body_text TEXT DEFAULT '',
            cta_text TEXT DEFAULT '',
            link_url TEXT DEFAULT '',
            media_type TEXT DEFAULT '',
            platform TEXT DEFAULT '',
            started_running TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            raw_json TEXT DEFAULT '{}',
            created_at REAL NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS page_snapshots (
            id TEXT PRIMARY KEY,
            competitor_id TEXT NOT NULL,
            url TEXT NOT NULL,
            title TEXT DEFAULT '',
            text_content TEXT DEFAULT '',
            html_hash TEXT DEFAULT '',
            changed_from_previous INTEGER DEFAULT 0,
            change_summary TEXT DEFAULT '',
            created_at REAL NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS content_items (
            id TEXT PRIMARY KEY,
            competitor_id TEXT NOT NULL,
            source_url TEXT DEFAULT '',
            title TEXT DEFAULT '',
            summary TEXT DEFAULT '',
            published TEXT DEFAULT '',
            themes TEXT DEFAULT '[]',
            raw_text TEXT DEFAULT '',
            created_at REAL NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS email_items (
            id TEXT PRIMARY KEY,
            competitor_id TEXT NOT NULL,
            subject TEXT DEFAULT '',
            preheader TEXT DEFAULT '',
            body_text TEXT DEFAULT '',
            body_html TEXT DEFAULT '',
            received_date TEXT DEFAULT '',
            analysis_json TEXT DEFAULT '{}',
            created_at REAL NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            id TEXT PRIMARY KEY,
            source_type TEXT NOT NULL,
            source_id TEXT DEFAULT '',
            competitor_id TEXT DEFAULT '',
            analysis_type TEXT NOT NULL,
            content_json TEXT DEFAULT '{}',
            content_text TEXT DEFAULT '',
            model TEXT DEFAULT '',
            created_at REAL NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS briefings (
            id TEXT PRIMARY KEY,
            week_label TEXT NOT NULL,
            content_text TEXT DEFAULT '',
            content_json TEXT DEFAULT '{}',
            model TEXT DEFAULT '',
            created_at REAL NOT NULL
        );
    """)

    # Indexes
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ads_competitor ON ad_snapshots(competitor_id, created_at);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pages_competitor ON page_snapshots(competitor_id, created_at);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_content_competitor ON content_items(competitor_id, created_at);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_email_competitor ON email_items(competitor_id, created_at);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_analyses_source ON analyses(source_type, competitor_id, created_at);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_briefings_week ON briefings(week_label);")

    conn.commit()


# ---------------------------------------------------------------------------
# Ad snapshots
# ---------------------------------------------------------------------------

def save_ad_snapshot(
    competitor_id: str,
    ad_id: str,
    page_id: str = "",
    headline: str = "",
    body_text: str = "",
    cta_text: str = "",
    link_url: str = "",
    media_type: str = "",
    platform: str = "",
    started_running: str = "",
    status: str = "active",
    raw_json: Optional[Dict] = None,
) -> str:
    conn = get_conn()
    uid = uuid.uuid4().hex
    conn.execute(
        """INSERT INTO ad_snapshots
           (id, competitor_id, ad_id, page_id, headline, body_text, cta_text,
            link_url, media_type, platform, started_running, status, raw_json, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (uid, competitor_id, ad_id, page_id, headline, body_text, cta_text,
         link_url, media_type, platform, started_running, status,
         json.dumps(raw_json or {}), time.time()),
    )
    conn.commit()
    return uid


def list_ad_snapshots(competitor_id: Optional[str] = None, limit: int = 200, days: int = 30) -> List[AdSnapshot]:
    conn = get_conn()
    cutoff = time.time() - (days * 86400)
    if competitor_id:
        rows = conn.execute(
            "SELECT * FROM ad_snapshots WHERE competitor_id=? AND created_at>? ORDER BY created_at DESC LIMIT ?",
            (competitor_id, cutoff, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM ad_snapshots WHERE created_at>? ORDER BY created_at DESC LIMIT ?",
            (cutoff, limit),
        ).fetchall()
    return [_row_to_ad(r) for r in rows]


def _row_to_ad(r: sqlite3.Row) -> AdSnapshot:
    return AdSnapshot(
        id=r["id"], competitor_id=r["competitor_id"], ad_id=r["ad_id"],
        page_id=r["page_id"], headline=r["headline"], body_text=r["body_text"],
        cta_text=r["cta_text"], link_url=r["link_url"], media_type=r["media_type"],
        platform=r["platform"], started_running=r["started_running"],
        status=r["status"], raw_json=json.loads(r["raw_json"] or "{}"),
        created_at=r["created_at"],
    )


# ---------------------------------------------------------------------------
# Page snapshots
# ---------------------------------------------------------------------------

def save_page_snapshot(
    competitor_id: str,
    url: str,
    title: str = "",
    text_content: str = "",
    html_hash: str = "",
    changed_from_previous: bool = False,
    change_summary: str = "",
) -> str:
    conn = get_conn()
    uid = uuid.uuid4().hex
    conn.execute(
        """INSERT INTO page_snapshots
           (id, competitor_id, url, title, text_content, html_hash,
            changed_from_previous, change_summary, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (uid, competitor_id, url, title, text_content, html_hash,
         int(changed_from_previous), change_summary, time.time()),
    )
    conn.commit()
    return uid


def get_latest_page_snapshot(competitor_id: str, url: str) -> Optional[PageSnapshot]:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM page_snapshots WHERE competitor_id=? AND url=? ORDER BY created_at DESC LIMIT 1",
        (competitor_id, url),
    ).fetchone()
    return _row_to_page(row) if row else None


def list_page_snapshots(competitor_id: Optional[str] = None, limit: int = 200, days: int = 30) -> List[PageSnapshot]:
    conn = get_conn()
    cutoff = time.time() - (days * 86400)
    if competitor_id:
        rows = conn.execute(
            "SELECT * FROM page_snapshots WHERE competitor_id=? AND created_at>? ORDER BY created_at DESC LIMIT ?",
            (competitor_id, cutoff, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM page_snapshots WHERE created_at>? ORDER BY created_at DESC LIMIT ?",
            (cutoff, limit),
        ).fetchall()
    return [_row_to_page(r) for r in rows]


def list_page_changes(days: int = 30, limit: int = 100) -> List[PageSnapshot]:
    conn = get_conn()
    cutoff = time.time() - (days * 86400)
    rows = conn.execute(
        "SELECT * FROM page_snapshots WHERE changed_from_previous=1 AND created_at>? ORDER BY created_at DESC LIMIT ?",
        (cutoff, limit),
    ).fetchall()
    return [_row_to_page(r) for r in rows]


def _row_to_page(r: sqlite3.Row) -> PageSnapshot:
    return PageSnapshot(
        id=r["id"], competitor_id=r["competitor_id"], url=r["url"],
        title=r["title"], text_content=r["text_content"], html_hash=r["html_hash"],
        changed_from_previous=bool(r["changed_from_previous"]),
        change_summary=r["change_summary"], created_at=r["created_at"],
    )


# ---------------------------------------------------------------------------
# Content items
# ---------------------------------------------------------------------------

def save_content_item(
    competitor_id: str,
    source_url: str = "",
    title: str = "",
    summary: str = "",
    published: str = "",
    themes: Optional[List[str]] = None,
    raw_text: str = "",
) -> str:
    conn = get_conn()
    uid = uuid.uuid4().hex
    conn.execute(
        """INSERT INTO content_items
           (id, competitor_id, source_url, title, summary, published, themes, raw_text, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (uid, competitor_id, source_url, title, summary, published,
         json.dumps(themes or []), raw_text, time.time()),
    )
    conn.commit()
    return uid


def list_content_items(competitor_id: Optional[str] = None, limit: int = 200, days: int = 30) -> List[ContentItem]:
    conn = get_conn()
    cutoff = time.time() - (days * 86400)
    if competitor_id:
        rows = conn.execute(
            "SELECT * FROM content_items WHERE competitor_id=? AND created_at>? ORDER BY created_at DESC LIMIT ?",
            (competitor_id, cutoff, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM content_items WHERE created_at>? ORDER BY created_at DESC LIMIT ?",
            (cutoff, limit),
        ).fetchall()
    return [_row_to_content(r) for r in rows]


def content_exists(competitor_id: str, source_url: str) -> bool:
    conn = get_conn()
    row = conn.execute(
        "SELECT id FROM content_items WHERE competitor_id=? AND source_url=? LIMIT 1",
        (competitor_id, source_url),
    ).fetchone()
    return row is not None


def _row_to_content(r: sqlite3.Row) -> ContentItem:
    return ContentItem(
        id=r["id"], competitor_id=r["competitor_id"], source_url=r["source_url"],
        title=r["title"], summary=r["summary"], published=r["published"],
        themes=json.loads(r["themes"] or "[]"), raw_text=r["raw_text"],
        created_at=r["created_at"],
    )


# ---------------------------------------------------------------------------
# Email items
# ---------------------------------------------------------------------------

def save_email_item(
    competitor_id: str,
    subject: str = "",
    preheader: str = "",
    body_text: str = "",
    body_html: str = "",
    received_date: str = "",
    analysis_json: Optional[Dict] = None,
) -> str:
    conn = get_conn()
    uid = uuid.uuid4().hex
    conn.execute(
        """INSERT INTO email_items
           (id, competitor_id, subject, preheader, body_text, body_html,
            received_date, analysis_json, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (uid, competitor_id, subject, preheader, body_text, body_html,
         received_date, json.dumps(analysis_json or {}), time.time()),
    )
    conn.commit()
    return uid


def list_email_items(competitor_id: Optional[str] = None, limit: int = 200, days: int = 90) -> List[EmailItem]:
    conn = get_conn()
    cutoff = time.time() - (days * 86400)
    if competitor_id:
        rows = conn.execute(
            "SELECT * FROM email_items WHERE competitor_id=? AND created_at>? ORDER BY created_at DESC LIMIT ?",
            (competitor_id, cutoff, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM email_items WHERE created_at>? ORDER BY created_at DESC LIMIT ?",
            (cutoff, limit),
        ).fetchall()
    return [_row_to_email(r) for r in rows]


def _row_to_email(r: sqlite3.Row) -> EmailItem:
    return EmailItem(
        id=r["id"], competitor_id=r["competitor_id"], subject=r["subject"],
        preheader=r["preheader"], body_text=r["body_text"], body_html=r["body_html"],
        received_date=r["received_date"],
        analysis_json=json.loads(r["analysis_json"] or "{}"),
        created_at=r["created_at"],
    )


# ---------------------------------------------------------------------------
# Analyses
# ---------------------------------------------------------------------------

def save_analysis(
    source_type: str,
    analysis_type: str,
    source_id: str = "",
    competitor_id: str = "",
    content_json: Optional[Dict] = None,
    content_text: str = "",
    model: str = "",
) -> str:
    conn = get_conn()
    uid = uuid.uuid4().hex
    conn.execute(
        """INSERT INTO analyses
           (id, source_type, source_id, competitor_id, analysis_type,
            content_json, content_text, model, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (uid, source_type, source_id, competitor_id, analysis_type,
         json.dumps(content_json or {}), content_text, model, time.time()),
    )
    conn.commit()
    return uid


def list_analyses(source_type: Optional[str] = None, limit: int = 100, days: int = 30) -> List[Analysis]:
    conn = get_conn()
    cutoff = time.time() - (days * 86400)
    if source_type:
        rows = conn.execute(
            "SELECT * FROM analyses WHERE source_type=? AND created_at>? ORDER BY created_at DESC LIMIT ?",
            (source_type, cutoff, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM analyses WHERE created_at>? ORDER BY created_at DESC LIMIT ?",
            (cutoff, limit),
        ).fetchall()
    return [_row_to_analysis(r) for r in rows]


def _row_to_analysis(r: sqlite3.Row) -> Analysis:
    return Analysis(
        id=r["id"], source_type=r["source_type"], source_id=r["source_id"],
        competitor_id=r["competitor_id"], analysis_type=r["analysis_type"],
        content_json=json.loads(r["content_json"] or "{}"),
        content_text=r["content_text"], model=r["model"],
        created_at=r["created_at"],
    )


# ---------------------------------------------------------------------------
# Briefings
# ---------------------------------------------------------------------------

def save_briefing(
    week_label: str,
    content_text: str = "",
    content_json: Optional[Dict] = None,
    model: str = "",
) -> str:
    conn = get_conn()
    uid = uuid.uuid4().hex
    conn.execute(
        """INSERT INTO briefings
           (id, week_label, content_text, content_json, model, created_at)
           VALUES (?,?,?,?,?,?)""",
        (uid, week_label, content_text, json.dumps(content_json or {}), model, time.time()),
    )
    conn.commit()
    return uid


def list_briefings(limit: int = 20) -> List[Briefing]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM briefings ORDER BY created_at DESC LIMIT ?", (limit,),
    ).fetchall()
    return [_row_to_briefing(r) for r in rows]


def get_briefing(briefing_id: str) -> Optional[Briefing]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM briefings WHERE id=?", (briefing_id,)).fetchone()
    return _row_to_briefing(row) if row else None


def _row_to_briefing(r: sqlite3.Row) -> Briefing:
    return Briefing(
        id=r["id"], week_label=r["week_label"],
        content_text=r["content_text"],
        content_json=json.loads(r["content_json"] or "{}"),
        model=r["model"], created_at=r["created_at"],
    )


# ---------------------------------------------------------------------------
# Stats / counts
# ---------------------------------------------------------------------------

def get_counts(days: int = 30) -> Dict[str, int]:
    conn = get_conn()
    cutoff = time.time() - (days * 86400)
    counts = {}
    for table in ["ad_snapshots", "page_snapshots", "content_items", "email_items"]:
        row = conn.execute(f"SELECT COUNT(*) as c FROM {table} WHERE created_at>?", (cutoff,)).fetchone()
        counts[table] = row["c"] if row else 0
    return counts


def hash_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]
