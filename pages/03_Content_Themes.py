from datetime import datetime

import streamlit as st

from engines.competitors import load_competitors, competitor_name_map
from engines.content_feeds import (
    collect_feed_items,
    analyze_content_landscape,
)
from engines.llm import MODELS
from storage.store import list_content_items
from ui.branding import apply_branding, render_insight_card, render_competitor_tag

st.set_page_config(page_title="Content Themes", page_icon="📰", layout="wide", initial_sidebar_state="collapsed")
apply_branding()

competitors = load_competitors()
name_map = competitor_name_map()

st.markdown("<div class='page-title'>Content Themes</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='page-subtitle'>Monitor competitor RSS feeds and editorial content. Detect emerging themes, "
    "convergence signals (multiple competitors covering the same angle), and content gaps you can exploit.</div>",
    unsafe_allow_html=True,
)

st.page_link("Home.py", label="Back to Radar", icon="📡")
st.divider()

tab_collect, tab_analyse, tab_browse = st.tabs(["Collect Content", "Theme Analysis", "Browse Items"])

# ---- COLLECT TAB ----
with tab_collect:
    st.subheader("Fetch competitor content from RSS feeds")

    comps_with_feeds = [c for c in competitors if c.rss_feeds]

    if not comps_with_feeds:
        st.info("No RSS feeds configured in competitors.json. Add rss_feeds URLs for competitors you want to track.")
    else:
        st.caption(f"{sum(len(c.rss_feeds) for c in comps_with_feeds)} feeds across {len(comps_with_feeds)} competitors")

        with st.expander("Configured feeds"):
            for c in comps_with_feeds:
                st.markdown(f"**{c.name}**")
                for feed in c.rss_feeds:
                    st.caption(feed)

        scrape_full = st.checkbox(
            "Scrape full article text (slower but enables deeper analysis)",
            value=False,
        )

        if st.button("Fetch All Feeds", type="primary"):
            total_new = 0
            with st.status("Fetching RSS feeds...", expanded=True) as status:
                for comp in comps_with_feeds:
                    for feed_url in comp.rss_feeds:
                        try:
                            new = collect_feed_items(comp.id, feed_url, scrape_full=scrape_full)
                            total_new += new
                            st.write(f"- {comp.name}: {new} new items")
                        except Exception as e:
                            st.write(f"- {comp.name}: FAILED — {e}")

                status.update(label=f"Done — {total_new} new items collected", state="complete", expanded=False)

    # Manual URL scrape
    st.divider()
    st.subheader("Add content manually")
    st.caption("Paste a URL to scrape and add to the content database.")

    col1, col2 = st.columns([2, 1])
    with col1:
        manual_url = st.text_input("Article URL", placeholder="https://www.competitor.com/article")
    with col2:
        manual_comp = st.selectbox(
            "Competitor",
            options=[c.id for c in competitors],
            format_func=lambda cid: name_map.get(cid, cid),
            key="manual_content_comp",
        )

    manual_title = st.text_input("Title (optional — will be scraped if empty)")

    if st.button("Add Content Item", type="secondary"):
        if not manual_url.strip():
            st.warning("Enter a URL.")
        else:
            from engines.content_feeds import scrape_article_text
            from storage.store import save_content_item, content_exists

            if content_exists(manual_comp, manual_url.strip()):
                st.warning("This URL is already in the database.")
            else:
                text = scrape_article_text(manual_url.strip())
                save_content_item(
                    competitor_id=manual_comp,
                    source_url=manual_url.strip(),
                    title=manual_title.strip() or "(scraped)",
                    raw_text=text,
                )
                st.success(f"Content item saved for {name_map.get(manual_comp, manual_comp)}.")


# ---- ANALYSIS TAB ----
with tab_analyse:
    st.subheader("Content landscape analysis")
    st.caption("AI-powered analysis of themes and patterns across all collected competitor content.")

    col1, col2 = st.columns([1, 1])
    with col1:
        days = st.slider("Analysis window (days)", 7, 60, 14, key="theme_days")
    with col2:
        model = st.selectbox("Model", options=MODELS, index=0, key="theme_model")

    if st.button("Run Theme Analysis", type="primary"):
        with st.status("Analysing content landscape...", expanded=True) as status:
            result = analyze_content_landscape(days=days, model=model)
            status.update(label="Analysis complete", state="complete", expanded=False)
            st.session_state["theme_result"] = result

    result = st.session_state.get("theme_result")
    if result and not result.get("error"):
        st.divider()

        if result.get("trending_direction"):
            render_insight_card("Trending Direction", result["trending_direction"])

        # Themes
        themes = result.get("themes") or []
        if themes:
            st.subheader("Dominant Themes")
            for theme in themes:
                comp_tags = " ".join([render_competitor_tag(c) for c in (theme.get("competitors") or [])])
                st.markdown(
                    f"**{theme.get('theme', '')}** ({theme.get('count', 0)} articles) {comp_tags}",
                    unsafe_allow_html=True,
                )
                if theme.get("angle"):
                    st.caption(f"Angle: {theme['angle']}")
                if theme.get("example_title"):
                    st.caption(f"Example: {theme['example_title']}")
                st.markdown("---")

        # Convergence
        convergence = result.get("convergence_signals") or []
        if convergence:
            st.subheader("Convergence Signals")
            st.caption("Topics multiple competitors are covering simultaneously")
            for sig in convergence:
                st.markdown(f"- {sig}")

        # Gaps
        gaps = result.get("gaps") or []
        if gaps:
            st.subheader("Content Gaps (Opportunities)")
            for gap in gaps:
                st.markdown(f"- {gap}")

        with st.expander("Full analysis JSON"):
            st.json(result)

    elif result and result.get("error"):
        st.warning(result["error"])


# ---- BROWSE TAB ----
with tab_browse:
    st.subheader("Browse collected content")

    comp_filter = st.selectbox(
        "Filter by competitor",
        options=["All"] + [c.id for c in competitors],
        format_func=lambda x: x if x == "All" else name_map.get(x, x),
        key="browse_content_comp",
    )
    days = st.slider("Days back", 7, 90, 30, key="browse_content_days")

    items = list_content_items(
        competitor_id=comp_filter if comp_filter != "All" else None,
        days=days,
    )

    if not items:
        st.info("No content items found. Fetch some RSS feeds first.")
    else:
        st.caption(f"Showing {len(items)} items")
        for item in items:
            comp_name = name_map.get(item.competitor_id, item.competitor_id)
            ts = datetime.fromtimestamp(item.created_at).strftime("%Y-%m-%d")
            with st.expander(f"[{ts}] [{comp_name}] {item.title or '(no title)'}"):
                if item.source_url:
                    st.markdown(f"[Link]({item.source_url})")
                if item.summary:
                    st.markdown(item.summary[:500])
                if item.published:
                    st.caption(f"Published: {item.published}")
