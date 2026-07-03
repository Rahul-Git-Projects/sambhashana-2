# సంభాషణ Sambhashana — Telugu calls, English memories

Call family on **Google Meet**, talk freely in **Telugu**, and get a warm, structured **English summary PDF** afterwards. Runs entirely on your machine: the audio is recorded and transcribed locally, and only the transcript *text* is sent to the Claude API for summarisation.

![Architecture](docs/architecture.svg)

See [docs/sample-summary.pdf](docs/sample-summary.pdf) for what the output looks like.

## How it works

1. **Sign in with Google** — any valid Gmail account works, but only accounts the owner has added to the allowlist may enter. The first person to sign in becomes the owner.
2. **Create a Meet link** — the app inserts a Google Calendar event with a Meet conference (works on *free* consumer Gmail) and emails the invitation to Amma automatically.
3. **Talk in Telugu** — when you press *Record*, the browser captures the Meet tab's audio (her voice) plus your microphone (your voice) and mixes them locally. Nothing streams anywhere.
4. **Stop & summarise** — the recording uploads to the local backend, which:
   - transcribes Telugu **locally** with faster-whisper (handles natural Telugu–English code-switching),
   - sends the transcript text to **Claude** for a structured English summary (overview, main topics, health mentions, follow-ups, notable moments),
   - renders a clean **PDF** with reportlab and stores the full Telugu transcript alongside it as `.txt`.
5. **History** — every call, its status, and its PDF live in a local SQLite database.

### Why record in the browser instead of using Meet's own recording?

Google only exposes Meet recordings/transcripts through its API for **paid Workspace** editions. Consumer Gmail accounts can't record natively at all. Local tab-audio capture is the honest, free, and privacy-preserving alternative — and it means the raw audio never touches any cloud.

> **Courtesy note:** always tell the person on the other end that the call is being recorded. The app shows a reminder before every recording.

## Setup (one time, ~10 minutes)

Prerequisites: Python 3.11+, Node 20+, ffmpeg. Use Chrome or Edge (tab-audio capture requires a Chromium browser).

### 1. Google OAuth client (free)

1. Go to [console.cloud.google.com](https://console.cloud.google.com) → create a project.
2. Enable the **Google Calendar API** (APIs & Services → Library).
3. OAuth consent screen → External → add your Gmail and Amma's Gmail as *test users*.
4. Credentials → Create Credentials → **OAuth client ID** → *Web application*:
   - Authorized redirect URI: `http://localhost:8000/api/v1/auth/callback`
5. Copy the client ID and secret.

### 2. Claude API key

Create one at [console.anthropic.com](https://console.anthropic.com). A 15-minute call costs roughly a rupee or two to summarise.

### 3. Configure and run

```bash
cd backend
cp .env.example .env       # paste your two credentials in
make setup                 # installs backend + frontend deps
make backend               # terminal 1 → http://localhost:8000
make frontend              # terminal 2 → http://localhost:5173
```

Open http://localhost:5173, sign in with your Gmail (you become the owner), add Amma's Gmail under **Family**, and press **Create Meet link & open call**.

The first transcription downloads the Whisper model (~460 MB for `small`) automatically and caches it; set `WHISPER_MODEL=medium` in `.env` for noticeably better Telugu accuracy if you have ~5 GB RAM to spare.

## API

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/v1/auth/login` → Google → `/auth/callback` | OAuth sign-in (allowlist enforced) |
| `GET/POST/DELETE` | `/api/v1/allowlist` | Family management (owner only for writes) |
| `POST` | `/api/v1/calls` | Create Calendar event + Meet link, email invite |
| `POST` | `/api/v1/calls/{id}/recording` | Upload recording; pipeline runs in background |
| `GET` | `/api/v1/calls/{id}` | Poll status: recorded → transcribing → summarizing → done |
| `GET` | `/api/v1/calls/{id}/pdf` | Download the English summary PDF |
| `GET` | `/api/v1/health` | Config status |

## Configuration

Everything lives in `backend/.env` (see `.env.example`): `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `ANTHROPIC_API_KEY`, plus optional `WHISPER_MODEL` (small/medium), `CLAUDE_MODEL`, and `SOURCE_LANGUAGE` — set the last one to `hi`, `ta`, `kn`, etc. and the same app summarises Hindi, Tamil, or Kannada calls; Whisper and Claude are both multilingual, so Telugu is a default, not a limit.

## Privacy model

| Data | Where it goes |
|---|---|
| Call audio | This machine only (`backend/data/recordings/`) |
| Telugu transcript | This machine (`.txt` beside the PDF) + sent as text to the Claude API for summarisation |
| English summary + PDF | This machine only |
| Google credentials | OAuth tokens in the local SQLite DB; used only for sign-in and creating Calendar events |

## Testing

```bash
make test    # 13 unit tests: allowlist, sessions, call records, prompt
             # structure, PDF rendering — no API keys or models needed
```

## Honest limitations

- Whisper's Telugu is good but not perfect — expect occasional mis-hearings, especially with speakerphone echo or overlapping speech. The summary prompt tells Claude to flag unclear passages rather than guess.
- Tab-audio capture needs a Chromium browser and the "Also share tab audio" checkbox — the app detects and explains it if the checkbox was missed.
- If you close the shared tab mid-call, recording stops (and safely finalises what it has).

## License

MIT © 2026 RatnaGlobalTech

## Troubleshooting

**"Transcribed Ns of audio → 0 segments" / "No speech detected"** — the recording decoded but contains no detectable speech. Play back the `.webm` in `backend/data/recordings/`: if it's silent, the capture failed — verify you picked the **Meet tab** (not window/screen) with **"Also share tab audio"** ticked, you weren't muted, and Chrome has microphone permission (macOS: System Settings → Privacy & Security → Microphone, then restart Chrome). If speech is audible, the VAD filter was over-aggressive; the app now retries automatically without it.

**Testing alone?** A solo Meet call with your Meet mic muted records silence — the recorder's mic track captures you directly, so speak out loud during a test even if no one is on the other end.
