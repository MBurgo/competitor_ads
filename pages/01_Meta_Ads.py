import json
import time

import streamlit as st

from engines.competitors import load_competitors, competitor_name_map
from engines.meta_ads import (
    fetch_ads_for_page,
    fetch_ads_by_keyword,
    parse_and_store_ads,
    analyze_ad_creative,
    manual_ad_entry,
)
from engines.llm import MODELS
from storage.store import list_ad_snapshots
from ui.branding import apply_branding, render_insight_card

st.set_page_config(page_title="Meta Ads Monitor", page_icon="📢", layout="wide", initial_sidebar_state="collapsed")
apply_branding()

competitors = load_competitors()
name_map = competitor_name_map()

st.markdown("<div class='page-title'>Meta Ads Monitor</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='page-subtitle'>Track competitor paid ads from the Meta Ad Library. Fetch by page ID or keyword, "
    "then run AI analysis to extract creative patterns, offers, and strategic signals.</div>",
    unsafe_allow_html=True,
)

st.page_link("Home.py", label="Back to Radar", icon="📡")
st.divider()

# --- Tabs ---
tab_fetch, tab_manual, tab_browse = st.tabs(["Fetch from Meta", "Manual Entry", "Browse Saved Ads"])

# ---- FETCH TAB ----
with tab_fetch:
    st.subheader("Fetch ads from Meta Ad Library")

    mode = st.radio("Search by", options=["Competitor Page ID", "Keyword"], horizontal=True)

    if mode == "Competitor Page ID":
        comps_with_meta = [c for c in competitors if c.meta_page_id]
        if not comps_with_meta:
            st.info("No competitors have Meta page IDs configured. Edit competitors.json to add them, or use keyword search.")
        else:
            selected = st.selectbox(
                "Competitor",
                options=[c.id for c in comps_with_meta],
                format_func=lambda cid: name_map.get(cid, cid),
            )
            comp = next((c for c in comps_with_meta if c.id == selected), None)
            if comp:
                st.caption(f"Page ID: {comp.meta_page_id}")

            col1, col2 = st.columns([1, 1])
            with col1:
                country = st.text_input("Country code", value="AU")
            with col2:
                limit = st.slider("Max ads", 5, 50, 25)

            if st.button("Fetch Ads", type="primary"):
                with st.status("Fetching from Meta Ad Library...", expanded=True) as status:
                    try:
                        raw = fetch_ads_for_page(comp.meta_page_id, ad_reached_countries=country, limit=limit)
                        st.write(f"Retrieved {len(raw)} ads")
                        saved = parse_and_store_ads(comp.id, raw)
                        st.write(f"Stored {saved} ads")
                        status.update(label=f"Done — {saved} ads saved", state="complete")
                        st.session_state["meta_last_raw"] = raw
                        st.session_state["meta_last_comp"] = comp.id
                    except Exception as e:
                        status.update(label="Failed", state="error")
                        st.error(str(e))

    else:
        keyword = st.text_input("Keyword", value="investing Australia", placeholder="e.g., stock tips, investing, financial advice")
        comp_tag = st.selectbox(
            "Tag results to competitor (optional)",
            options=["(none)"] + [c.id for c in competitors],
            format_func=lambda x: x if x == "(none)" else name_map.get(x, x),
        )
        col1, col2 = st.columns([1, 1])
        with col1:
            country = st.text_input("Country code", value="AU", key="kw_country")
        with col2:
            limit = st.slider("Max ads", 5, 50, 25, key="kw_limit")

        if st.button("Search Ads", type="primary"):
            with st.status(f"Searching Meta Ad Library for '{keyword}'...", expanded=True) as status:
                try:
                    raw = fetch_ads_by_keyword(keyword, ad_reached_countries=country, limit=limit)
                    st.write(f"Retrieved {len(raw)} ads")
                    tag = comp_tag if comp_tag != "(none)" else "keyword_search"
                    saved = parse_and_store_ads(tag, raw)
                    st.write(f"Stored {saved} ads")
                    status.update(label=f"Done — {saved} ads saved", state="complete")
                    st.session_state["meta_last_raw"] = raw
                    st.session_state["meta_last_comp"] = tag
                except Exception as e:
                    status.update(label="Failed", state="error")
                    st.error(str(e))

    # Analysis of last fetch
    if st.session_state.get("meta_last_raw"):
        st.divider()
        st.subheader("Analyse fetched ads")

        model = st.selectbox("Model", options=MODELS, index=0, key="meta_analysis_model")
        comp_id = st.session_state.get("meta_last_comp", "")
        comp_name = name_map.get(comp_id, comp_id)

        if st.button("Run AI Analysis", type="primary"):
            with st.status("Analysing ad creative...", expanded=True) as status:
                result = analyze_ad_creative(
                    competitor_id=comp_id,
                    competitor_name=comp_name,
                    ads=st.session_state["meta_last_raw"],
                    model=model,
                )
                status.update(label="Analysis complete", state="complete", expanded=False)
                st.session_state["meta_last_analysis"] = result

        analysis = st.session_state.get("meta_last_analysis")
        if analysis and not analysis.get("error"):
            st.divider()

            if analysis.get("strategic_takeaway"):
                render_insight_card("Strategic Takeaway", analysis["strategic_takeaway"])

            col1, col2, col3 = st.columns(3)
            with col1:
                st.markdown("**Primary Angles**")
                for a in (analysis.get("primary_angles") or []):
                    st.markdown(f"- {a}")
            with col2:
                st.markdown("**Emotional Triggers**")
                for t in (analysis.get("emotional_triggers") or []):
                    st.markdown(f"- {t}")
            with col3:
                st.markdown("**Target Audience Signals**")
                for s in (analysis.get("target_audience_signals") or []):
                    st.markdown(f"- {s}")

            with st.expander("Full analysis JSON"):
                st.json(analysis)


# ---- MANUAL ENTRY TAB ----
with tab_manual:
    st.subheader("Manually log a competitor ad")
    st.caption("Use this when you spot a competitor ad in the wild and want to log it for tracking.")

    comp_id = st.selectbox(
        "Competitor", options=[c.id for c in competitors],
        format_func=lambda cid: name_map.get(cid, cid), key="manual_comp",
    )
    headline = st.text_input("Headline")
    body = st.text_area("Body text", height=150)
    col1, col2 = st.columns(2)
    with col1:
        cta = st.text_input("CTA text")
        platform = st.selectbox("Platform", options=["facebook", "instagram", "google", "youtube", "linkedin", "tiktok", "other"])
    with col2:
        link = st.text_input("Link URL")
        started = st.text_input("Date spotted (optional)", placeholder="2025-02-14")

    if st.button("Save Ad", type="primary"):
        if not headline.strip() and not body.strip():
            st.warning("Enter at least a headline or body text.")
        else:
            manual_ad_entry(
                competitor_id=comp_id, headline=headline, body_text=body,
                cta_text=cta, link_url=link, platform=platform, started_running=started,
            )
            st.success(f"Ad saved for {name_map.get(comp_id, comp_id)}.")


# ---- BROWSE TAB ----
with tab_browse:
    st.subheader("Saved ads")

    comp_filter = st.selectbox(
        "Filter by competitor",
        options=["All"] + [c.id for c in competitors],
        format_func=lambda x: x if x == "All" else name_map.get(x, x),
        key="browse_comp",
    )
    days = st.slider("Days back", 7, 90, 30, key="browse_days")

    ads = list_ad_snapshots(
        competitor_id=comp_filter if comp_filter != "All" else None,
        days=days,
    )

    if not ads:
        st.info("No ads found. Fetch some ads or add them manually.")
    else:
        st.caption(f"Showing {len(ads)} ads")
        for ad in ads:
            with st.expander(f"[{name_map.get(ad.competitor_id, ad.competitor_id)}] {ad.headline or ad.body_text[:60] or '(no text)'}"):
                if ad.headline:
                    st.markdown(f"**Headline:** {ad.headline}")
                if ad.body_text:
                    st.markdown(f"**Body:** {ad.body_text[:500]}")
                if ad.cta_text:
                    st.markdown(f"**CTA:** {ad.cta_text}")
                st.caption(f"Platform: {ad.platform} | Started: {ad.started_running} | Status: {ad.status}")
