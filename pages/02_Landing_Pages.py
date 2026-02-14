import time
from datetime import datetime

import streamlit as st

from engines.competitors import load_competitors, competitor_name_map
from engines.landing_pages import snapshot_page, analyze_landing_page
from engines.llm import MODELS
from storage.store import list_page_snapshots, list_page_changes, get_latest_page_snapshot
from ui.branding import apply_branding, render_insight_card

st.set_page_config(page_title="Landing Page Tracker", page_icon="🔍", layout="wide", initial_sidebar_state="collapsed")
apply_branding()

competitors = load_competitors()
name_map = competitor_name_map()

st.markdown("<div class='page-title'>Landing Page Tracker</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='page-subtitle'>Snapshot competitor landing pages, detect meaningful changes, and run deep "
    "persuasion teardowns. Changes are tracked over time so you can see how competitors evolve their offers.</div>",
    unsafe_allow_html=True,
)

st.page_link("Home.py", label="Back to Radar", icon="📡")
st.divider()

tab_snapshot, tab_changes, tab_teardown = st.tabs(["Take Snapshots", "Recent Changes", "Deep Teardown"])

# ---- SNAPSHOT TAB ----
with tab_snapshot:
    st.subheader("Snapshot competitor landing pages")

    mode = st.radio("Mode", options=["All configured pages", "Single URL"], horizontal=True)

    model = st.selectbox("Analysis model", options=MODELS, index=3, key="snap_model",
                         help="Used for change detection. gpt-4o-mini is fast and cheap for this.")

    if mode == "All configured pages":
        comps_with_pages = [c for c in competitors if c.landing_pages]
        if not comps_with_pages:
            st.info("No landing pages configured in competitors.json.")
        else:
            st.caption(f"{sum(len(c.landing_pages) for c in comps_with_pages)} URLs across {len(comps_with_pages)} competitors")

            with st.expander("Pages to snapshot"):
                for c in comps_with_pages:
                    st.markdown(f"**{c.name}**")
                    for url in c.landing_pages:
                        st.caption(url)

            if st.button("Snapshot All Pages", type="primary"):
                results = []
                total = sum(len(c.landing_pages) for c in comps_with_pages)

                with st.status(f"Snapshotting {total} pages...", expanded=True) as status:
                    for comp in comps_with_pages:
                        for url in comp.landing_pages:
                            try:
                                result = snapshot_page(comp.id, url, model=model)
                                results.append(result)
                                change_flag = " (CHANGED)" if result.get("changed") else ""
                                st.write(f"- {comp.name}: {url}{change_flag}")
                            except Exception as e:
                                st.write(f"- {comp.name}: {url} — FAILED: {e}")
                                results.append({"url": url, "error": str(e)})

                    changed = [r for r in results if r.get("changed")]
                    status.update(
                        label=f"Done — {len(results)} snapshots, {len(changed)} changes detected",
                        state="complete", expanded=False,
                    )

                st.session_state["snap_results"] = results

        if st.session_state.get("snap_results"):
            results = st.session_state["snap_results"]
            changed = [r for r in results if r.get("changed")]
            if changed:
                st.divider()
                st.subheader(f"{len(changed)} meaningful change(s) detected")
                for r in changed:
                    render_insight_card(
                        f"{name_map.get(r.get('competitor_id', ''), '')} — {r.get('url', '')}",
                        r.get("change_summary", "Change detected."),
                    )
            else:
                st.info("No meaningful changes detected across any tracked pages.")

    else:
        comp_id = st.selectbox(
            "Competitor",
            options=[c.id for c in competitors],
            format_func=lambda cid: name_map.get(cid, cid),
            key="single_snap_comp",
        )
        url = st.text_input("URL", placeholder="https://www.example.com/landing-page")

        if st.button("Snapshot Page", type="primary"):
            if not url.strip():
                st.warning("Enter a URL.")
            else:
                with st.status("Snapshotting...", expanded=True) as status:
                    try:
                        result = snapshot_page(comp_id, url.strip(), model=model)
                        status.update(label="Done", state="complete", expanded=False)

                        if result.get("changed"):
                            render_insight_card("Change Detected", result.get("change_summary", ""))
                        else:
                            st.success(result.get("change_summary", "Snapshot saved."))

                        st.caption(f"Title: {result.get('title', '')} | Text length: {result.get('text_length', 0)} chars")
                    except Exception as e:
                        status.update(label="Failed", state="error")
                        st.error(str(e))


# ---- CHANGES TAB ----
with tab_changes:
    st.subheader("Recent landing page changes")

    days = st.slider("Days back", 7, 90, 30, key="changes_days")
    changes = list_page_changes(days=days)

    if not changes:
        st.info("No meaningful changes detected in this period. Run snapshots regularly to build history.")
    else:
        st.caption(f"{len(changes)} changes found")
        for ch in changes:
            ts = datetime.fromtimestamp(ch.created_at).strftime("%Y-%m-%d %H:%M")
            comp_name = name_map.get(ch.competitor_id, ch.competitor_id)
            with st.expander(f"[{ts}] {comp_name} — {ch.url}"):
                st.markdown(f"**Change summary:** {ch.change_summary}")
                st.caption(f"Page title: {ch.title}")
                with st.expander("Page text (truncated)"):
                    st.text(ch.text_content[:2000])


# ---- TEARDOWN TAB ----
with tab_teardown:
    st.subheader("Deep landing page teardown")
    st.caption("Run a comprehensive AI analysis of a competitor's landing page persuasion structure.")

    comp_id = st.selectbox(
        "Competitor",
        options=[c.id for c in competitors],
        format_func=lambda cid: name_map.get(cid, cid),
        key="teardown_comp",
    )

    # Pre-fill URL options from config
    comp = next((c for c in competitors if c.id == comp_id), None)
    url_options = comp.landing_pages if comp else []

    if url_options:
        url = st.selectbox("URL", options=url_options + ["Custom..."], key="teardown_url_select")
        if url == "Custom...":
            url = st.text_input("Custom URL", key="teardown_custom_url")
    else:
        url = st.text_input("URL", key="teardown_url")

    model = st.selectbox("Model", options=MODELS, index=0, key="teardown_model")

    if st.button("Run Teardown", type="primary"):
        if not url or not url.strip() or url == "Custom...":
            st.warning("Enter a URL.")
        else:
            with st.status("Fetching page and running teardown...", expanded=True) as status:
                try:
                    # Get latest snapshot or fetch fresh
                    latest = get_latest_page_snapshot(comp_id, url)
                    if latest and latest.text_content:
                        text = latest.text_content
                    else:
                        from engines.landing_pages import fetch_page
                        _, text, _ = fetch_page(url)

                    result = analyze_landing_page(
                        competitor_id=comp_id,
                        competitor_name=name_map.get(comp_id, comp_id),
                        url=url,
                        text_content=text,
                        model=model,
                    )
                    status.update(label="Teardown complete", state="complete", expanded=False)
                    st.session_state["teardown_result"] = result
                except Exception as e:
                    status.update(label="Failed", state="error")
                    st.error(str(e))

    result = st.session_state.get("teardown_result")
    if result and not result.get("error"):
        st.divider()

        if result.get("competitive_opportunity"):
            render_insight_card("Competitive Opportunity", result["competitive_opportunity"])

        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Headline:** {result.get('headline', '')}")
            st.markdown(f"**Value Prop:** {result.get('value_proposition', '')}")
            st.markdown(f"**Target:** {result.get('target_audience', '')}")

            offer = result.get("offer_structure") or {}
            if any(offer.values()):
                st.markdown("**Offer Structure**")
                for k, v in offer.items():
                    if v:
                        st.markdown(f"- {k}: {v}")

        with col2:
            cta = result.get("cta_analysis") or {}
            if cta:
                st.markdown(f"**CTA:** {cta.get('primary_cta', '')} (strength: {cta.get('cta_strength', '')})")

            if result.get("persuasion_tactics"):
                st.markdown("**Persuasion Tactics**")
                for t in result["persuasion_tactics"]:
                    st.markdown(f"- {t}")

            if result.get("weaknesses"):
                st.markdown("**Weaknesses**")
                for w in result["weaknesses"]:
                    st.markdown(f"- {w}")

        with st.expander("Full teardown JSON"):
            st.json(result)
