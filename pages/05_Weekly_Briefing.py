import io
from datetime import datetime

import streamlit as st

from engines.briefing import generate_weekly_briefing
from engines.llm import MODELS
from storage.store import list_briefings, get_briefing
from ui.branding import apply_branding, render_metric_row, render_threat_badge, render_insight_card

try:
    from docx import Document
    HAS_DOCX = True
except Exception:
    HAS_DOCX = False


st.set_page_config(page_title="Weekly Briefing", page_icon="📋", layout="wide", initial_sidebar_state="collapsed")
apply_branding()

st.markdown("<div class='page-title'>Weekly Briefing</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='page-subtitle'>Generate an AI-powered strategic competitive intelligence briefing from all "
    "collected data. This aggregates ads, landing page changes, content themes, and email intelligence into "
    "a single actionable report for your marketing team.</div>",
    unsafe_allow_html=True,
)

st.page_link("Home.py", label="Back to Radar", icon="📡")
st.divider()

tab_generate, tab_past = st.tabs(["Generate Briefing", "Past Briefings"])

# ---- GENERATE TAB ----
with tab_generate:
    st.subheader("Generate this week's briefing")

    col1, col2 = st.columns([1, 1])
    with col1:
        days = st.slider("Data window (days)", 3, 30, 7, key="briefing_days",
                         help="How many days of collected data to include.")
    with col2:
        model = st.selectbox("Model", options=MODELS, index=0, key="briefing_model")

    if st.button("Generate Briefing", type="primary"):
        with st.status("Aggregating data and generating briefing...", expanded=True) as status:
            result = generate_weekly_briefing(days=days, model=model)
            status.update(label="Briefing generated", state="complete", expanded=False)
            st.session_state["briefing_result"] = result

    result = st.session_state.get("briefing_result")
    if result:
        if result.get("error"):
            st.warning(result["error"])
        else:
            st.divider()

            # Structured summary header
            structured = result.get("structured") or {}
            if structured:
                threat_level = structured.get("threat_level", "low")

                header_html = f"""
                <div style="display:flex; align-items:center; gap:1rem; margin-bottom:1rem;">
                    <span style="font-family:'Poppins',sans-serif; font-weight:800; font-size:24px;">
                        {result.get('week_label', 'This Week')}
                    </span>
                    {render_threat_badge(threat_level)}
                </div>
                """
                st.markdown(header_html, unsafe_allow_html=True)

                inputs = result.get("inputs_summary") or {}
                render_metric_row([
                    (inputs.get("ads", 0), "Ads Analysed"),
                    (inputs.get("page_changes", 0), "Page Changes"),
                    (inputs.get("content", 0), "Content Items"),
                    (inputs.get("emails", 0), "Emails Analysed"),
                ])

                if structured.get("top_threat"):
                    render_insight_card("Top Threat", structured["top_threat"])
                if structured.get("top_opportunity"):
                    render_insight_card("Top Opportunity", structured["top_opportunity"])

                if structured.get("action_items"):
                    st.subheader("Action Items")
                    for i, action in enumerate(structured["action_items"], 1):
                        st.markdown(f"**{i}.** {action}")

            # Full briefing
            st.divider()
            st.subheader("Full Briefing")
            briefing_text = result.get("briefing_text", "")
            st.markdown(briefing_text)

            # Download
            st.divider()
            col_dl1, col_dl2 = st.columns(2)
            with col_dl1:
                st.download_button(
                    "Download as Markdown",
                    data=briefing_text,
                    file_name=f"competitive_briefing_{result.get('week_label', 'week').replace(' ', '_')}.md",
                    mime="text/markdown",
                )
            with col_dl2:
                if HAS_DOCX:
                    doc = Document()
                    doc.add_heading("Competitive Intelligence Briefing", 0)
                    doc.add_paragraph(result.get("week_label", ""))
                    for line in briefing_text.split("\n"):
                        line = line.strip()
                        if line.startswith("# "):
                            doc.add_heading(line[2:], level=1)
                        elif line.startswith("## "):
                            doc.add_heading(line[3:], level=2)
                        elif line.startswith("### "):
                            doc.add_heading(line[4:], level=3)
                        elif line:
                            doc.add_paragraph(line)
                    buf = io.BytesIO()
                    doc.save(buf)
                    st.download_button(
                        "Download as DOCX",
                        data=buf.getvalue(),
                        file_name=f"competitive_briefing_{result.get('week_label', 'week').replace(' ', '_')}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )


# ---- PAST BRIEFINGS TAB ----
with tab_past:
    st.subheader("Past briefings")

    briefings = list_briefings(limit=20)

    if not briefings:
        st.info("No past briefings found. Generate your first one above.")
    else:
        for b in briefings:
            ts = datetime.fromtimestamp(b.created_at).strftime("%Y-%m-%d %H:%M")
            structured = b.content_json or {}
            threat = structured.get("threat_level", "")
            summary = structured.get("executive_summary", "")[:200]

            with st.expander(f"[{ts}] {b.week_label} {f'— Threat: {threat}' if threat else ''}"):
                if summary:
                    st.markdown(f"**Summary:** {summary}")
                if structured.get("action_items"):
                    st.markdown("**Actions:**")
                    for a in structured["action_items"][:5]:
                        st.markdown(f"- {a}")
                if b.content_text:
                    with st.expander("Full briefing text"):
                        st.markdown(b.content_text)
