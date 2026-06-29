import os


def _local_mode() -> bool:
    explicit = os.environ.get("LOCAL_MODE", "auto").lower()
    if explicit in ("1", "true", "yes"):
        return True
    if explicit in ("0", "false", "no"):
        return False
    return not bool(os.environ.get("REPL_ID"))


LOCAL_MODE = _local_mode()

# "base" is ~2x slower than "tiny" but much more accurate for sung lyrics.
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base")
WHISPER_LANGUAGE = os.environ.get("WHISPER_LANGUAGE", "en")
WHISPER_INITIAL_PROMPT = os.environ.get("WHISPER_INITIAL_PROMPT", "")
# Overlap between chunks so words at boundaries aren't cut off.
CHUNK_OVERLAP_SECONDS = int(os.environ.get("CHUNK_OVERLAP_SECONDS", "8"))
# Preview player: skip clips shorter than this (seconds). Transcription uses every stem.
MIN_AUDIO_DURATION_SECONDS = int(os.environ.get("MIN_AUDIO_DURATION_SECONDS", "20"))
# Minimum stem length to transcribe — 1s skips only empty/glitched files.
MIN_STEM_DURATION_SECONDS = float(os.environ.get("MIN_STEM_DURATION_SECONDS", "1"))
# Bump when transcription logic changes (forces re-transcribe on next scan).
TRANSCRIPTION_VERSION = int(os.environ.get("TRANSCRIPTION_VERSION", "4"))
MAX_PREVIEW_TRACKS = int(os.environ.get("MAX_PREVIEW_TRACKS", "12"))
# Transcribe the full length of each audio file in 90-second chunks.
MAX_TRANSCRIBE_SECONDS = int(os.environ.get("MAX_TRANSCRIBE_SECONDS", "90"))
# 0 = no limit (entire file). Safety cap per file defaults to 45 minutes.
MAX_TOTAL_TRANSCRIBE_SECONDS = int(os.environ.get("MAX_TOTAL_TRANSCRIBE_SECONDS", "0"))
MAX_FILE_DURATION_CAP = int(os.environ.get("MAX_FILE_DURATION_CAP", "2700"))
