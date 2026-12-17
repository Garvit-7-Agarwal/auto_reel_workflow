# Beginner-Friendly 24/7 Cloud Deployment Guide ($0 Budget Architecture)

This guide explains how to run your AI Media Brand **24/7 even when your Mac is switched off**, without paying for expensive cloud servers or voice APIs.

---

## Architecture Summary ($0/Month Path)

| Component | Free Service | Purpose |
| :--- | :--- | :--- |
| **Database** | **Neon** or **Supabase** (Free PostgreSQL) | Stores topics, scripts, QA results, controls, logs & analytics |
| **Object Storage** | **Cloudflare R2** (10 GB free, $0 egress) or **Supabase Storage** | Stores your `Styles folder used in the video/` assets + rendered `.mp4` public URLs for Meta API |
| **24/7 Worker & Cron** | **GitHub Actions** (`.github/workflows/autonomous_pipeline.yml`) | Runs topic discovery, script generation, Remotion rendering, QA & scheduling on a cron schedule |
| **Dashboard Web UI** | **Render Free Web Service** (via root `Dockerfile`) | Lets you preview Reels, edit scripts, pause/resume, and approve videos from any browser or phone |
| **Voiceover & AI** | `edge-tts` ($0) + Gemini API Free Tier ($0) | Natural English/Indian-English narration & grounded scripts |

---

## Step 1: Create a Free Cloud PostgreSQL Database
1. Sign up free at **Neon** (`neon.tech`) or **Supabase** (`supabase.com`).
2. Create a new project and copy the PostgreSQL connection string:
   `postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require`
3. Save this as `DATABASE_URL` in your cloud secrets (never commit it to Git).

---

## Step 2: Sync Your Local `Styles` Folder to Cloud Storage
Your `Styles folder used in the video/` is currently only on your Mac. To let cloud workers access B-rolls, sound effects, and stills when your Mac is off:

1. Create a free bucket in **Cloudflare R2** (enable Public Development URL or custom domain so Meta Graph API can download rendered `.mp4` files over `https://`).
2. Put your bucket credentials in `ai-media-brand/.env`:
   ```env
   S3_ENDPOINT_URL=https://<ACCOUNT_ID>.r2.cloudflarestorage.com
   S3_BUCKET=ai-media-brand-assets
   S3_ACCESS_KEY_ID=...
   S3_SECRET_ACCESS_KEY=...
   S3_REGION=auto
   S3_PUBLIC_BASE_URL=https://pub-xxxx.r2.dev
   ```
3. Run the one-time upload from your Mac:
   ```bash
   cd ai-media-brand
   uv run ai-brand sync-styles
   ```
   This preserves the exact subfolder structure (`styles/9x16_vertical/`, `styles/B rolls/`, `styles/sound_effects/`, `styles/_design_recipes.json`).

---

## Step 3: Enable 24/7 Scheduled Runs (Mac Switched Off)
1. Push your workspace (`ai-media-brand/`, `remotion-studio/`, `Dockerfile`, `.github/`) to a **private or public GitHub repository** (make sure `.env` and `data/` are excluded by `.gitignore`).
2. In GitHub **Settings → Secrets and variables → Actions**, add:
   - `DATABASE_URL`
   - `GEMINI_API_KEY`
   - `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_REGION`, `S3_PUBLIC_BASE_URL`
   - Optional: `NOTIFY_WEBHOOK_URL` (Discord/Slack webhook for mobile alerts)
   - Later (Phase 10): `META_ACCESS_TOKEN`, `META_IG_USER_ID`, `AUTO_PUBLISH_ENABLED=false` (keep `false` until you finish approval tests!).
3. Test manually via **Actions → 24/7 Autonomous AI Media Brand Cycle → Run workflow**.

---

## Step 4: Host the Control Dashboard (Optional Cloud UI)
1. On **Render** (`render.com`), create a **New Web Service** connected to your repo using the root **`Dockerfile`** (Free tier).
2. Set environment variables:
   - `DATABASE_URL` (same Postgres URL!)
   - `DASHBOARD_PASSWORD` (required before opening to the public internet!)
   - `GEMINI_API_KEY` and `S3_*` variables.
3. Open your Render URL on your phone or laptop anytime—your Mac can stay completely off.

---

## Alternative: Google Cloud Run + GCS (Always-Free Option)
If you prefer Google Cloud Platform (requires billing account + budget alerts set to $1/$5):
1. Build and deploy the root `Dockerfile` to **Cloud Run** (`--min-instances=0`, `--memory=2Gi`).
2. Upload `Styles folder used in the video/` to a **Cloud Storage** bucket.
3. Create **Cloud Scheduler** jobs calling a worker Cloud Run Job executing `ai-brand run-cycle`.
