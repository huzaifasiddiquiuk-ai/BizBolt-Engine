# 🎬 BizBolt Engine — Zero-Touch AI YouTube Shorts Automation

> From zero to a published YouTube Short — fully automated.
> No manual scripting, no editing, no uploading. Just results.

BizBolt is a production-grade, end-to-end automation pipeline that 
independently finds viral topics, writes scripts using psychological 
frameworks, generates AI visuals, records voiceovers, edits the 
video, and publishes to YouTube — all without human involvement.

Built on N8N + GitHub Actions + Python. Total cost: ₹0/month.

---

## 🧠 How It Actually Works

BizBolt runs as a chain of 5 intelligent N8N workflows 
feeding into a 3-script GitHub Actions pipeline.

### Stage 1 — Topic Intelligence (N8N)
A schedule or Telegram trigger fires the main orchestrator workflow.

**AI Agent #1 — Topic Hunter**
- Searches the live internet via Tavily
- Hunts for the most viral, emotionally gripping topic in 
  educational, dark psychology, science, or behavioral fields
- Has persistent memory — never repeats a topic
- Strictly forbidden from using training data; must search live

**AI Agent #2 — Research Deepener**
- Takes the topic and crafts the optimal search query
- Runs targeted Tavily searches to gather surprising, non-generic facts
- Outputs structured research: hook angle, build-up facts, climax, insight

### Stage 2 — Hook Creation (N8N: Intro Workflow)
**AI Agent #3 — BizBolt Elite Scriptwriter**
- Runs 3 more targeted Tavily searches on the topic
- Writes a 5–6 second psychological hook script
- Uses proven viral frameworks: shock value, curiosity gap, 
  pattern interrupt

**AI Agent #4 — Hook Visualizer**
- Reads the hook line
- Creates hyper-realistic cinematic image prompts for 5–6 scenes
- Decides image count autonomously based on hook complexity

→ Images generated via HuggingFace FLUX model  
→ Intro voiceover created via Edge TTS  
→ Hook images, audio, script uploaded to Google Drive

### Stage 3 — Main Script + Visuals (N8N: Main Workflow)
**AI Agent #5 — Master Script Architect**
- Receives the hook + research data
- Continues the script from exactly where the hook ended
- Applies viral retention framework: shock → build-up → climax → insight
- Writes fast-paced, high-retention dialogue

**AI Agent #6 — Visual Engine**
- Reads the full script
- Detects music category (motivation / energetic / suspense / 
  emotional / dark / calm)
- Creates cinematic image prompts for each scene

**AI Agent #7 — SEO Specialist**
- Searches YouTube trending data via Tavily
- Generates optimized title, description, and tags
- Ensures algorithm-friendly metadata with high CTR potential

→ Main audio, images, script, category, metadata uploaded to Drive

### Stage 4 — Video Production (GitHub Actions + Python)
Once all Drive assets are ready, N8N fires a POST request to the 
GitHub API triggering a `repository_dispatch` event.

GitHub Actions runs three Python scripts in sequence:

| Script | What it does |
|---|---|
| `intro_video.py` | Builds the hook segment with images + voiceover |
| `main_video.py` | Builds the main content segment |
| `combine.py` | Combines both, adds subtitles + music, uploads to YouTube |

**combine.py does:**
- Converts both segments to 9:16 vertical (1080×1920)
- Transcribes audio via Whisper (medium model) with word-level timestamps
- Generates ASS subtitles with karaoke-style word highlighting
- Burns subtitles into video
- Concatenates intro + main segments
- Mixes background music (randomly selected from mood folder, 10% volume)
- Uploads final video to YouTube via Data API (resumable chunked upload)
- Cleans all Drive folders after successful upload
- Drops trigger file in `check/` folder for N8N cleanup workflow

### Stage 5 — Cleanup (N8N: Delete Workflow)
Google Drive Trigger watches the `check/` folder.
When a trigger file appears, N8N runs the cleanup workflow 
to verify Drive is clean and ready for the next run.

---

## 🔐 GitHub Secrets Required

Settings → Secrets and Variables → Actions → New repository secret

| Secret | What it contains |
|---|---|
| `DRIVE_CREDENTIALS` | Google OAuth2 credentials JSON (from Google Cloud Console) |
| `YOUTUBE_TOKEN` | YouTube OAuth2 token JSON (with refresh_token) |
| `MAIN_FOLDER_ID` | Google Drive folder ID of your `Ai Videos` folder |
| `N8N_CLEANUP_WEBHOOK` | Your N8N webhook URL for post-upload notifications |

---

## 📁 Google Drive Folder Structure

Create this exactly inside your `Ai Videos` folder:

Ai Videos/                    ← MAIN_FOLDER_ID points here
├── input/                    ← Hook images dropped here by N8N
├── script/
│   ├── intro_script.txt      ← Hook voiceover script
│   └── main_script.txt       ← Full video script
├── images/                   ← All AI-generated scene images
├── audio/                    ← TTS voiceover audio files
├── music/                    ← Background music by mood
│   ├── calm/
│   ├── energetic/
│   ├── suspense/
│   ├── emotional/
│   ├── dark/
│   └── motivation/
├── video/
│   ├── intro_final_video.mp4
│   └── final.mp4
├── temp/                     ← Auto-cleared after each run
├── check/                    ← N8N polling & cleanup trigger folder
├── category/
│   └── category.txt          ← Music mood (e.g. "dark", "motivation")
└── metadata/
├── title.txt
├── description.txt
└── tags.txt              ← Comma-separated tags


> Add your own `.mp3` files to each `music/` subfolder.
> System picks one randomly based on video mood.

---

## 🔄 N8N Workflows

Import all 5 workflow JSONs from the `/n8n/` folder into your N8N instance.

| Workflow | Role |
|---|---|
| `Youtube_automation` | Main orchestrator — topic finding + GitHub trigger |
| `Intro_creation` | Hook script + images + audio generation |
| `Main_video_creation` | Full script + visuals + SEO metadata |
| `Image_genration` | FLUX image generation via HuggingFace |
| `Delete_all_raw_material` | Drive cleanup after upload |

**N8N Credentials needed:**
- OpenRouter API (for LLM agents)
- Tavily API (for live web search)
- Google Drive OAuth2
- GitHub Personal Access Token (for repository dispatch)
- Telegram Bot Token (optional — for manual trigger)

---

## 🛠 Full Tech Stack

| Tool | Role | Cost |
|---|---|---|
| N8N (self-hosted) | Workflow automation engine | Free |
| OpenRouter | AI model routing (script agents) | Free tier |
| Mistral Cloud | Backup LLM | Free tier |
| Tavily | Live internet search for agents | Free tier |
| HuggingFace FLUX | AI image generation | Free |
| Edge TTS | Text-to-speech voiceover | Free |
| Whisper (medium) | Word-level subtitle transcription | Free |
| FFmpeg | Video rendering + subtitle burn-in | Free |
| GitHub Actions | Cloud video processing runner | Free |
| Google Drive API | Asset storage + file coordination | Free |
| YouTube Data API | Automated video publishing | Free |

**Total monthly cost: ₹0**

---

## ⚙️ Setup Guide

**Step 1 — Clone & configure GitHub**

git clone https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine/tree/main

Add all 4 secrets to repository settings (table above).

Step 2 — Google Cloud Setup

Enable Drive API + YouTube Data API v3

Create OAuth2 credentials

Generate refresh token for both Drive and YouTube scopes

Step 3 — Google Drive

Create the Ai Videos folder structure exactly as shown above
Add background music .mp3 files to all 6 mood folders
Copy the Ai Videos folder ID → add to GitHub secrets as MAIN_FOLDER_ID

Step 4 — N8N Setup

Deploy N8N (Render free tier works — use cron-job.org to keep alive)
Import all 5 workflow JSONs from /n8n/ folder
Add all N8N credentials (OpenRouter, Tavily, Google Drive, GitHub)
Set MAIN_FOLDER_ID in N8N workflow variables
Step 5 — Enable & run

Enable GitHub Actions in your fork
Activate all N8N workflows
Trigger manually via Telegram OR wait for schedule

BizBolt handles everything from here.


📊 Output Specs
Format: MP4, 1080×1920 (9:16 vertical)
Length: 30–90 seconds
Subtitles: Word-level synced, burned into video
Audio: Voiceover + mood-matched background music
Upload: Public, with AI-generated title + description + tags


Schedule / Telegram Trigger
         ↓
   [N8N] Topic Hunter AI ──── Tavily (live web)
         ↓
   [N8N] Research AI ────────  Tavily (deep search)
         ↓
   [N8N] Hook Scriptwriter AI ─ Tavily + OpenRouter
         ↓
   [N8N] Hook Visualizer AI ──→ HuggingFace FLUX → Drive/images
         ↓  
   [N8N] Edge TTS ────────────→ Drive/audio (intro)
         ↓
   [N8N] Main Script AI ──────  OpenRouter
         ↓
   [N8N] Visual Engine AI ───→  HuggingFace FLUX → Drive/images
         ↓
   [N8N] SEO Agent ──── Tavily → Drive/metadata
         ↓
   [N8N] HTTP POST ──────────→  GitHub API (repository_dispatch)
         ↓
   [GitHub Actions] intro_video.py
         ↓
   [GitHub Actions] main_video.py
         ↓
   [GitHub Actions] combine.py
         ├── Whisper transcription
         ├── ASS subtitle generation
         ├── FFmpeg render (9:16)
         ├── Music mixing
         ├── YouTube upload
         └── Drive cleanup


Built by @huzaifasiddiquiuk-ai
An open-source automation toolkit for creators who want fully
autonomous YouTube channels — from topic research to published video.

📄 License
MIT — use it, fork it, build on it.



"This system is actively used to run a live YouTube channel (@bizbolt-j9g) and serves as a free template for creators globally. The entire stack costs ₹0/month making it accessible to creators in developing markets."
