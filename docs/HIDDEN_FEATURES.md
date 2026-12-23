# Hidden features — come back later

Only features that work right now are shown in the app. Everything below is **built but hidden** because it needs a key
or a model, and **reappears automatically** as soon as that key is added in the hosting settings (no code change).
Two items are not built yet.

Groq writing support (2026-11-11): `GROQ_API_KEY` enables the language-model tools and takes
priority over local Qwen, Claude and OpenAI. `GROQ_MODEL` defaults to `openai/gpt-oss-20b`.
Use a Groq Free Plan account. These runs bypass premium credits and stop on quota errors,
with no fallback to a paid provider. Live quality and connectivity await an account key and deployment.

**New server, December 2026:** the lost ASUS had the free writing model (`llm` container) and the founder's keys in `.env` (Google OAuth, and
Pexels/Pixabay if they were set). The new server starts without any of them, so the AI writing tools, stock library and YouTube publishing
stay hidden until their keys are added to the new `.env`. A free `GROQ_API_KEY` is the lightest way to get AI writing back. Light mode hides nothing: AI models just download on first use.

## Editor Universe
| Feature | Shows again when | Cost |
|---|---|---|
| Lip Sync (sidebar, Voice panel) | `FAL_KEY` is set (opens AI tool 033) | paid per run |
| Stock Library (sidebar + media bin tab) | `PEXELS_API_KEY` or `PIXABAY_API_KEY` | free |
| **Connecting a YouTube channel** for ordinary users (Connect button, Publish to YouTube) | Google verifies the OAuth app; then set `YOUTUBE_CONNECT_PUBLIC=1`. Until then only `ADMIN_EMAILS` and Google-verified `YOUTUBE_TESTERS` can connect; everyone else analyses channels by pasting a link | free |
| Creative Assets Panel: AI tool cards (AI Tools, AI Brain, Captions, VFX, Motion, Audio → AI audio) | each card appears when its AI Generator tool is ready (fal.ai tools need `FAL_KEY`; GPU tools wait for the worker) | as the tool |
| Magic Edit (photos) → **Replace with…** (remove / move / resize always work, free, on our CPU) | `GEMINI_API_KEY` (optional `GEMINI_IMAGE_MODEL`) and/or `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_AI_TOKEN`; caps `MAGIC_REPLACE_DAILY` (site, default 8) and `MAGIC_REPLACE_USER_DAILY` (default 3) | Gemini: from AI Pro developer credits; Cloudflare: free daily allowance |
| Creative Assets Panel: **3D assets** and **Brand kit** categories | not built yet — no category is shown | — |
| Publish to YouTube (export queue, Settings card) | `GOOGLE_OAUTH_CLIENT_ID` + `GOOGLE_OAUTH_CLIENT_SECRET` + `TOKEN_ENCRYPTION_KEY` | free |
| **Connect channel** button (next to the profile name in every top bar) + **My channel** page (`/channel`: insights, next-video estimate) | same three as Publish to YouTube (the founder/admin sees the button earlier, with set-up steps) | free (~3 YouTube quota units per refresh) |
| Growth: AI script drafts + Growth coach (`/growth`) | `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` (until then: fill-in templates, and the coach explains what it needs) | paid per run |
| Growth: Publish button / autonomous upload | same three as Publish to YouTube | free |
| Growth: `@handle` channel links | `YOUTUBE_API_KEY` (channel IDs work without it) | free |
| Any editor tool whose engine fails its server check | the engine is installed/reachable | — |

Still visible but locked by choice: **Super Universe** (unlock in `frontend/src/universes.ts`).

## Back on the screens, free (2026-11-09)
Now run on our own worker with no key; a fal.ai key only adds a premium model:
026 Video Upscale (FSRCNN, up to 1080p; 4K needs fal) · 083 Outpaint (edge extension; prompt-painted fill needs fal) · 084 Image Upscale (FSRCNN 2×/4×) ·
085 Relight (light presets) · 088 Portrait Retouch (face-only smoothing) · 107 Speaker Diarization (Whisper + WeSpeaker) ·
071 Channel Analyzer / 073 Competitor Compare / 080 Growth Strategy (public uploads feed; @handles + subscriber counts need YOUTUBE_API_KEY) ·
064 Ask the Video (transcript + language model; shown when an LLM or FAL_KEY is configured — with only the free local model it also needs to pass the writing eval and be listed in LLM_LOCAL_TOOLS).

## Removed from the screens (not built yet), 2026-11-07 — add back when built
These were shown as "Soon", greyed out, or promised in text. They are gone from the UI until they really work.

| Was shown as | Where | What it needs |
|---|---|---|
| Motion Tracking ("Soon" row) | Editor → Inspector | Tracker (e.g. OpenCV CSRT or SAM 2) + keyframe output |
| Mask & Roto ("Soon" row) | Editor → Inspector | Mask drawing + matte in `timeline.py` render |
| "Blur, glow, sharpen and keying are planned" | Editor → Effects tab | FFmpeg filters wired into preview **and** export (preview == export rule) |
| YouTube, Automation (greyed top-bar tabs) | Editor top bar | YouTube publishing lives in the export queue once OAuth is set; Automation = Super Universe |
| "Stabilize footage", "Add captions", "Auto transitions", "Suggest music", "Create shorts & clips" in the AI Magic checklist | Editor → AI Creative Assistant | One-click Magic doesn't do these (they are separate tools). The list now matches `buildPlan` in `smart.ts` |
| Disabled notification bells ("none yet") | Editor dashboard top bar, editor top bar | Real notifications live in the shared top bar (job updates); bring a bell back here once it shows something |
| Engines that aren't ready (e.g. lip sync) in status lists | Top-bar Models menu, Gateway "Model availability" | Shown again automatically when ready; the count of hidden ones is shown |
| Studios with no live tool (Video Generation, Image Generation, Creative Writing without keys) | Public landing page | Appear automatically when their key is set |
| "Buddy Credits … needs a Razorpay merchant account" | Top-bar Usage menu | Outdated: UPI/PayPal billing works; replaced with a link to Settings → Plans |

Can't be "trained" here: the AI features use ready-made open models (Whisper, Argos, Piper, U²-Net). Training new models needs GPUs and data the project doesn't have; better models are swapped in instead (see HANDOFF.md §5).

## AI Generator Universe — 71 of 120 tools hidden

### Needs FAL_KEY (fal.ai account — pay per generation) (44)

| # | Tool | Studio |
|---|---|---|
| 001 | Text to Video | AI Video Generation |
| 002 | Image to Video | AI Video Generation |
| 003 | First & Last Frame | AI Video Generation |
| 004 | Reference to Video | AI Video Generation |
| 005 | Multi-Shot Film Builder | AI Video Generation |
| 006 | Talking Avatar | AI Video Generation |
| 007 | Video Extend | AI Video Generation |
| 008 | Product Ad Video | AI Video Generation |
| 009 | Motion Transfer | AI Video Generation |
| 010 | Music to Video | AI Video Generation |
| 011 | Text to Image | AI Image Generation |
| 012 | Thumbnail Generator | AI Image Generation |
| 013 | Consistent Character | AI Image Generation |
| 014 | Style Transfer | AI Image Generation |
| 015 | Poster & Social Post | AI Image Generation |
| 016 | Logo & Icon Concepts | AI Image Generation |
| 017 | Product Photography | AI Image Generation |
| 019 | Pattern & Texture | AI Image Generation |
| 020 | Image Variations | AI Image Generation |
| 021 | Video Restyle | AI Video Transformation |
| 024 | Object Removal | AI Video Transformation |
| 025 | Relight & Weather | AI Video Transformation |
| 031 | Photo Animate | AI Animation |
| 032 | Character Performance | AI Animation |
| 033 | Lip Sync | AI Animation |
| 034 | Text to 3D Model | AI Animation |
| 035 | Image to 3D Model | AI Animation |
| 036 | Auto Rig | AI Animation |
| 037 | Text to Motion | AI Animation |
| 042 | Music Generator | AI Audio & Music |
| 043 | Sound Effects | AI Audio & Music |
| 044 | Video to Sound | AI Audio & Music |
| 045 | Voice Changer | AI Audio & Music |
| 046 | Stem Splitter | AI Audio & Music |
| 069 | Content Safety Check | AI Content Intelligence |
| 087 | Edit with Words | AI Image Editing |
| 105 | Voice-Preserving Dub | AI Localization |
| 106 | Lip-Synced Dub | AI Localization |

### Needs ANTHROPIC_API_KEY or OPENAI_API_KEY (17)

| # | Tool | Studio |
|---|---|---|
| 051 | Script Writer | AI Creative Writing |
| 052 | Hook Generator | AI Creative Writing |
| 053 | Title Lab | AI Creative Writing |
| 054 | Description & Tags | AI Creative Writing |
| 055 | Story Structure | AI Creative Writing |
| 056 | Dialogue Writer | AI Creative Writing |
| 057 | Script to Shot List | AI Creative Writing |
| 058 | Prompt Director | AI Creative Writing |
| 059 | Social Post Writer | AI Creative Writing |
| 060 | Rewrite & Tone Shift | AI Creative Writing |
| 070 | Chapter Generator | AI Content Intelligence |
| 076 | Title A/B Scorer | AI Creator Intelligence |
| 078 | SEO Analyzer | AI Creator Intelligence |
| 079 | Content Calendar | AI Creator Intelligence |
| 095 | B-roll Suggestions | AI Video Intelligence |
| 109 | Translation Compare | AI Localization |
| 119 | Director Agent | AI Creative Automation |

### Needs YOUTUBE_API_KEY (free Google Cloud key) + ANTHROPIC_API_KEY or OPENAI_API_KEY (6)

| # | Tool | Studio |
|---|---|---|
| 072 | Topic Discovery | AI Creator Intelligence |
| 074 | Content Opportunity Map | AI Creator Intelligence |
| 075 | Trend Explorer | AI Creator Intelligence |

### Needs ANTHROPIC_API_KEY or OPENAI_API_KEY + FAL_KEY (fal.ai account — pay per generation) (2)

| # | Tool | Studio |
|---|---|---|
| 018 | Storyboard Frames | AI Image Generation |
| 113 | Faceless Video Maker | AI Creative Automation |

### Not built yet (2)

| # | Tool | Studio |
|---|---|---|
| 117 | Scheduled Workflows | AI Creative Automation |

**Automation email (2026-11-28):** the "Also email me" switch in the Notify me box is greyed out until `SMTP_HOST` and `SMTP_FROM`
(plus `SMTP_USER`/`SMTP_PASSWORD` if the mail server needs them) are set. Messages always appear in Growth → Automations.
AI-written ideas, summaries and scripts in automations need an AI key (Groq/Claude/OpenAI or `LLM_BASE_URL`); without one they use honest templates.

