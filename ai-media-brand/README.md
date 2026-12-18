# AI Media Brand — $0-Budget Autonomous Instagram Reels System

Modular Python + Remotion/HyperFrames/FFmpeg pipeline for discovering trending AI topics, generating verified scripts, producing 9:16 Reels, publishing via the official Meta Instagram Graph API, and optimizing from analytics.

## $0 Cost Architecture
- **Topic Discovery:** Official RSS feeds & free public APIs (Google AI, DeepMind, OpenAI, NVIDIA, Microsoft Azure, Hugging Face Daily Papers & Spaces, GitHub AI, arXiv, India PIB / India AI news).
- **AI / Script / QA Vision:** Free-tier Google AI Studio Gemini API (`GEMINI_API_KEY`).
- **Voiceover ($0):** `edge-tts` neural voices (no ElevenLabs subscription needed).
- **Video Rendering:** Remotion, HyperFrames, FFmpeg, Playwright product demos, and curated assets from `../Styles folder used in the video/`.
- **Database & Cloud ($0 path):** SQLite locally; Supabase/Neon PostgreSQL free tier + Supabase Storage / Cloudflare R2 + GitHub Actions (5×/day cron) + Render Dashboard (`https://ai-media-brand-dashboard.onrender.com`).

## Phase Status
- [x] **Phase 1:** Environment inspection, architecture & $0 cost design
- [x] **Phase 2:** Topic Discovery, Verification, Deduplication & Scoring Engine
- [x] **Phase 3:** Script, Storyboard & Claim-Verification Engine
- [x] **Phase 4:** Multi-Style Video Production, $0 `edge-tts` Audio & Automated QA
- [x] **Phase 5:** Official Meta Instagram Graph API (Approval, IST Schedule & Dry-Run Mode)
- [x] **Phase 6:** Analytics & Self-Improvement Engine (`collect-insights` + strategy ranking)
- [x] **Phase 7:** Cloud Storage Sync, Postgres Support, Docker & 24/7 GitHub Actions Workflows ([Cloud Guide](docs/CLOUD_DEPLOYMENT_GUIDE.md))
- [x] **Phase 8:** Control Dashboard UI (`FastAPI` + HTML5 Reel player + approvals + controls)
- [x] **Phase 9:** End-to-End Production Soak Testing & Master Editing Upgrade
- [x] **Phase 10:** Controlled Live Launch (`@pvt.__.garvit_`), 24/7 Cloud Worker & Render Dashboard

---

## How the 24/7 Cloud System Works (Beginner Guide)

Your system has **3 connected cloud parts** working together automatically even when your Mac is turned off:

1. **GitHub Actions (Worker — runs 5 times/day automatically):**
   - Cron schedule: `08:30, 12:00, 16:00, 19:00, 21:00 IST`.
   - Fetches trending AI news → writes grounded scripts → renders `1080×1920` 60fps MP4 Reels → runs Technical + Vision Retention QA → uploads good MP4s to Supabase Storage → removes old failed/48h+ published MP4s automatically.
2. **Supabase (Shared Memory & Storage):**
   - **PostgreSQL** stores all topics, scripts, QA scores, schedules, and analytics so both GitHub Actions and Render see the same live state.
   - **Storage (`reels` bucket)** holds your `Styles` assets (`styles/`) + rendered MP4 files (`reels/`).
3. **Render Website (`Control Dashboard`):**
   - Your phone/laptop remote control (`https://ai-media-brand-dashboard.onrender.com`). Note: Render Free tier may take ~20 seconds to wake up if nobody opened it for 15+ minutes.

### What Each Dashboard Tab Does
- **Overview & Controls:** Set daily video target (`5`), pause/resume automation, toggle Auto-Publishing, or manually run `1. Discover Topics`, `2. Generate Next Script`, and `3. Schedule Approved Reels`.
- **Topics Queue:** Inspect discovered AI news/papers/repos and their quality scores.
- **Scripts & Editor:** Read or tweak any video title, hook, narration, Instagram caption, and hashtags before rendering.
- **Reels & Approvals:** Watch rendered 9:16 MP4 previews right in the browser, check QA results, and click **Approve** or **Reject**.
- **Schedule & Publishing:** See IST posting time slots, published Instagram permalinks, and dry-run status.
- **Analytics:** Tracks Instagram Insights (`views`, `reach`, `likes`, `comments`, `shares`, `saved`, `ig_reels_avg_watch_time`) collected from published Reels.
- **Logs:** Live activity log from both your Dashboard clicks and GitHub Actions cloud runs.

### Daily Workflow (Safe Approval Mode)
While **`Enable Auto-Publishing`** is **unchecked** (`AUTO_PUBLISH_ENABLED=false`), nothing posts publicly without you:
1. GitHub Actions automatically fills **Reels & Approvals** with QA-passed videos each day.
2. Open your Render Dashboard → watch the preview → click **Approve** on the ones you like (or **Reject** bad ones).
3. When you are ready for hands-free posting after reviewing a few cycles, set `AUTO_PUBLISH_ENABLED=true` in GitHub Secrets + check **Enable Auto-Publishing** in Dashboard → **Save Settings**!

---

## Local CLI Commands
```bash
cd ai-media-brand
uv sync --extra dev
uv run pytest -v                  # Run unit test suite
uv run ai-brand launch-check      # Check DB, cloud storage, Meta & safety lock status
uv run ai-brand collect-insights  # Pull live Instagram Insights for published Reels
uv run ai-brand dashboard         # Run local Dashboard at http://127.0.0.1:8000
uv run ai-brand run-cycle         # Run one full autonomous cycle safely
```
