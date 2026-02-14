"""Radar branding — matches the Omni hub aesthetic with a distinct accent."""

import streamlit as st

FOOL_COLORS = {
    "gold": "#FFB81C",
    "bronze": "#CF7F00",
    "red": "#F9423A",
    "magenta": "#E31C79",
    "purple": "#981E97",
    "blue": "#485CC7",
    "cyan": "#0095C8",
    "green": "#43B02A",
    "midgray": "#53565A",
    "black": "#000000",
}

# Radar uses cyan as its accent to differentiate from Omni's gold
RADAR_ACCENT = FOOL_COLORS["cyan"]
RADAR_ACCENT_DIM = "rgba(0,149,200,0.25)"


def apply_branding(footer_text: str = "Competitive Radar") -> None:
    st.markdown(
        f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;700;800;900&family=Inter:wght@300;400;600;700&display=swap');

#MainMenu {{ visibility: hidden; }}
footer {{ visibility: hidden; }}
header[data-testid="stHeader"] {{ background: transparent; }}

section[data-testid="stSidebar"],
aside[data-testid="stSidebar"],
div[data-testid="stSidebarNav"] {{ display: none; }}
div[data-testid="collapsedControl"] {{ display: none; }}

html, body {{ background: {FOOL_COLORS['black']}; }}

[data-testid="stAppViewContainer"] {{
  background: radial-gradient(ellipse at 30% 0%, #0a1a28 0%, {FOOL_COLORS['black']} 60%);
  color: rgba(255,255,255,0.92);
}}

.stApp {{ color: rgba(255,255,255,0.92); }}

*, html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; }}

.block-container {{
  padding-top: 3.25rem;
  padding-bottom: 3.25rem;
  max-width: 1200px;
}}

h1, h2, h3, .stTitle, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 {{
  font-family: 'Poppins', sans-serif;
  font-weight: 800;
  color: rgba(255,255,255,0.96);
  letter-spacing: -0.02em;
}}

.hero-title {{
  font-family: 'Poppins', sans-serif;
  font-weight: 900;
  font-size: 56px;
  line-height: 1.06;
  margin: 1.5rem 0 0.75rem 0;
  color: rgba(255,255,255,0.96);
}}

.page-title {{
  font-family: 'Poppins', sans-serif;
  font-weight: 800;
  font-size: 48px;
  line-height: 1.08;
  margin: 0 0 0.75rem 0;
  color: rgba(255,255,255,0.96);
}}

.page-subtitle {{
  font-size: 18px;
  line-height: 1.55;
  max-width: 1000px;
  color: rgba(255,255,255,0.78);
  margin: 0 0 1.5rem 0;
}}

.brand-footer {{
  position: fixed;
  right: 48px;
  bottom: 32px;
  font-family: 'Poppins', sans-serif;
  font-weight: 700;
  font-size: 20px;
  color: {RADAR_ACCENT};
  opacity: 0.7;
  z-index: 1000;
  pointer-events: none;
}}

/* Metric cards */
.metric-row {{
  display: flex;
  gap: 1.25rem;
  margin: 1.25rem 0;
  flex-wrap: wrap;
}}
.metric-card {{
  flex: 1;
  min-width: 160px;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 16px;
  padding: 1.0rem 1.1rem;
}}
.metric-card-value {{
  font-family: 'Poppins', sans-serif;
  font-weight: 800;
  font-size: 32px;
  color: {RADAR_ACCENT};
}}
.metric-card-label {{
  font-size: 13px;
  color: rgba(255,255,255,0.65);
  margin-top: 0.15rem;
}}

/* Threat badge */
.threat-badge {{
  display: inline-block;
  padding: 0.25rem 0.75rem;
  border-radius: 999px;
  font-family: 'Poppins', sans-serif;
  font-weight: 700;
  font-size: 13px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}}
.threat-low {{ background: rgba(67,176,42,0.20); color: #43B02A; border: 1px solid rgba(67,176,42,0.4); }}
.threat-moderate {{ background: rgba(255,184,28,0.20); color: #FFB81C; border: 1px solid rgba(255,184,28,0.4); }}
.threat-elevated {{ background: rgba(207,127,0,0.20); color: #CF7F00; border: 1px solid rgba(207,127,0,0.4); }}
.threat-high {{ background: rgba(249,66,58,0.20); color: #F9423A; border: 1px solid rgba(249,66,58,0.4); }}

/* Insight card */
.insight-card {{
  background: rgba(0,149,200,0.08);
  border: 1px solid rgba(0,149,200,0.25);
  border-radius: 16px;
  padding: 1.1rem 1.2rem;
  margin: 0.75rem 0;
}}
.insight-card-title {{
  font-family: 'Poppins', sans-serif;
  font-weight: 800;
  font-size: 16px;
  margin-bottom: 0.35rem;
}}
.insight-card-body {{
  font-size: 14px;
  line-height: 1.55;
  color: rgba(255,255,255,0.82);
}}

/* Competitor tag */
.comp-tag {{
  display: inline-block;
  padding: 0.15rem 0.55rem;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  margin: 0.1rem 0.2rem;
  background: rgba(255,255,255,0.08);
  border: 1px solid rgba(255,255,255,0.18);
}}

/* Buttons */
div.stButton > button[kind="primary"],
div.stDownloadButton > button {{
  background-color: {RADAR_ACCENT};
  color: #000000;
  border: 0;
  border-radius: 9999px;
  padding: 0.50rem 1.25rem;
  font-family: 'Poppins', sans-serif;
  font-weight: 700;
}}
div.stButton > button[kind="primary"]:hover,
div.stDownloadButton > button:hover {{
  filter: brightness(0.92);
}}

div.stButton > button[kind="secondary"] {{
  background: rgba(255,255,255,0.02);
  color: rgba(255,255,255,0.92);
  border: 2px solid rgba(255,255,255,0.55);
  border-radius: 16px;
  padding: 0.55rem 1.0rem;
  font-family: 'Poppins', sans-serif;
  font-weight: 600;
}}
div.stButton > button[kind="secondary"]:hover {{
  background: rgba(255,255,255,0.06);
  border-color: rgba(255,255,255,0.85);
}}

/* Inputs */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea {{
  background: rgba(255,255,255,0.06);
  color: rgba(255,255,255,0.92);
  border: 1px solid rgba(255,255,255,0.20);
  border-radius: 12px;
}}
[data-baseweb="select"] > div {{
  background: rgba(255,255,255,0.06);
  border-radius: 12px;
  border: 1px solid rgba(255,255,255,0.20);
}}
label, .stCaption {{ color: rgba(255,255,255,0.78) !important; }}
hr {{ border-color: rgba(255,255,255,0.12); }}
a {{ color: {RADAR_ACCENT}; text-decoration: underline; }}
a:hover {{ color: rgba(0,149,200,1.0); }}

/* Tabs */
div[data-testid="stTabs"] button {{
  font-family: 'Poppins', sans-serif;
  font-weight: 600;
}}
</style>
""",
        unsafe_allow_html=True,
    )
    st.markdown(f"<div class='brand-footer'>{footer_text}</div>", unsafe_allow_html=True)


def render_metric_row(metrics: list[tuple[str, str | int]]) -> None:
    """Render a row of metric cards."""
    cards = ""
    for value, label in metrics:
        cards += f"""
        <div class='metric-card'>
          <div class='metric-card-value'>{value}</div>
          <div class='metric-card-label'>{label}</div>
        </div>"""
    st.markdown(f"<div class='metric-row'>{cards}</div>", unsafe_allow_html=True)


def render_threat_badge(level: str) -> str:
    level_lower = (level or "low").lower()
    return f"<span class='threat-badge threat-{level_lower}'>{level_lower}</span>"


def render_insight_card(title: str, body: str) -> None:
    st.markdown(
        f"""<div class='insight-card'>
  <div class='insight-card-title'>{title}</div>
  <div class='insight-card-body'>{body}</div>
</div>""",
        unsafe_allow_html=True,
    )


def render_competitor_tag(name: str) -> str:
    return f"<span class='comp-tag'>{name}</span>"
