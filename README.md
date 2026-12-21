<div align="center">

# ⚡ Auto Reel Workflow — Autonomous AI Media Brand

### A **$0/month**, 24/7 cloud-native system that discovers trending AI news, writes & verifies scripts, renders 60 fps vertical Reels, runs automated QA, publishes to Instagram, and tracks live Insights — automatically.

[![CI Tests](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/ci.yml/badge.svg)](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/ci.yml)
[![Autonomous Pipeline](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/autonomous_pipeline.yml/badge.svg)](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/autonomous_pipeline.yml)
[![Publish Due Reels](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/publish_due.yml/badge.svg)](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/publish_due.yml)
![Cost](https://img.shields.io/badge/Monthly_Cost-%240%2Fmo-10b981?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![Remotion](https://img.shields.io/badge/Remotion-4.0.550-0b84f3?style=flat-square&logo=react&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-60fps_H.264-007808?style=flat-square&logo=ffmpeg&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-Postgres_%2B_Storage-3ecf8e?style=flat-square&logo=supabase&logoColor=white)
![Meta Graph API](https://img.shields.io/badge/Meta_Graph_API-v22.0-0668e1?style=flat-square&logo=meta&logoColor=white)

<br />

[**Live Dashboard**](https://ai-media-brand-dashboard.onrender.com) ·
[**Architecture**](#-architecture) ·
[**Features**](#-key-features) ·
[**Live Reels**](#-live-published-reels) ·
[**Quickstart**](#-local-quickstart) ·
[**Cloud Setup**](#-247-cloud-deployment-0month) ·
[**CLI Reference**](#-cli-command-reference) ·
[**War Stories**](#-engineering-war-stories)

</div>

---

> [!NOTE]
> Built in one week right after 3rd-semester end-sem exams using **Google Antigravity** — inspired by an Instagram Reel, engineered from scratch to run reliably in production at **$0/month** with zero local machine dependency.

---

## ✨ Key Stats at a Glance

| Metric | Value |
| :--- | :--- |
| **Monthly Cloud Cost** | **$0/month** (free tiers only) |
| **Topic Discovery Sources** | **14** official RSS feeds & public APIs |
| **Daily Pipeline Cadence** | **5× / day** (`09:05, 12:35, 16:35, 19:35, 21:35 IST`) |
| **Auto-Publisher Cadence** | Every **20 minutes** via lightweight GitHub Actions cron |
| **Video Output Spec** | `1080 × 1920` (9:16) · **60 fps** · H.264 / AAC MP4 |
| **Audio Mastering Spec** | Broadcast **`-16 LUFS`** integrated loudness · **`-2.0 dBTP`** true peak |
| **Voiceover Engine** | Free neural TTS (`edge-tts` — no ElevenLabs subscription) |
| **Quality Assurance** | Dual-layer **Technical QA** (FFprobe/loudness) + **Vision Retention QA** (Gemini) |
| **Automated Test Suite** | **21 passing pytest tests** + ESLint & TypeScript checks |
| **Live Production Output** | **12+ published Instagram Reels** tracked in Meta Insights |

---

## 🏗️ Architecture

Everything runs autonomously in the cloud even when your laptop is completely shut down. GitHub renders this diagram interactively — zoom or pan to explore the flow.

```mermaid
flowchart LR
    subgraph DISCOVER["1. Discover & Verify"]
        S["14 Official Sources\n(RSS + Public APIs)"] --> R["Research Engine\nDeduplicate · Verify · Score"]
    end

    subgraph CREATE["2. Script & Render (GitHub Actions · 5×/day)"]
        R --> G["Gemini Free Tier\nGrounded Script & Claim Check"]
        G --> V["edge-tts ($0)\nNeural Voiceover"]
        V --> M["Remotion + Playwright\n+ FFmpeg (1080×1920 · 60fps)"]
        M --> A["FFmpeg Loudnorm\n-16 LUFS · -2.0 dBTP"]
        A --> QA["Technical + Vision QA\n(Auto-reject bad renders)"]
    end

    subgraph CLOUD["3. Shared Cloud State ($0)"]
        DB[("Supabase PostgreSQL\nTopics · Scripts · Schedule · Analytics")]
        S3[("Supabase Storage\nreels/ · styles/ (Auto-cleanup)")]
    end

    subgraph PUBLISH["4. Publish & Learn (Every 20 min)"]
        P["publish_due.yml\nLightweight Python Cron"] --> IG["Meta Instagram Graph API\nOfficial Reels Publishing"]
        IG --> IN["Insights Collector\nViews · Reach · Watch Time · Saves"]
        IN --> DB
    end

    subgraph CONTROL["5. Remote Control"]
        UI["FastAPI Dashboard (Render)\n7 Tabs · Previews · 1-Click Render"] <--> DB
        UI -->|"workflow_dispatch"| CREATE
    end

    QA --> S3
    QA --> DB
    S3 --> P
    DB <--> P
    R <--> DB
```

---

## 🚀 Key Features

- **Autonomous Topic Discovery & Scoring** — Pulls fresh AI announcements, papers, demos, and India AI news from 14 verified sources, deduplicates them, verifies URLs/dates, and ranks candidates for usefulness, novelty, and visual demo potential.
- **Grounded Scripts & Fact Checking** — Generates beginner-friendly hooks, narrations, storyboards, captions, and hashtags with the Gemini free tier, running automated claim validation before rendering.
- **Dynamic Multi-Style Video Engine** — Built with **Remotion 4.0.550**, **React 19**, **Playwright** screen captures, and **FFmpeg**. Preserves contractions/punctuation in kinetic captions, mixes voiceover with background music + SFX, and masters every export to `-16 LUFS / -2.0 dBTP`.
- **Dual-Layer Automated QA** — Blocks any render that fails frame rate, resolution, loudness, true-peak, or Gemini Vision readability/defect checks. Automatically cleans up `qa_failed`, `rejected`, and `48h+` published MP4s so Supabase free-tier storage never overflows.
- **Safe-by-Default Meta Graph API Publishing** — Official Instagram Graph API integration with **Approval Mode** (`AUTO_PUBLISH_ENABLED=false`), IST scheduling slots, dry-run verification, duplicate-post prevention, and instant **Publish Now**.
- **24/7 Cloud Execution Without Flaky Third-Party Cron** — Uses GitHub Actions for both the heavy 5×/day render pipeline ([`autonomous_pipeline.yml`](.github/workflows/autonomous_pipeline.yml)) and a fast, zero-Node 20-minute publisher ([`publish_due.yml`](.github/workflows/publish_due.yml)).
- **Live Analytics & Feedback Loop** — Collects official Instagram Insights (`views`, `reach`, `likes`, `comments`, `shares`, `saved`, `ig_reels_avg_watch_time`) and surfaces visual KPI cards and breakdowns right inside the dashboard.
- **Password-Protected Control Dashboard** — Hosted on Render Free ([ai-media-brand-dashboard.onrender.com](https://ai-media-brand-dashboard.onrender.com)) with 7 clean tabs:
  1. `Overview & Controls` · 2. `Topics Queue` · 3. `Scripts & Editor` · 4. `Reels & Approvals` · 5. `Schedule & Publishing` · 6. `Analytics` · 7. `Logs`

---

## 🎬 Live Published Reels

Published autonomously to **`@pvt.__.garvit_`** via the official Meta Instagram Graph API (12+ live Reels tracked in Insights):

| Reel | Topic | Link |
| :--- | :--- | :--- |
| 🎥 **Diffusers.js** | Open-source AI in the browser | [Watch on Instagram ↗](https://www.instagram.com/reel/DhFgNPJNail/) |
| 🎥 **RAD-TFM** | AI Research Breakthrough | [Watch on Instagram ↗](https://www.instagram.com/reel/DhGhx3ERw1X/) |
| 🎥 **Video World Models at the Edge** | Efficient generative video models | [Watch on Instagram ↗](https://www.instagram.com/reel/DhHfSMMiA7t/) |
| 🎥 **tokenizers v1.0.0** | Faster. Correct. Everywhere. | [Watch on Instagram ↗](https://www.instagram.com/reel/DhNJWOxMuwO/) |
| 🎥 **A²-JEPA** | Teaching AI Consequences | [Watch on Instagram ↗](https://www.instagram.com/reel/DhNJRrjBTf_/) |

---

## 💸 The $0/month Tech Stack

| Layer | Technology | Why It Costs $0 |
| :--- | :--- | :--- |
| **Topic Discovery** | `feedparser` + `httpx` | Official RSS feeds & free public APIs |
| **LLM & Vision QA** | Google AI Studio (`google-genai`) | Gemini API Free Tier |
| **Voiceover** | `edge-tts` | Free Microsoft neural voices |
| **Rendering** | Remotion `4.0.550` + Playwright + FFmpeg | Open-source, runs on GitHub runners |
| **CI/CD & Cron** | GitHub Actions (`autonomous_pipeline.yml`, `publish_due.yml`, `ci.yml`) | Free minutes for public repos |
| **Database** | Supabase PostgreSQL (`psycopg`) | Free tier (local SQLite supported too) |
| **Object Storage** | Supabase Storage (`boto3` S3 API) | Free tier + auto-cleanup of old MP4s |
| **Dashboard** | FastAPI + HTML/CSS/JS on Render Free Docker | Free web service tier |
| **Publishing & Insights** | Meta Instagram Graph API v22.0 | Official free developer API |

---

## 📚 Interactive Deep Dives

<details>
<summary><b>📡 Click to expand: All 14 Official Topic Discovery Sources</b></summary>

<br />

**10 RSS / Atom Feeds**
1. **Google AI Blog** — `https://blog.google/technology/ai/rss/`
2. **Google DeepMind** — `https://deepmind.google/blog/rss.xml`
3. **OpenAI News** — `https://openai.com/news/rss.xml`
4. **Hugging Face Blog** — `https://huggingface.co/blog/feed.xml`
5. **NVIDIA Blog** (AI-filtered) — `https://blogs.nvidia.com/feed/`
6. **Microsoft Azure Blog** (AI-filtered) — `https://azure.microsoft.com/en-us/blog/feed/`
7. **TechCrunch AI** — `https://techcrunch.com/category/artificial-intelligence/feed/`
8. **Analytics India Magazine** (AI-filtered) — `https://analyticsindiamag.com/feed/`
9. **PIB India — MeitY / Govt** (AI-filtered) — `https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3`
10. **India AI News Feed** (AI-filtered) — Google News India (`when:7d`)

**4 Official Public APIs**
11. **Hugging Face Daily Papers** — `huggingface.co/api/daily_papers`
12. **Hugging Face Trending Spaces** — live demos & free tools
13. **GitHub Trending AI Repositories** — optional `GITHUB_TOKEN` lifts rate limit from 60 → 5,000 req/hr
14. **arXiv AI Papers** — recent research preprints

Defined in [`ai-media-brand/src/ai_brand/research/sources.py`](ai-media-brand/src/ai_brand/research/sources.py).

</details>

<details>
<summary><b>📂 Click to expand: Repository Structure</b></summary>

```text
auto_reel_workflow/
├── .github/workflows/
│   ├── autonomous_pipeline.yml   # 5×/day cloud render cycle + manual topic_key dispatch
│   ├── publish_due.yml           # Lightweight 20-min auto-publisher & Insights collector
│   └── ci.yml                    # Automated pytest suite on push / PR
├── ai-media-brand/
│   ├── docs/CLOUD_DEPLOYMENT_GUIDE.md
│   ├── src/ai_brand/
│   │   ├── research/             # sources.py, verifier.py, scorer.py, pipeline.py
│   │   ├── scripts/              # source_reader.py, generator.py, validator.py, pipeline.py
│   │   ├── video/                # style_planner.py, asset_collector.py, media_search.py,
│   │   │                         # audio_engine.py, renderer.py, qa_inspector.py, pipeline.py
│   │   ├── publishing/           # meta_client.py, scheduler.py, pipeline.py
│   │   ├── analytics/            # insights_client.py, optimizer.py
│   │   ├── cloud/                # storage.py (Supabase S3/R2 sync + cleanup)
│   │   ├── dashboard/            # app.py + static UI (7 tabs, password-protected)
│   │   ├── cli.py                # `ai-brand` CLI entrypoint
│   │   ├── config.py             # Pydantic settings with secret trimming
│   │   ├── db.py                 # Dual SQLite / Supabase PostgreSQL layer
│   │   ├── models.py             # Shared data schemas
│   │   ├── notifications.py      # Optional webhook alerts
│   │   └── orchestrator.py       # End-to-end autonomous cycle controller
│   ├── tests/                    # 21 pytest unit & integration tests
│   ├── pyproject.toml
│   └── .env.example
├── remotion-studio/
│   └── src/
│       ├── DynamicBrandReel.tsx  # Main vertical 9:16 composition
│       ├── InteractiveScenes.tsx # Cursor/click/card interactive animations
│       ├── CustomTopicScenes.tsx # Topic-specific custom motion scenes
│       ├── motionPresets.tsx     # Reusable easing & transition presets
│       └── components/           # LightCaptions, LightGrids, Scenes
├── Dockerfile                    # Full worker image
├── Dockerfile.dashboard          # Lightweight web dashboard image (Render)
└── render.yaml                   # Render Free deployment blueprint
```

</details>

<details>
<summary><b>⚙️ Click to expand: Environment Variables & Secrets</b></summary>

<br />

Copy `ai-media-brand/.env.example` → `ai-media-brand/.env` (never commit `.env`).

| Variable | Required? | Purpose |
| :--- | :---: | :--- |
| `DATABASE_URL` | Yes | `sqlite:///data/ai_brand.db` locally, or Supabase PostgreSQL URL in cloud |
| `GEMINI_API_KEY` | Optional | Google AI Studio free-tier key for script generation & Vision QA |
| `GITHUB_TOKEN` | Optional | Raises GitHub API limit (60 → 5,000 req/hr) & powers 1-click cloud renders from Dashboard |
| `DAILY_VIDEO_TARGET` | No | Default `5` quality-first Reels/day |
| `TTS_ENGINE` | No | Default `edge-tts` ($0 neural voices) |
| `TTS_DEFAULT_VOICE` | No | Default `en-US-AndrewMultilingualNeural` |
| `AUTO_PUBLISH_ENABLED` | Safety | Keep `false` until you verify test posts & approve auto-publishing |
| `META_ACCESS_TOKEN` | Cloud IG | Long-lived Meta Graph API token |
| `META_IG_USER_ID` | Cloud IG | Instagram Business/Creator account ID |
| `DASHBOARD_PASSWORD` | Cloud UI | Protects your Render web dashboard |
| `S3_ENDPOINT_URL` | Cloud S3 | Supabase Storage S3 / Cloudflare R2 / GCS interop endpoint |
| `S3_BUCKET` | Cloud S3 | Storage bucket name (e.g., `reels`) |
| `S3_ACCESS_KEY_ID` | Cloud S3 | S3 access key |
| `S3_SECRET_ACCESS_KEY` | Cloud S3 | S3 secret key |
| `S3_REGION` | Cloud S3 | Bucket region (e.g., `eu-central-1` or `auto`) |
| `S3_PUBLIC_BASE_URL` | Cloud S3 | Public URL prefix for uploaded MP4s |
| `NOTIFY_WEBHOOK_URL` | Optional | Discord / Slack / Telegram webhook for failure alerts |

</details>

<details>
<summary><b>✅ Click to expand: Phase-by-Phase Completion Status</b></summary>

- [x] **Phase 1:** Environment inspection, architecture & $0 cost design
- [x] **Phase 2:** Topic Discovery, Verification, Deduplication & Scoring Engine
- [x] **Phase 3:** Script, Storyboard & Claim-Verification Engine
- [x] **Phase 4:** Multi-Style Video Production, $0 `edge-tts` Audio & Automated QA
- [x] **Phase 5:** Official Meta Instagram Graph API (Approval, IST Schedule & Dry-Run Mode)
- [x] **Phase 6:** Analytics & Self-Improvement Engine (`collect-insights` + strategy ranking)
- [x] **Phase 7:** Cloud Storage Sync, Postgres Support, Docker & 24/7 GitHub Actions Workflows ([Cloud Guide](ai-media-brand/docs/CLOUD_DEPLOYMENT_GUIDE.md))
- [x] **Phase 8:** Control Dashboard UI (FastAPI + HTML5 Reel player + approvals + controls)
- [x] **Phase 9:** End-to-End Production Soak Testing & Master Editing Upgrade
- [x] **Phase 10:** Controlled Live Launch (`@pvt.__.garvit_`), 24/7 Cloud Worker & Render Dashboard

</details>

---

## 💻 Local Quickstart

> **Prerequisites:** Python `3.11+` with [`uv`](https://docs.astral.sh/uv/), Node.js `20/22+`, and `ffmpeg`.

```bash
# 1. Clone the repository
git clone https://github.com/Garvit-7-Agarwal/auto_reel_workflow.git
cd auto_reel_workflow

# 2. Configure environment variables
cp ai-media-brand/.env.example ai-media-brand/.env
# Edit ai-media-brand/.env with your GEMINI_API_KEY (and optional cloud keys)

# 3. Install Python dependencies & run the test suite
cd ai-media-brand
uv sync --extra dev
uv run playwright install chromium
uv run pytest -v

# 4. Install Remotion studio dependencies (for rendering MP4s locally)
cd ../remotion-studio
npm ci
npm run lint

# 5. Launch the local Control Dashboard
cd ../ai-media-brand
uv run ai-brand dashboard
# Open http://127.0.0.1:8000
```

---

## ☁️ 24/7 Cloud Deployment ($0/month)

For the full beginner-friendly walkthrough, see [`ai-media-brand/docs/CLOUD_DEPLOYMENT_GUIDE.md`](ai-media-brand/docs/CLOUD_DEPLOYMENT_GUIDE.md).

1. **Supabase** — Create a free project, copy the PostgreSQL `DATABASE_URL`, and create a public `reels` Storage bucket + S3 credentials.
2. **GitHub Actions Secrets** — Add `DATABASE_URL`, `GEMINI_API_KEY`, `S3_*`, `META_ACCESS_TOKEN`, `META_IG_USER_ID`, and `AUTO_PUBLISH_ENABLED` under **Settings → Secrets and variables → Actions**.
   - [`autonomous_pipeline.yml`](.github/workflows/autonomous_pipeline.yml) automatically runs 5×/day (`09:05, 12:35, 16:35, 19:35, 21:35 IST`).
   - [`publish_due.yml`](.github/workflows/publish_due.yml) automatically runs every 20 minutes to publish scheduled Reels & pull Insights.
3. **Render Dashboard** — Deploy directly from [`render.yaml`](render.yaml) (Docker Free tier using [`Dockerfile.dashboard`](Dockerfile.dashboard)) and set `DASHBOARD_PASSWORD` + optional `GITHUB_TOKEN` for 1-click cloud renders.

> [!IMPORTANT]
> **Safety First:** Keep `AUTO_PUBLISH_ENABLED=false` while testing. Approve a few Reels manually from the dashboard before flipping it to `true` for hands-free public publishing.

---

## 🛠️ CLI Command Reference

Run all commands from inside `ai-media-brand/`:

```bash
# Research & Scripts
uv run ai-brand discover            # Fetch, verify, deduplicate & score AI topics
uv run ai-brand queue               # Inspect queued/selected topics
uv run ai-brand generate-scripts    # Generate grounded scripts & claim checks
uv run ai-brand stats               # Show database counts & path

# Publishing & Analytics
uv run ai-brand approve-video <key> # Approve a QA-passed Reel
uv run ai-brand reject-video <key>  # Reject & clean up a Reel
uv run ai-brand schedule-reels      # Assign approved Reels to IST slots
uv run ai-brand list-publications   # View schedule & Instagram permalinks
uv run ai-brand publish-reel <key>  # Publish a single Reel (add --live to post)
uv run ai-brand publish-due         # Publish all due Reels & collect Insights
uv run ai-brand collect-insights    # Pull fresh Meta Graph API Insights

# Full Automation & Operations
uv run ai-brand run-cycle           # Run one end-to-end cycle (add --live to publish)
uv run ai-brand launch-check        # Verify DB, storage, Meta & safety locks
uv run ai-brand sync-styles         # Upload local design assets to cloud bucket
uv run ai-brand dashboard           # Start FastAPI control dashboard
```

---

## 🐛 Engineering War Stories

<details>
<summary><b>Click to expand: Real production bugs hit & solved while shipping this</b></summary>

<br />

| Problem | Root Cause | Fix |
| :--- | :--- | :--- |
| **External cron disabling itself twice** | `cron-job.org` aborted with `Response data too big` on oversized Render/Cloudflare HTML responses | Returned instant 21-byte `200 OK` via FastAPI `BackgroundTasks` with explicit `Content-Length`, AND added an independent zero-Node GitHub Actions workflow (`publish_due.yml`, `*/20 * * * *`) |
| **Audio QA failing (`-13.2 LUFS` / `-0.6 dBTP`)** | Mixed voiceover + BGM + SFX exceeded strict broadcast loudness & true-peak caps | Added a lossless-video final MP4 FFmpeg mastering pass (`loudnorm=I=-16.0:TP=-2.0:LRA=11`) + brickwall limiter in `renderer.py` |
| **Meta Graph API v22.0 Insights errors** | Deprecated `account_type` field & `"plays"` metric | Migrated to `id,username,name,followers_count,media_count` and `"views"` + `"ig_reels_avg_watch_time"` |
| **GitHub Actions Ubuntu 24.04 package failure** | `libasound2` renamed/removed | Switched to `libasound2t64 \|\| libasound2` + `playwright install --with-deps chromium` |
| **`FATAL: database "postgres\n" does not exist`** | Trailing newline pasted into GitHub Secret `DATABASE_URL` | Added Pydantic `@field_validator("*", mode="before")` `.strip()` in `config.py` and `db.py` |
| **Dashboard slowness & broken `<video>` 404s** | Missing dependency injection, N+1 DB queries, deleted cloud MP4 keys | Cached `Database`, reused thread-local Postgres connections, checked real S3 keys in `list_videos()`, and added visual KPI cards/bars for Analytics |

</details>

---

## 🤝 Author & Built With

Built by **Garvit Agarwal** ([@Garvit-7-Agarwal](https://github.com/Garvit-7-Agarwal)) with **Google Antigravity**.

If you find this architecture useful or inspiring, consider leaving a ⭐ on the repo!

<div align="center">

<sub>Zero paid subscriptions. Zero hardcoded secrets. 100% open workflow.</sub>

</div>
