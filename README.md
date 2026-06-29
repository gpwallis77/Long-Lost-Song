# Long Lost Music

Find lost DAW project files on your Mac by searching for lyrics you remember. The app scans GarageBand, Logic Pro, Ableton, FL Studio, and other project files, transcribes audio inside them with [OpenAI Whisper](https://github.com/openai/whisper), and matches your search text.

## Requirements

- macOS (tested target; may work on Linux/Windows with path tweaks)
- Python 3.11+
- [ffmpeg](https://ffmpeg.org/) — required for audio conversion and Whisper

Install ffmpeg on Mac:

```bash
brew install ffmpeg
```

## Quick start

```bash
cd /Users/gabrielwallis/Desktop/Long-Lost-Music
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python main.py
```

Open [http://127.0.0.1:5050](http://127.0.0.1:5050) in your browser (port 5050 avoids macOS AirPlay using 5000).

**First search is slow** — Whisper downloads a model on first run and transcribes audio inside each project. Later searches reuse the local database and are much faster.

## How to use

1. Choose your DAW (GarageBand, Logic Pro, etc.).
2. Type lyrics you remember (even a short phrase).
3. Optionally paste a folder path if your projects live outside default locations.
4. Click **Find My Project** and wait while indexing runs.
5. Open a result to see the full path and transcribed text.

## Configuration (optional)

| Variable | Default | Purpose |
|----------|---------|---------|
| `WHISPER_MODEL` | `base` | Whisper size: `tiny`, `base`, `small`, `medium` (larger = slower, more accurate) |
| `MAX_TRANSCRIBE_SECONDS` | `120` | Max audio length transcribed per file |
| `MAX_AUDIO_PER_PROJECT` | `3` | Largest audio files tried inside each project |
| `LOCAL_MODE` | auto | `true` = no Replit login; auto-detects when `REPL_ID` is unset |

## What was fixed from the Replit version

- **Real speech-to-text** via Whisper instead of placeholder lyrics
- **macOS project bundles** (`.band`, `.logicx`) are detected as projects
- **Search waits for indexing** — results page polls until the scan finishes
- **Local mode** — SQLite database, no Replit sign-in
- **Flask app context** in background scan threads (database was failing silently before)

## Limitations

- Lyrics search only works when projects contain **audio with audible vocals**. Pure instrumentals will not match.
- Some DAW formats only store MIDI or compressed references; if no audio is embedded, nothing can be transcribed.
- Replit deployment still needs `REPL_ID`, PostgreSQL, and Replit Auth if you host there again.
