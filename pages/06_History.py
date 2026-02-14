from datetime import datetime

import streamlit as st

from engines.competitors import load_competitors, competitor_name_map
from engines.llm import MODELS, query_openai
from storage.store import (
    list_ad_snapshots,
    list_page_snapshots,
    list_content_items,
    list_email_items,
    list_analyses,
    get_counts,
)
from ui.branding import apply_branding, render_metric_row

st.set_page_config(page_title="History & Trends", page_icon="📊", layout="wide", initial_sidebar_state="collapsed")
apply_branding()

competitors = load_competitors()
name_map = competitor_name_map()

st.markdown("<div class='page-title'>History & Trends</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='page-subtitle'>Browse all collected competitive data, view historical analyses, "
    "and track how competitor strategies evolve over time.</div>",
    unsafe_allow_html=True,
)

st.page_link("Home.py", label="Back to Radar", icon="📡")
st.divider()

# --- Overview metrics ---
col1, col2 = st.columns([1, 1])
with col1:
    overview_days = st.selectbox("Time window", options=[7, 14, 30, 60, 90], index=2, format_func=lambda d: f"Last {d} days")
with col2:
    st.write("")  # spacer

counts = get_counts(days=overview_days)
render_metric_row([
    (counts.get("ad_snapshots", 0), "Ads"),
    (counts.get("page_snapshots", 0), "Page Snapshots"),
    (counts.get("content_items", 0), "Content Items"),
    (counts.get("email_items", 0), "Emails"),
])

st.divider()

tab_by_comp, tab_analyses, tab_timeline = st.tabs(["By Competitor", "All Analyses", "Activity Timeline"])

# ---- BY COMPETITOR ----
with tab_by_comp:
    comp_id = st.selectbox(
        "Competitor",
        options=[c.id for c in competitors],
        format_func=lambda cid: name_map.get(cid, cid),
        key="hist_comp",
    )

    comp = next((c for c in competitors if c.id == comp_id), None)
    if comp:
        st.caption(f"Category: {comp.category} | {comp.notes}")

    ads = list_ad_snapshots(competitor_id=comp_id, days=overview_days)
    pages = list_page_snapshots(competitor_id=comp_id, days=overview_days)
    content = list_content_items(competitor_id=comp_id, days=overview_days)
    emails = list_email_items(competitor_id=comp_id, days=overview_days)

    render_metric_row([
        (len(ads), "Ads"),
        (len(pages), "Page Snapshots"),
        (len(content), "Content"),
        (len(emails), "Emails"),
    ])

    if ads:
        with st.expander(f"Ads ({len(ads)})"):
            for ad in ads[:20]:
                ts = datetime.fromtimestamp(ad.created_at).strftime("%Y-%m-%d")
                st.markdown(f"**[{ts}]** {ad.headline or ad.body_text[:80] or '(no text)'}")
                st.caption(f"Platform: {ad.platform} | Status: {ad.status}")

    if pages:
        with st.expander(f"Page Snapshots ({len(pages)})"):
            for p in pages[:20]:
                ts = datetime.fromtimestamp(p.created_at).strftime("%Y-%m-%d")
                change_flag = " ⚠️ CHANGED" if p.changed_from_previous else ""
                st.markdown(f"**[{ts}]** {p.url}{change_flag}")
                if p.change_summary:
                    st.caption(p.change_summary[:200])

    if content:
        with st.expander(f"Content ({len(content)})"):
            for c in content[:20]:
                ts = datetime.fromtimestamp(c.created_at).strftime("%Y-%m-%d")
                st.markdown(f"**[{ts}]** {c.title or '(no title)'}")
                if c.source_url:
                    st.caption(c.source_url)

    if emails:
        with st.expander(f"Emails ({len(emails)})"):
            for em in emails[:20]:
                ts = datetime.fromtimestamp(em.created_at).strftime("%Y-%m-%d")
                analysis = em.analysis_json or {}
                st.markdown(f"**[{ts}]** {em.subject or '(no subject)'}")
                if analysis.get("email_type"):
                    st.caption(f"Type: {analysis['email_type']} | Angle: {analysis.get('primary_angle', '?')}")


# ---- ALL ANALYSES ----
with tab_analyses:
    st.subheader("AI Analyses")

    source_filter = st.selectbox(
        "Source type",
        options=["All", "meta_ads", "landing_page", "content", "email"],
        key="analysis_source_filter",
    )

    analyses = list_analyses(
        source_type=source_filter if source_filter != "All" else None,
        days=overview_days,
    )

    if not analyses:
        st.info("No analyses found for this period.")
    else:
        st.caption(f"Showing {len(analyses)} analyses")
        for a in analyses:
            ts = datetime.fromtimestamp(a.created_at).strftime("%Y-%m-%d %H:%M")
            comp_name = name_map.get(a.competitor_id, a.competitor_id) if a.competitor_id else "Cross-competitor"
            with st.expander(f"[{ts}] {a.analysis_type} — {comp_name} (model: {a.model})"):
                if a.content_text:
                    st.markdown(a.content_text)
                if a.content_json:
                    st.json(a.content_json)


# ---- ACTIVITY TIMELINE ----
with tab_timeline:
    st.subheader("Activity Timeline")
    st.caption("A combined chronological view of all competitive activity.")

    # Merge all items into a timeline
    events = []

    for ad in list_ad_snapshots(days=overview_days, limit=50):
        events.append({
            "time": ad.created_at,
            "type": "Ad",
            "competitor": name_map.get(ad.competitor_id, ad.competitor_id),
            "detail": ad.headline or ad.body_text[:60] or "(no text)",
        })

    for p in list_page_snapshots(days=overview_days, limit=50):
        if p.changed_from_previous:
            events.append({
                "time": p.created_at,
                "type": "Page Change",
                "competitor": name_map.get(p.competitor_id, p.competitor_id),
                "detail": p.change_summary[:100] or p.url,
            })

    for c in list_content_items(days=overview_days, limit=50):
        events.append({
            "time": c.created_at,
            "type": "Content",
            "competitor": name_map.get(c.competitor_id, c.competitor_id),
            "detail": c.title or "(no title)",
        })

    for em in list_email_items(days=overview_days, limit=50):
        events.append({
            "time": em.created_at,
            "type": "Email",
            "competitor": name_map.get(em.competitor_id, em.competitor_id),
            "detail": em.subject or "(no subject)",
        })

    events.sort(key=lambda e: e["time"], reverse=True)

    if not events:
        st.info("No activity found. Start collecting data to build your timeline.")
    else:
        st.caption(f"{len(events)} events in the last {overview_days} days")

        type_icons = {
            "Ad": "📢",
            "Page Change": "🔍",
            "Content": "📰",
            "Email": "✉️",
        }

        for ev in events[:100]:
            ts = datetime.fromtimestamp(ev["time"]).strftime("%Y-%m-%d %H:%M")
            icon = type_icons.get(ev["type"], "•")
            st.markdown(
                f"{icon} **[{ts}]** {ev['type']} — **{ev['competitor']}**: {ev['detail']}"
            )
