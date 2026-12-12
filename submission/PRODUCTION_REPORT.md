# AI OPS — Demo Video Production Report

- **Output Video**: `AI_OPS_Hackathon_Demo.mp4`
- **Resolution & Codec**: `1920x1080`, `30 fps`, `H.264 (libx264, yuv420p)`, `AAC 192 kbps stereo`, `+faststart`
- **Duration**: `170.36s` (2m 50s) — within the 2m 55s maximum
- **File Size**: `7.88 MB`
- **Narration**: Neural English TTS (`en-US-AndrewNeural` via `edge-tts`)
- **Background Music**: Subtle ambient synth pad (synthesized locally via `numpy` + `scipy`, low-pass filtered at 900 Hz, mixed softly under narration)
- **Captions & Branding**: Scene pills, bottom captions, Intro Title Card, and Outro Summary Card matching AI OPS dark theme

## Live Application & Gemini Verification
- **Application**: Running Docker Compose stack (`http://localhost:3000`, `7` containers healthy/running)
- **Console Errors During Capture**: `0`
- **Live Gemini Investigation**:
  - Task ID: `ef6b5307-6a8a-44a2-9b51-29d4fa3858ad`
  - Prompt: `Investigate why checkout-service is experiencing high latency.`
  - Provider / Model: `gemini` / `gemini-3.5-flash-lite`
  - Fallback Used: `False`
  - Execution Time: `3.5s`
  - Tool Steps Executed: `9`
  - Status: `awaiting_approval`
  - Root Cause: Database connection pool saturation on postgres-primary caused by deployment checkout-service v2.14.3 (commit a94f21c), which increased DB_POOL_MAX from 20 to 45 per pod and disabled the query statement timeout.

## Security & Integrity Notes
- Zero API keys, passwords, JWTs, or private credentials appear in the video or audio.
- Demo metrics are transparently labelled `DEMO DATA`.
- No application source code was modified, no Git commits were changed, and nothing was pushed to GitHub.
