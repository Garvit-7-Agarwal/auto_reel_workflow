<div align="center">

# ⚡ IT Placement AI — Autonomous 3D & Reels Interview Platform

### A **$0/month**, 24/7 cloud-native platform that discovers IT placement & technical interview questions across 6 CS categories, prioritizes topics dynamically from real Instagram Insights, writes bilingual Hinglish/English scripts, renders **Remotion** + **3D Three.js** Reels, publishes automatically to Instagram, and continuously adapts its content strategy.

[![CI Tests](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/ci.yml/badge.svg)](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/ci.yml)
[![Autonomous Pipeline](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/autonomous_pipeline.yml/badge.svg)](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/autonomous_pipeline.yml)
[![Publish Due Reels](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/publish_due.yml/badge.svg)](https://github.com/Garvit-7-Agarwal/auto_reel_workflow/actions/workflows/publish_due.yml)
![Cost](https://img.shields.io/badge/Monthly_Cost-%240%2Fmo-10b981?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![Remotion](https://img.shields.io/badge/Remotion-4.0.550-0b84f3?style=flat-square&logo=react&logoColor=white)
![Three.js](https://img.shields.io/badge/Three.js-3D_WebGL-000000?style=flat-square&logo=threedotjs&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-Postgres_%2B_Storage-3ecf8e?style=flat-square&logo=supabase&logoColor=white)
![Meta Graph API](https://img.shields.io/badge/Meta_Graph_API-v22.0-0668e1?style=flat-square&logo=meta&logoColor=white)

<br />

[**Live Dark-Mode Dashboard**](https://ai-media-brand-dashboard.onrender.com) ·
[**Architecture**](#-architecture) ·
[**6 Interview Categories**](#-6-it-placement-categories) ·
[**Dual Video Engines**](#-dual-video-engines) ·
[**Live Reels**](#-live-published-reels) ·
[**Quickstart**](#-local-quickstart) ·
[**CLI & 3D Bridge**](#-cli--3d-publishing-bridge) ·
[**War Stories**](#-engineering-war-stories)

</div>

---

> [!NOTE]
> Originally built as an autonomous AI news pipeline right after 3rd-semester end-sem exams using **Google Antigravity**, then fully transformed into a **24/7 AI-Powered IT Placement Interview Content Platform** with a **Premium Dark Mode Dashboard**, **AI Strategy Center**, **Content Calendar**, **dual video engines** (cloud Remotion + local 3D Three.js), and **triple-redundant scheduling** at **$0/month**.

---

## ✨ Key Stats at a Glance

| Metric | Value |
| :--- | :--- |
| **Monthly Cloud Cost** | **$0/month** (free tiers only) |
| **Content Focus** | **6 IT Placement & CS Interview Categories** (evergreen + trending) |
| **Cloud Dashboard** | **Premium Dark Mode UI** · **9 Tabs** including **AI Strategy Center** & **Content Calendar** |
| **Video Engines** | **Dual:** Cloud **Remotion `AutopilotReel`** (15 semantic scenes) + Local **3D Three.js** (`~25–30 ms/frame` on Apple M4) |
| **Output Spec** | `1080 × 1920` (9:16) · H.264 / AAC `48 kHz` MP4 · **`-14` to `-16 LUFS`** mastered audio |
| **Voiceover & Captions** | Free neural TTS (`edge-tts`) with **Hinglish TTS pronunciation fixes** + **bilingual Hinglish/English captions** |
| **Daily Pipeline Cadence** | **5× / day** (`09:05, 12:35, 16:35, 19:35, 21:35 IST`) |
| **Scheduling Reliability** | **Triple-redundant:** Built-in 5-min Render daemon + **UptimeRobot** `5m` keep-alive + GitHub Actions `*/15` cron |
| **Automated Test Suite** | **23 passing pytest tests** (covering research, placement bank, scripts, video QA, publishing & dashboard) |
| **Live Production Output** | **25+ published Instagram Reels** tracked in Meta Insights |

---

## 🎯 6 IT Placement Categories

The platform discovers, verifies, scores, and balances content exclusively across **6 software-engineering placement categories** — clearly tagging verified company interview experiences vs. general interview preparation (`evidence_type`) so it **never fabricates** company-specific questions:

| Category Key | Display Name | Topics Covered |
| :--- | :--- | :--- |
| `dsa_coding` | **DSA & Coding** | Arrays, Strings, Trees, Graphs, Dynamic Programming, Binary Search, HashMaps, Sorting |
| `system_design` | **System Design** | HLD, LLD, Load Balancing, Consistent Hashing, Sharding, Caching, Distributed Systems |
| `ai_ml` | **AI & Machine Learning** | ML, Deep Learning, LLMs, RAG, Vector DBs, AI Agents, Prompt Engineering |
| `software_dev` | **Software Development** | Java, Python, C++, JS, REST APIs, Databases, Git Rebase vs Merge, Backend/Frontend |
| `cs_fundamentals` | **CS Fundamentals** | DBMS, B-Tree Indexing, OS, Computer Networks, OOPs, Computer Architecture |
| `placement_prep` | **Placement Preparation** | Frequently asked interview questions, verified experiences, technical patterns & HR |

All 6 categories are **exempt from the 14-day breaking-news staleness check**, so timeless classics like `donnemartin/system-design-primer` and `CyC2018/CS-Notes` publish cleanly without being blocked as "outdated news."

---

## 🏗️ Architecture

```mermaid
flowchart LR
    subgraph DISCOVER["1. Discover & Strategize"]
        SRC["Placement Concept Bank\n+ GitHub / HN / Verified Sources"] --> RES["Research Engine\nDeduplicate · Tag Evidence · Score"]
        STR["AI Strategy Center\nCategory Weights · Insights Feedback"] --> RES
    end

    subgraph CREATE["2. Dual Video Engines"]
        direction TB
        subgraph CLOUD_ENG["Cloud: Remotion (GitHub Actions · 5×/day)"]
            G["Gemini Free Tier\n100+ Word Bilingual Script"] --> V1["edge-tts + Hinglish Fixer\n(e.g. use → यूज़)"]
            V1 --> M1["AutopilotReel (15 Semantic Scenes)\nWord-Triggered Animations · Dual Captions"]
            M1 --> QA["FFmpeg Loudnorm + Dual QA\n(Technical + Vision Check)"]
        end
        subgraph LOCAL_ENG["Hero 3D: Three.js (Local Apple M4 GPU)"]
            V2["edge-tts + Word Timings\n(words.json)"] --> M2["Three.js WebGL Studio\n1080×1920 @ 30fps (~25ms/frame)"]
            M2 --> BR["scripts/publish_3d_reel.py\nUpload & Publish/Schedule Bridge"]
        end
    end

    subgraph STATE["3. Shared Cloud State ($0)"]
        DB[("Supabase PostgreSQL\nTopics · Scripts · Strategy · Schedule · Insights")]
        S3[("Supabase Storage\nreels/ · styles/ (Auto-cleanup)")]
    end

    subgraph PUBLISH["4. Triple-Redundant Publishing"]
        D["Render 5-min Daemon\n(kept awake by UptimeRobot /api/health)"] --> IG["Meta Instagram Graph API\nOfficial Reels Publishing"]
        P["publish_due.yml\nGitHub Actions (*/15 min)"] --> IG
        IG --> IN["Insights Collector\nViews · Reach · Watch Time · Saves"]
        IN --> DB
    end

    subgraph UI_BOX["5. Premium Dark Mode Dashboard (Render)"]
        UI["FastAPI Dark-Mode SaaS UI\n9 Tabs · Strategy Center · Calendar · Player"] <--> DB
        UI -->|"workflow_dispatch"| CLOUD_ENG
    end

    RES <--> DB
    QA --> S3
    QA --> DB
    BR --> S3
    BR --> DB
    S3 --> D
    S3 --> P
    DB <--> D
    DB <--> P
```

---

## 🎬 Dual Video Engines

### 1. Cloud Engine — `AutopilotReel` (Remotion · Automated 24/7)
- **Dark-obsidian technical aesthetic** with glowing mint/cyan/amber accents and minimal HUD.
- **15 unique, sentence-matched animated scenes** with strict sequential non-overlapping handoff (`[start, hardEnd)`).
- **Live word-triggered progression** — passes exact `words[]` timestamps into each scene so visuals animate directly with what the speaker is saying.
- **Bilingual captions** — prominent **Hinglish** line with complete **English translation** directly beneath inside the mobile safe zone.
- **Hinglish TTS pronunciation preprocessor** (`_fix_hinglish_tts_pronunciation()` in `autopilot_adapter.py`) fixes English-in-Hindi collisions (e.g., `use → यूज़`) and tech acronyms.
- **Minimum length enforcement** — prompts enforce `100+` word scripts for crisp 40–60s educational Reels.

### 2. Hero Engine — `realistic-3d-explainers` (Three.js · Apple M4 Metal GPU)
- Self-contained Three.js WebGL studio scenes driven purely by exact voiceover timestamps (`build/words.json`).
- Renders full `1080 × 1920 @ 30fps` on Apple M4 Metal GPU in **~25–30 ms/frame** (a full 53-second 3D explainer renders in under **1 minute**).
- Sidechain-ducked background music bed mastered with `ffmpeg loudnorm` (`-14 LUFS`, `-1.5 dBTP`).
- One-command upload & live publish/schedule bridge via [`ai-media-brand/scripts/publish_3d_reel.py`](ai-media-brand/scripts/publish_3d_reel.py).

---

## 🌟 Live Published Reels

Published to **`@theaitoday`** via the official Meta Instagram Graph API:

| Engine | Reel | Category | Link |
| :--- | :--- | :--- | :--- |
| 🧊 **3D Three.js** | **Java OOPs: Method Overloading vs Overriding** | `software_dev` | [Watch on Instagram ↗](https://www.instagram.com/reel/DhS9P5ZhuPa/) |
| 🧊 **3D Three.js** | **Two Sum: O(N²) → O(N) HashMap** | `dsa_coding` | [Watch on Instagram ↗](https://www.instagram.com/reel/DhShfzhgm-h/) |
| 🧊 **3D Three.js** | **Binary Search & The Classic Overflow Bug** | `dsa_coding` | [Watch on Instagram ↗](https://www.instagram.com/reel/DhRzNl-Ajf8/) |
| 🧊 **3D Three.js** | **How B-Tree Indexing Scans 500M Rows in 4 Reads** | `cs_fundamentals` | [Watch on Instagram ↗](https://www.instagram.com/reel/DhQjv72ROgn/) |
| ⚡ **AutopilotReel v3** | **Consistent Hashing (EP 01)** | `system_design` | [Watch on Instagram ↗](https://www.instagram.com/reel/DhPmhg4u6mh/) |
| 🎥 **Remotion** | **tokenizers v1.0.0** | `ai_ml` | [Watch on Instagram ↗](https://www.instagram.com/reel/DhNJWOxMuwO/) |
| 🎥 **Remotion** | **A²-JEPA: Teaching AI Consequences** | `ai_ml` | [Watch on Instagram ↗](https://www.instagram.com/reel/DhNJRrjBTf_/) |
| 🎥 **Remotion** | **Diffusers.js** | `software_dev` | [Watch on Instagram ↗](https://www.instagram.com/reel/DhFgNPJNail/) |

---

## 🖥️ Premium Dark Mode Dashboard (9 Tabs)

Hosted on Render Free at [**ai-media-brand-dashboard.onrender.com**](https://ai-media-brand-dashboard.onrender.com) (password-protected):

1. **Overview** — Total generated/published/scheduled Reels, live views & engagement KPIs, best-performing category, and automation pause/resume controls.
2. **AI Strategy Center** — Real category-wise performance table, recommended weekly share allocation, AI priority reasoning, next recommended topics, and **manual priority sliders** (`POST /api/strategy/priorities`).
3. **Content Calendar** — Unified schedule view showing generated, approved, scheduled, published, and failed Reels with IST slots (`GET /api/calendar`).
4. **Topics Queue** — Verified IT placement topics exclusively across the 6 categories with score breakdown and honest `evidence_type` badges.
5. **Scripts** — Bilingual script viewer/editor, claim check status, and 1-click cloud render trigger.
6. **Reels & Approvals** — HTML5 vertical video preview player, QA report inspection, Approve / Reject actions.
7. **Schedule** — IST slot assignment, instant Publish Now, and dry-run verification.
8. **Analytics** — Category comparison bars, avg watch time, likes/shares/saves, and per-Reel Insights snapshots.
9. **Logs** — Real-time structured pipeline & scheduler logs from Supabase PostgreSQL.

---

## 💸 The $0/month Tech Stack

| Layer | Technology | Why It Costs $0 |
| :--- | :--- | :--- |
| **Research & Placement Bank** | `placement_bank.py` + GitHub / HN / Verified sources | Free public APIs & curated bank |
| **LLM & Vision QA** | Google AI Studio (`google-genai`) | Gemini API Free Tier |
| **Voiceover** | `edge-tts` + Hinglish pronunciation fixer | Free Microsoft neural voices |
| **Cloud Video Engine** | Remotion `4.0.550` (`AutopilotReel`) + Playwright + FFmpeg | Open-source on GitHub runners |
| **Hero 3D Engine** | Three.js WebGL + Puppeteer Metal GPU + FFmpeg | Runs locally on Apple M4 GPU |
| **Scheduling & Keep-Alive** | GitHub Actions (`*/15`) + Render 5-min daemon + UptimeRobot `5m` | Free tiers combined |
| **Database & Storage** | Supabase PostgreSQL (`psycopg`) + S3 Storage (`boto3`) | Free tier + auto-cleanup of old MP4s |
| **Dashboard** | FastAPI Dark Mode UI on Render Free Docker | Free web service tier |
| **Publishing & Insights** | Meta Instagram Graph API v22.0 | Official free developer API |

---

## 📚 Interactive Deep Dives

<details>
<summary><b>📂 Click to expand: Repository Structure</b></summary>

```text
auto_reel_workflow/
├── .github/workflows/
│   ├── autonomous_pipeline.yml   # 5×/day cloud render cycle + manual topic_key dispatch
│   ├── publish_due.yml           # Lightweight 15-min auto-publisher & Insights collector
│   └── ci.yml                    # Automated pytest suite on push / PR
├── ai-media-brand/
│   ├── assets/autopilot/         # Background music bed & SFX WAVs for cloud renders
│   ├── docs/CLOUD_DEPLOYMENT_GUIDE.md
│   ├── scripts/
│   │   └── publish_3d_reel.py    # Upload & publish/schedule local 3D Three.js MP4s
│   ├── src/ai_brand/
│   │   ├── research/             # placement_bank.py, sources.py, verifier.py, scorer.py, pipeline.py
│   │   ├── scripts/              # source_reader.py, generator.py, validator.py, pipeline.py
│   │   ├── video/                # autopilot_adapter.py (15 scenes + Hinglish TTS fix),
│   │   │                         # style_planner.py, audio_engine.py, renderer.py, qa_inspector.py
│   │   ├── publishing/           # meta_client.py, scheduler.py, pipeline.py (auto-defer + evergreen gate)
│   │   ├── analytics/            # insights_client.py, optimizer.py (AI Strategy Center)
│   │   ├── cloud/                # storage.py (Supabase S3/R2 sync + cleanup)
│   │   ├── dashboard/            # app.py (5-min daemon scheduler + API) + Dark Mode UI (9 tabs)
│   │   ├── cli.py                # `ai-brand` CLI entrypoint
│   │   ├── config.py             # Pydantic settings with secret trimming
│   │   ├── db.py                 # Dual SQLite / Supabase PostgreSQL layer
│   │   ├── models.py             # Shared data schemas (6 placement categories + evidence_type)
│   │   └── orchestrator.py       # End-to-end autonomous cycle controller
│   ├── tests/                    # 23 pytest unit & integration tests
│   ├── pyproject.toml
│   └── .env.example
├── remotion-studio/
│   └── src/
│       ├── AutopilotReel.tsx     # Dark-obsidian 15-scene bilingual composition
│       ├── DynamicBrandReel.tsx  # Legacy multi-style vertical composition
│       └── ...                   # InteractiveScenes, motionPresets, captions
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
| `GITHUB_TOKEN` | Optional | Raises GitHub API limit & powers 1-click cloud renders from Dashboard |
| `REEL_ENGINE` | No | `autopilot` (default dark-obsidian Remotion engine) |
| `DAILY_VIDEO_TARGET` | No | Default `3` quality-first Reels/day (`17:00`, `18:00`, `20:00` IST) |
| `TTS_ENGINE` | No | Default `edge-tts` ($0 neural voices) |
| `TTS_DEFAULT_VOICE` | No | Default `en-US-AndrewMultilingualNeural` / `hi-IN-MadhurNeural` |
| `AUTO_PUBLISH_ENABLED` | Safety | Keep `false` while testing; set `true` for hands-free publishing |
| `META_ACCESS_TOKEN` | Cloud IG | Long-lived Meta Graph API token |
| `META_IG_USER_ID` | Cloud IG | Instagram Business/Creator account ID |
| `DASHBOARD_PASSWORD` | Cloud UI | Protects your Render web dashboard |
| `S3_ENDPOINT_URL` | Cloud S3 | Supabase Storage S3 / Cloudflare R2 interop endpoint |
| `S3_BUCKET` | Cloud S3 | Storage bucket name (e.g., `reels`) |
| `S3_ACCESS_KEY_ID` | Cloud S3 | S3 access key |
| `S3_SECRET_ACCESS_KEY` | Cloud S3 | S3 secret key |
| `S3_REGION` | Cloud S3 | Bucket region (e.g., `eu-central-1` or `auto`) |
| `S3_PUBLIC_BASE_URL` | Cloud S3 | Public URL prefix for uploaded MP4s |
| `NOTIFY_WEBHOOK_URL` | Optional | Discord / Slack / Telegram webhook for failure alerts |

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

# 3. Install Python dependencies & run all 23 tests
cd ai-media-brand
uv sync --extra dev
uv run playwright install chromium
uv run pytest -v

# 4. Install Remotion studio dependencies
cd ../remotion-studio
npm ci && npm run lint

# 5. Launch the Dark Mode Control Dashboard
cd ../ai-media-brand
uv run ai-brand dashboard
# Open http://127.0.0.1:8000
```

---

## 🛠️ CLI & 3D Publishing Bridge

Run all commands from inside `ai-media-brand/`:

```bash
# Research, Scripts & Strategy
uv run ai-brand discover             # Fetch, verify, tag & score IT placement topics
uv run ai-brand queue                # Inspect queued/selected topics
uv run ai-brand generate-scripts     # Generate 100+ word bilingual scripts & claim checks
uv run ai-brand stats                # Show database counts & path

# Publishing & Analytics
uv run ai-brand approve-video <key>  # Approve a QA-passed Reel
uv run ai-brand schedule-reels       # Assign approved Reels to IST slots
uv run ai-brand publish-reel <key>   # Publish a single Reel (add --live to post)
uv run ai-brand publish-due          # Publish all due Reels (auto-defers on daily cap)
uv run ai-brand collect-insights     # Pull fresh Meta Graph API Insights

# Local 3D Three.js Explainer Bridge
uv run python scripts/publish_3d_reel.py \
  --mp4 ../two_sum_3d/final.mp4 \
  --slug two-sum-hashmap-3d \
  --title "Two Sum: O(N²) → O(N) HashMap Explained in 3D" \
  --category dsa_coding \
  --caption "Your viral caption here..." \
  --hashtags "#twosum #leetcode #dsa #codinginterview" \
  --live   # omit --live to schedule in the next available IST slot

# Operations
uv run ai-brand run-cycle            # Run one full autonomous cycle (add --live to publish)
uv run ai-brand launch-check         # Verify DB, storage, Meta & safety locks
uv run ai-brand dashboard            # Start FastAPI Dark Mode dashboard
```

---

## 🐛 Engineering War Stories

<details>
<summary><b>Click to expand: Real production bugs hit & solved while shipping this</b></summary>

<br />

| Problem | Root Cause | Fix |
| :--- | :--- | :--- |
| **Evergreen DSA/System Design Reels blocked as "outdated news"** | Legacy 14-day breaking-news staleness gate blocked timeless GitHub repos like `system-design-primer` (`99.4d old`) and `CS-Notes` (`25.6d old`) | Exempted all 6 evergreen IT Placement categories from Gate 3 in `pipeline.py` (`6501563`) |
| **Infinite 5-min scheduler retry spam (`70+` ERROR logs)** | Render's 5-min daemon retried Reels that hit the daily IST cap (`5/5`) or had no video row (`708876349c232a6c745c`) forever | Added automatic next-day slot deferral on daily cap (`INFO` log) and terminal `FAILED` marking on missing videos/legacy stale news (`783574b`) |
| **GitHub Actions free cron dropping ticks (missed slots)** | Free runner `schedule:` queues can stall for hours | Added a built-in 5-min daemon scheduler inside Render (`ig-due-scheduler`), tightened `publish_due.yml` to `*/15 * * * *`, and kept Render awake with **UptimeRobot** pinging `/api/health` every 5 min (`e4bd257`) |
| **Hinglish TTS mispronouncing English words (`"use"` → `"उसे"`)** | Hindi neural voice read English verbs/acronyms using Devanagari phonetics | Added `_fix_hinglish_tts_pronunciation()` TTS-only preprocessor (`use → यूज़`, acronyms, etc.) in `autopilot_adapter.py` (`7746c59`) |
| **Blank dark outro / overlapping chips on variable-length Reels** | `AutopilotReel` hardcoded chunk ID `"c21"` and overlapped scene layers | Switched to dynamic `lastChunkId` + strict sequential `[start, hardEnd)` handoff across **15 unique semantic scenes** (`82cca96`, `2416300`) |
| **External cron disabling itself (`Response data too big`)** | `cron-job.org` aborted on oversized HTML responses | Returned instant tiny JSON responses & moved to Render daemon + UptimeRobot `/api/health` + GitHub Actions |
| **Audio QA failing (`-13.2 LUFS` / `-0.6 dBTP`)** | Mixed voiceover + BGM + SFX exceeded broadcast loudness limits | Added lossless-video FFmpeg `loudnorm` mastering pass + brickwall limiter |
| **`FATAL: database "postgres\n" does not exist`** | Trailing newline pasted into GitHub Secret `DATABASE_URL` | Added Pydantic `.strip()` validation across `config.py` and `db.py` |

</details>

---

## 🤝 Author & Built With

Built by **Garvit Agarwal** ([@Garvit-7-Agarwal](https://github.com/Garvit-7-Agarwal)) with **Google Antigravity**.

If you find this architecture useful or inspiring, consider leaving a ⭐ on the repo!

<div align="center">

<sub>Zero paid subscriptions. Zero hardcoded secrets. 100% open workflow.</sub>

</div>
