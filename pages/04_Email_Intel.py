import json
from datetime import datetime

import streamlit as st

from engines.competitors import load_competitors, competitor_name_map
from engines.email_monitor import (
    store_and_analyze_email,
    analyze_email_patterns,
    clean_email_html,
)
from engines.llm import MODELS
from storage.store import list_email_items
from ui.branding import apply_branding, render_insight_card

st.set_page_config(page_title="Email Intelligence", page_icon="✉️", layout="wide", initial_sidebar_state="collapsed")
apply_branding()

competitors = load_competitors()
name_map = competitor_name_map()

st.markdown("<div class='page-title'>Email Intelligence</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='page-subtitle'>Analyse competitor emails for subject line tactics, offer structures, persuasion "
    "techniques, and strategic patterns. Paste emails you've received from competitor lists to build a "
    "library of competitive email intelligence.</div>",
    unsafe_allow_html=True,
)

st.page_link("Home.py", label="Back to Radar", icon="📡")
st.divider()

tab_add, tab_patterns, tab_browse = st.tabs(["Add & Analyse Email", "Pattern Analysis", "Browse Emails"])

# ---- ADD TAB ----
with tab_add:
    st.subheader("Add a competitor email")
    st.caption("Paste a competitor email to store and run an instant AI teardown.")

    comp_id = st.selectbox(
        "Competitor",
        options=[c.id for c in competitors],
        format_func=lambda cid: name_map.get(cid, cid),
        key="email_comp",
    )

    subject = st.text_input("Subject line")
    preheader = st.text_input("Preheader (optional)")

    input_mode = st.radio("Input format", options=["Plain text", "HTML"], horizontal=True)

    if input_mode == "Plain text":
        body_text = st.text_area(
            "Email body (plain text)",
            height=300,
            placeholder="Paste the full email body text here...",
        )
        body_html = ""
    else:
        body_html = st.text_area(
            "Email body (HTML source)",
            height=300,
            placeholder="Paste the HTML source of the email...",
        )
        body_text = ""

    received = st.text_input("Date received (optional)", placeholder="2025-02-14")
    model = st.selectbox("Analysis model", options=MODELS, index=0, key="email_model")

    if st.button("Analyse & Save", type="primary"):
        if not subject.strip() and not body_text.strip() and not body_html.strip():
            st.warning("Enter at least a subject line or body text.")
        else:
            with st.status("Analysing email...", expanded=True) as status:
                result = store_and_analyze_email(
                    competitor_id=comp_id,
                    subject=subject,
                    body_text=body_text,
                    body_html=body_html,
                    preheader=preheader,
                    received_date=received,
                    competitor_name=name_map.get(comp_id, comp_id),
                    model=model,
                )
                status.update(label="Analysis complete", state="complete", expanded=False)
                st.session_state["email_last_result"] = result

    result = st.session_state.get("email_last_result")
    if result:
        analysis = result.get("analysis") or {}
        if analysis.get("error"):
            st.error(analysis["error"])
        elif analysis:
            st.divider()

            if analysis.get("steal_worthy"):
                render_insight_card("Most Steal-Worthy Element", analysis["steal_worthy"])

            col1, col2, col3 = st.columns(3)
            with col1:
                st.markdown(f"**Email Type:** {analysis.get('email_type', '?')}")
                st.markdown(f"**Primary Angle:** {analysis.get('primary_angle', '?')}")
                st.markdown(f"**Tone:** {analysis.get('tone', '?')}")
                st.markdown(f"**Target Segment:** {analysis.get('target_segment', '?')}")

            with col2:
                sl = analysis.get("subject_line_tactics") or {}
                st.markdown("**Subject Line Analysis**")
                st.markdown(f"- Technique: {sl.get('technique', '?')}")
                st.markdown(f"- Strength: {sl.get('strength', '?')}")
                if sl.get("notes"):
                    st.caption(sl["notes"])

                cta = analysis.get("cta") or {}
                if cta:
                    st.markdown(f"**CTA:** {cta.get('text', '?')} (×{cta.get('count', '?')}, {cta.get('placement', '?')})")

            with col3:
                offer = analysis.get("offer") or {}
                if any(offer.values()):
                    st.markdown("**Offer**")
                    for k, v in offer.items():
                        if v:
                            st.markdown(f"- {k}: {v}")

            col_left, col_right = st.columns(2)
            with col_left:
                if analysis.get("emotional_triggers"):
                    st.markdown("**Emotional Triggers**")
                    for t in analysis["emotional_triggers"]:
                        st.markdown(f"- {t}")

                if analysis.get("copywriting_techniques"):
                    st.markdown("**Copywriting Techniques**")
                    for t in analysis["copywriting_techniques"]:
                        st.markdown(f"- {t}")

            with col_right:
                if analysis.get("what_works"):
                    st.markdown("**What Works (learn from)**")
                    for w in analysis["what_works"]:
                        st.markdown(f"- {w}")

                if analysis.get("weaknesses"):
                    st.markdown("**Weaknesses (exploit)**")
                    for w in analysis["weaknesses"]:
                        st.markdown(f"- {w}")

            with st.expander("Full analysis JSON"):
                st.json(analysis)


# ---- PATTERNS TAB ----
with tab_patterns:
    st.subheader("Cross-email pattern analysis")
    st.caption("Analyse patterns across all collected competitor emails to identify trends and opportunities.")

    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        pattern_comp = st.selectbox(
            "Competitor",
            options=["All"] + [c.id for c in competitors],
            format_func=lambda x: x if x == "All" else name_map.get(x, x),
            key="pattern_comp",
        )
    with col2:
        pattern_days = st.slider("Days back", 7, 90, 30, key="pattern_days")
    with col3:
        pattern_model = st.selectbox("Model", options=MODELS, index=0, key="pattern_model")

    if st.button("Run Pattern Analysis", type="primary"):
        with st.status("Analysing email patterns...", expanded=True) as status:
            result = analyze_email_patterns(
                competitor_id=pattern_comp if pattern_comp != "All" else None,
                days=pattern_days,
                model=pattern_model,
            )
            status.update(label="Analysis complete", state="complete", expanded=False)
            st.session_state["email_patterns"] = result

    patterns = st.session_state.get("email_patterns")
    if patterns and not patterns.get("error"):
        st.divider()

        if patterns.get("executive_summary"):
            render_insight_card("Executive Summary", patterns["executive_summary"])

        col1, col2 = st.columns(2)
        with col1:
            if patterns.get("dominant_angles"):
                st.markdown("**Dominant Angles**")
                for a in patterns["dominant_angles"]:
                    st.markdown(f"- {a}")

            if patterns.get("subject_line_patterns"):
                st.markdown("**Subject Line Patterns**")
                for p in patterns["subject_line_patterns"]:
                    st.markdown(f"- {p}")

        with col2:
            if patterns.get("opportunities_for_mf"):
                st.markdown("**Opportunities for Motley Fool AU**")
                for o in patterns["opportunities_for_mf"]:
                    st.markdown(f"- {o}")

            if patterns.get("threats"):
                st.markdown("**Threats**")
                for t in patterns["threats"]:
                    st.markdown(f"- {t}")

        with st.expander("Full pattern analysis"):
            st.json(patterns)

    elif patterns and patterns.get("error"):
        st.warning(patterns["error"])


# ---- BROWSE TAB ----
with tab_browse:
    st.subheader("Browse collected emails")

    comp_filter = st.selectbox(
        "Filter by competitor",
        options=["All"] + [c.id for c in competitors],
        format_func=lambda x: x if x == "All" else name_map.get(x, x),
        key="browse_email_comp",
    )
    days = st.slider("Days back", 7, 180, 90, key="browse_email_days")

    emails = list_email_items(
        competitor_id=comp_filter if comp_filter != "All" else None,
        days=days,
    )

    if not emails:
        st.info("No emails found. Add some competitor emails using the first tab.")
    else:
        st.caption(f"Showing {len(emails)} emails")
        for em in emails:
            comp_name = name_map.get(em.competitor_id, em.competitor_id)
            ts = datetime.fromtimestamp(em.created_at).strftime("%Y-%m-%d")
            analysis = em.analysis_json or {}
            type_tag = analysis.get("email_type", "")

            with st.expander(f"[{ts}] [{comp_name}] {em.subject or '(no subject)'} {f'({type_tag})' if type_tag else ''}"):
                if em.preheader:
                    st.caption(f"Preheader: {em.preheader}")
                if analysis.get("primary_angle"):
                    st.markdown(f"**Angle:** {analysis['primary_angle']}")
                if analysis.get("steal_worthy"):
                    st.markdown(f"**Steal-worthy:** {analysis['steal_worthy']}")
                if em.body_text:
                    with st.expander("Full body text"):
                        st.text(em.body_text[:3000])
