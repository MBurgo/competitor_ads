import streamlit as st

from ui.branding import apply_branding, RADAR_ACCENT, render_metric_row, render_threat_badge
from storage.store import get_counts

st.set_page_config(
    page_title="Competitive Radar",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="collapsed",
)
apply_branding()

# --- Hero ---
st.markdown(
    "<div class='hero-title'>Competitive Radar</div>",
    unsafe_allow_html=True,
)
st.markdown(
    "<div class='page-subtitle'>Monitor competitor ads, landing pages, content, and emails across the Australian financial publishing landscape. Get AI-powered strategic intelligence delivered weekly.</div>",
    unsafe_allow_html=True,
)

# --- Live counts ---
counts = get_counts(days=30)
render_metric_row([
    (counts.get("ad_snapshots", 0), "Ads Tracked (30d)"),
    (counts.get("page_snapshots", 0), "Page Snapshots (30d)"),
    (counts.get("content_items", 0), "Content Items (30d)"),
    (counts.get("email_items", 0), "Emails Analysed (30d)"),
])

st.markdown("---")

# --- Navigation tiles ---
st.markdown(
    """
<style>
.nav-tiles {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1.25rem;
  margin: 1.25rem 0 2rem 0;
}
.nav-tile {
  background: rgba(255,255,255,0.03);
  border: 2px solid rgba(255,255,255,0.14);
  border-radius: 20px;
  padding: 1.35rem 1.25rem;
  min-height: 140px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.nav-tile:hover {
  border-color: rgba(0,149,200,0.5);
  background: rgba(0,149,200,0.04);
}
.nav-tile-icon {
  font-size: 28px;
  margin-bottom: 0.5rem;
}
.nav-tile-title {
  font-family: 'Poppins', sans-serif;
  font-weight: 800;
  font-size: 18px;
  margin-bottom: 0.35rem;
}
.nav-tile-desc {
  font-size: 13px;
  color: rgba(255,255,255,0.65);
  line-height: 1.45;
}
</style>
""",
    unsafe_allow_html=True,
)

PAGES = [
    {
        "icon": "📢",
        "title": "Meta Ads Monitor",
        "desc": "Track competitor paid ads from the Meta Ad Library. Analyse creative patterns, offers, and targeting.",
        "page": "pages/01_Meta_Ads.py",
    },
    {
        "icon": "🔍",
        "title": "Landing Page Tracker",
        "desc": "Snapshot competitor landing pages and detect meaningful changes to headlines, offers, and CTAs.",
        "page": "pages/02_Landing_Pages.py",
    },
    {
        "icon": "📰",
        "title": "Content Themes",
        "desc": "Monitor competitor RSS feeds and articles. Detect emerging themes and content gaps.",
        "page": "pages/03_Content_Themes.py",
    },
    {
        "icon": "✉️",
        "title": "Email Intelligence",
        "desc": "Analyse competitor emails for subject line tactics, offers, persuasion techniques, and patterns.",
        "page": "pages/04_Email_Intel.py",
    },
    {
        "icon": "📋",
        "title": "Weekly Briefing",
        "desc": "Generate an AI-powered strategic briefing from all collected competitive data.",
        "page": "pages/05_Weekly_Briefing.py",
    },
    {
        "icon": "📊",
        "title": "History & Trends",
        "desc": "Browse historical data, past briefings, and track competitive trends over time.",
        "page": "pages/06_History.py",
    },
]

cols = st.columns(3, gap="large")
for i, page in enumerate(PAGES):
    with cols[i % 3]:
        if st.button(
            f"{page['icon']}  {page['title']}\n\n{page['desc']}",
            type="secondary",
            use_container_width=True,
            key=f"nav_{i}",
        ):
            st.switch_page(page["page"])
