# AI Media Brand — $0-Budget Autonomous Instagram Reels System

Modular Python + Remotion/HyperFrames/FFmpeg pipeline for discovering trending AI topics, generating verified scripts, producing 9:16 Reels, publishing via the official Meta Instagram Graph API, and optimizing from analytics.

## $0 Cost Architecture
- **Topic Discovery:** Official RSS feeds & free public APIs (Google AI, DeepMind, OpenAI, NVIDIA, Microsoft Azure, Hugging Face Daily Papers & Spaces, GitHub AI, arXiv, India PIB / India AI news).
- **AI / Script / QA Vision:** Free-tier Google AI Studio Gemini API (`GEMINI_API_KEY`).
- **Voiceover ($0):** `edge-tts` neural voices (no ElevenLabs subscription needed).
- **Video Rendering:** Remotion, HyperFrames, FFmpeg, Playwright product demos, and curated assets from `../Styles folder used in the video/`.
- **Database & Cloud ($0 path):** SQLite locally; Neon/Supabase Postgres free tier + GitHub Actions / Render / Cloudflare R2 free tiers when moving to 24/7 cloud execution.

## Current Phase Status
- [x] **Phase 1:** Environment inspection, architecture & $0 cost design
- [x] **Phase 2:** Topic Discovery, Verification, Deduplication & Scoring Engine
- [x] **Phase 3:** Script, Storyboard & Claim-Verification Engine
- [x] **Phase 4:** Multi-Style Video Production, $0 `edge-tts` Audio & Automated QA
- [x] **Phase 5:** Official Meta Instagram Graph API (Approval, IST Schedule & Dry-Run Mode)
- [x] **Phase 6:** Analytics & Self-Improvement Engine (`collect-insights` + strategy ranking)
- [x] **Phase 7:** Cloud Storage Sync, Postgres Support, Docker & 24/7 GitHub Actions Workflows ([Cloud Guide](docs/CLOUD_DEPLOYMENT_GUIDE.md))
- [x] **Phase 8:** Control Dashboard UI (`FastAPI` + HTML5 Reel player + approvals + controls)
- [ ] **Phase 9–10:** End-to-End Production Soak Testing & Controlled Launch

## Quick Start (Phase 2–8)
```bash
cd ai-media-brand
uv sync --extra dev
uv run pytest
uv run ai-brand dashboard       # Open http://127.0.0.1:8000 in your browser
uv run ai-brand run-cycle       # Run one full autonomous cycle safely
```
