# Competitive Radar 📡

A Streamlit-powered competitive intelligence tool for The Motley Fool Australia's marketing team. Monitors competitor ads, landing pages, editorial content, and emails — then uses AI to produce actionable strategic briefings.

## Features

| Tool | What it does |
|------|-------------|
| **Meta Ads Monitor** | Fetch and analyse competitor ads from Meta Ad Library (by page ID or keyword). Manual entry for ads spotted in the wild. |
| **Landing Page Tracker** | Snapshot competitor landing pages, detect meaningful changes (headline, offer, CTA shifts), run deep persuasion teardowns. |
| **Content Themes** | Monitor competitor RSS feeds, classify content into themes, detect convergence signals and content gaps. |
| **Email Intelligence** | Paste competitor emails for instant AI teardown — subject line tactics, offer structures, persuasion techniques. Cross-email pattern analysis. |
| **Weekly Briefing** | AI-generated strategic briefing aggregating all collected data into threats, opportunities, and action items. |
| **History & Trends** | Browse all data by competitor, view past analyses, and track the activity timeline. |

## Architecture

```
radar/
├── Home.py                    # Dashboard homepage
├── competitors.json           # Competitor configuration
├── engines/
│   ├── meta_ads.py            # Meta Ad Library collector
│   ├── landing_pages.py       # Landing page snapshot + change detection
│   ├── content_feeds.py       # RSS/editorial monitoring
│   ├── email_monitor.py       # Email analysis engine
│   ├── briefing.py            # Weekly briefing generator
│   ├── competitors.py         # Competitor config loader
│   └── llm.py                 # LLM wrappers (OpenAI)
├── storage/
│   └── store.py               # SQLite storage (WAL mode)
├── ui/
│   └── branding.py            # Dark theme branding (matches Omni hub)
├── pages/
│   ├── 01_Meta_Ads.py
│   ├── 02_Landing_Pages.py
│   ├── 03_Content_Themes.py
│   ├── 04_Email_Intel.py
│   ├── 05_Weekly_Briefing.py
│   └── 06_History.py
└── utils.py                   # Secrets + API client helpers
```

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure secrets

Create `.streamlit/secrets.toml`:

```toml
[openai]
api_key = "sk-..."

# Optional: Meta Ad Library API access
[meta]
access_token = "..."

# Optional: Google Gemini (not currently used but ready)
[google]
api_key = "..."
```

**Getting a Meta Ad Library access token:**
1. Create a Meta Developer account at https://developers.facebook.com
2. Create an app and request access to the Marketing API
3. Generate a long-lived access token
4. Note: Basic access allows searching by keyword. Page-level access requires additional permissions.

### 3. Configure competitors

Edit `competitors.json` to add/remove competitors. Each competitor can have:
- `meta_page_id` — their Facebook page ID (for Meta Ad Library API)
- `landing_pages` — URLs to monitor for changes
- `rss_feeds` — RSS feed URLs for content tracking
- `email_label` — tag for matching emails to this competitor

### 4. Run

```bash
streamlit run Home.py
```

## Recommended Workflow

### Daily (2 minutes)
- When you receive a competitor email, paste it into **Email Intelligence**

### Weekly (10 minutes)
1. Run **Content Themes** → Fetch All Feeds
2. Run **Landing Page Tracker** → Snapshot All Pages
3. Check **Meta Ads** for any competitors with configured page IDs
4. Generate the **Weekly Briefing**
5. Share the briefing with your team (download as DOCX or Markdown)

### Ad-hoc
- Spot a competitor ad? Log it in **Meta Ads** → Manual Entry
- Curious about a competitor's landing page? Run a **Deep Teardown**
- Planning a campaign? Check **History & Trends** to see what competitors have been doing in that space

## Extending

### Add a new competitor
Edit `competitors.json` and add an entry with the relevant fields.

### Add a new data source
1. Create a new engine in `engines/`
2. Add storage tables in `storage/store.py`
3. Create a page in `pages/`
4. Add it to the homepage navigation in `Home.py`

### Connect to Slack
The weekly briefing can be posted to Slack by adding a Slack webhook integration to the briefing generator. The `briefing_text` output is Markdown-formatted and compatible with Slack's markup.

## Technical Notes

- **Storage**: SQLite with WAL mode for basic concurrency. For team-wide deployment, consider migrating to PostgreSQL.
- **Models**: Defaults to GPT-4.1 for analysis tasks, GPT-4o-mini for fast/cheap tasks. All model selections are configurable per-page.
- **Rate limits**: The Meta Ad Library API has rate limits. The tool doesn't implement automatic pagination yet — each fetch returns up to the specified limit.
- **Branding**: Uses a cyan accent to differentiate from the Omni hub's gold. Same dark theme, typography, and layout patterns.
