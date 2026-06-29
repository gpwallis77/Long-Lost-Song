from __future__ import annotations

import os
import logging
import tempfile
import traceback
from collections.abc import Callable
from datetime import datetime

from pydub import AudioSegment

import subprocess

from config import (
    CHUNK_OVERLAP_SECONDS,
    MAX_FILE_DURATION_CAP,
    MAX_PREVIEW_TRACKS,
    MAX_TOTAL_TRANSCRIBE_SECONDS,
    MAX_TRANSCRIBE_SECONDS,
    MIN_AUDIO_DURATION_SECONDS,
    MIN_STEM_DURATION_SECONDS,
    TRANSCRIPTION_VERSION,
    WHISPER_INITIAL_PROMPT,
    WHISPER_LANGUAGE,
    WHISPER_MODEL,
)

logger = logging.getLogger(__name__)

DAW_FILE_EXTENSIONS = {
    ".band": "GarageBand",
    ".logicx": "Logic Pro",
    ".logic": "Logic Pro",
    ".als": "Ableton Live",
    ".alp": "Ableton Live Pack",
    ".flp": "FL Studio",
    ".ptx": "Pro Tools",
    ".pts": "Pro Tools",
    ".ptf": "Pro Tools",
    ".cpr": "Cubase",
    ".csh": "Cubase",
    ".npr": "Nuendo",
    ".rpp": "REAPER",
    ".reason": "Reason",
    ".rns": "Reason",
    ".sesx": "Adobe Audition",
    ".sng": "Studio One",
    ".song": "Studio One",
    ".bwproject": "Bitwig Studio",
    ".mx6": "Mixcraft",
    ".ardour": "Ardour",
    ".aup": "Audacity Project",
}

# macOS stores these DAW saves as folder bundles.
BUNDLE_EXTENSIONS = {".band", ".logicx"}

SUPPORTED_AUDIO_FORMATS = [".wav", ".mp3", ".m4a", ".aiff", ".aif", ".flac", ".ogg", ".caf"]

AUDIO_MIME_TYPES = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".aiff": "audio/aiff",
    ".aif": "audio/aiff",
    ".m4a": "audio/mp4",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".caf": "audio/x-caf",
}


def normalize_daw_name(name: str | None) -> str | None:
    if not name:
        return name
    if name.startswith("Logic Pro"):
        return "Logic Pro"
    if name.startswith("Pro Tools"):
        return "Pro Tools"
    if name.startswith("Cubase"):
        return "Cubase"
    if name == "Ableton Live Pack":
        return "Ableton Live"
    return name


class AudioProcessor:
    _whisper_model = None
    _whisper_model_name = None

    def get_whisper_model(self):
        if (
            AudioProcessor._whisper_model is None
            or AudioProcessor._whisper_model_name != WHISPER_MODEL
        ):
            import whisper

            logger.info(
                "Loading Whisper model '%s' (first run may download files)...",
                WHISPER_MODEL,
            )
            AudioProcessor._whisper_model = whisper.load_model(WHISPER_MODEL)
            AudioProcessor._whisper_model_name = WHISPER_MODEL
        return AudioProcessor._whisper_model

    def _prepare_chunk_for_whisper(self, chunk: AudioSegment) -> AudioSegment:
        """Mono 16 kHz with light normalization — what Whisper expects."""
        chunk = chunk.set_channels(1).set_frame_rate(16000)
        if chunk.dBFS < -40:
            chunk = chunk.apply_gain(min(25.0, -18.0 - chunk.dBFS))
        return chunk

    def is_project_file(self, file_path: str) -> bool:
        _, ext = os.path.splitext(file_path.lower())
        if ext in BUNDLE_EXTENSIONS:
            return os.path.isdir(file_path)
        return ext in DAW_FILE_EXTENSIONS

    def get_daw_type(self, file_path: str) -> str:
        _, ext = os.path.splitext(file_path.lower())
        return DAW_FILE_EXTENSIONS.get(ext, "Unknown")

    def get_file_info(self, file_path: str):
        try:
            file_stats = os.stat(file_path)
            file_name = os.path.basename(file_path)
            _, ext = os.path.splitext(file_path.lower())
            return {
                "file_path": file_path,
                "file_name": file_name,
                "file_size": file_stats.st_size,
                "file_format": ext[1:] if ext else "unknown",
                "date_modified": datetime.fromtimestamp(file_stats.st_mtime),
                "daw_type": self.get_daw_type(file_path),
            }
        except Exception as e:
            logger.error("Error getting file info for %s: %s", file_path, e)
            return None

    def convert_to_wav(self, audio_path: str, max_seconds: int | None = None) -> str | None:
        temp_wav_path = None
        try:
            _, ext = os.path.splitext(audio_path.lower())
            audio = AudioSegment.from_file(audio_path)

            if max_seconds and len(audio) > max_seconds * 1000:
                audio = audio[: max_seconds * 1000]

            if ext == ".wav" and (not max_seconds or len(audio) == os.path.getsize(audio_path)):
                # Still re-export if we trimmed.
                if max_seconds is None:
                    return audio_path

            temp_wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            temp_wav_path = temp_wav.name
            temp_wav.close()
            audio.export(temp_wav_path, format="wav")
            return temp_wav_path
        except Exception as e:
            logger.error("Error converting audio to WAV (%s): %s", audio_path, e)
            if temp_wav_path and os.path.exists(temp_wav_path):
                try:
                    os.unlink(temp_wav_path)
                except OSError:
                    pass
            return None

    def _get_duration_ms(self, audio_path: str) -> int:
        try:
            result = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    audio_path,
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if result.returncode == 0 and result.stdout.strip():
                return int(float(result.stdout.strip()) * 1000)
        except Exception:
            pass
        try:
            return len(AudioSegment.from_file(audio_path))
        except Exception:
            return 0

    def _path_priority_score(self, path: str, size: int) -> int:
        lower = path.lower()
        score = 0
        if any(k in lower for k in ("bounce", "mixdown", "mix", "master", "export", "render")):
            score += 40
        if any(k in lower for k in ("vocal", "full", "sing")):
            score += 10
        if "audio files" in lower or "/media/" in lower:
            score += 5
        if any(k in lower for k in ("drum", "bass", "click", "metronome", "loop")):
            score -= 20
        if size > 5_000_000:
            score += 5
        return score

    def _name_matches_project(self, file_name: str, project_base: str) -> bool:
        stem = os.path.splitext(file_name)[0].lower()
        base = project_base.lower()
        if stem == base:
            return True
        for suffix in (" mix", " bounce", " master", " export", " render", " final"):
            if stem == f"{base}{suffix}" or stem.startswith(f"{base} "):
                return True
        return base in stem

    def _collect_playback_candidates(self, project_path: str) -> list[dict]:
        """Find audio that represents full project playback (bounces/mixes first)."""
        project_base = os.path.splitext(os.path.basename(project_path))[0]
        parent_dir = os.path.dirname(project_path)
        search_roots: list[tuple[str, int]] = []

        # Named bounce next to the project file (common Logic workflow).
        search_roots.append((parent_dir, 50))
        for folder_name in ("Bounces", "bounces", "Exports", "exports", "Mixes", "mixes", "Renders", "renders"):
            search_roots.append((os.path.join(parent_dir, folder_name), 45))

        if os.path.isdir(project_path):
            for folder_name in ("Bounces", "bounces", "Exports", "exports", "Media/Audio Files"):
                search_roots.append((os.path.join(project_path, folder_name), 40))
            search_roots.append((project_path, 10))

        candidates: list[dict] = []
        seen_paths: set[str] = set()
        for root, root_bonus in search_roots:
            if not os.path.isdir(root):
                continue
            for dir_root, _, files in os.walk(root):
                depth = dir_root[len(root):].count(os.sep)
                if depth > 6:
                    continue
                for name in files:
                    _, ext = os.path.splitext(name.lower())
                    if ext not in SUPPORTED_AUDIO_FORMATS:
                        continue
                    full_path = os.path.join(dir_root, name)
                    if full_path in seen_paths:
                        continue
                    seen_paths.add(full_path)
                    try:
                        size = os.path.getsize(full_path)
                    except OSError:
                        continue
                    duration_ms = self._get_duration_ms(full_path)
                    if duration_ms < 3000:
                        continue
                    name_match = self._name_matches_project(name, project_base)
                    path_score = self._path_priority_score(full_path, size)
                    candidates.append({
                        "path": full_path,
                        "name": name,
                        "duration_ms": duration_ms,
                        "score": root_bonus + path_score + (30 if name_match else 0),
                    })

        candidates.sort(
            key=lambda item: (item["score"], item["duration_ms"]),
            reverse=True,
        )
        return candidates

    def _rank_audio_files(
        self,
        project_path: str,
        *,
        min_duration_ms: int = 0,
        limit: int | None = None,
    ) -> list[dict]:
        _, ext = os.path.splitext(project_path.lower())
        if ext in SUPPORTED_AUDIO_FORMATS and os.path.isfile(project_path):
            duration = self._get_duration_ms(project_path)
            return [{
                "path": project_path,
                "name": os.path.basename(project_path),
                "duration_ms": duration,
            }]

        if not os.path.isdir(project_path):
            return []

        ranked: list[dict] = []
        for root, _, files in os.walk(project_path):
            depth = root[len(project_path):].count(os.sep)
            if depth > 10:
                continue
            for name in files:
                _, file_ext = os.path.splitext(name.lower())
                if file_ext not in SUPPORTED_AUDIO_FORMATS:
                    continue
                full_path = os.path.join(root, name)
                try:
                    size = os.path.getsize(full_path)
                except OSError:
                    continue
                if self._path_priority_score(full_path, size) < 0:
                    continue
                duration_ms = self._get_duration_ms(full_path)
                if duration_ms < min_duration_ms:
                    continue
                ranked.append({
                    "path": full_path,
                    "name": os.path.basename(full_path),
                    "duration_ms": duration_ms,
                    "priority": self._path_priority_score(full_path, size),
                })

        if not ranked and min_duration_ms > 0:
            return self._rank_audio_files(project_path, min_duration_ms=0, limit=limit)

        ranked.sort(
            key=lambda item: (item["duration_ms"], item["priority"]),
            reverse=True,
        )
        if limit:
            ranked = ranked[:limit]
        return ranked

    def resolve_playback_audio(self, project_path: str) -> str | None:
        """Best single file for what Play sounds like: bounce/mix, then longest fallback."""
        playback = self._collect_playback_candidates(project_path)
        if playback:
            best = playback[0]
            logger.info(
                "Playback audio for %s: %s (%.1f min, score=%s)",
                os.path.basename(project_path),
                best["name"],
                best["duration_ms"] / 60000.0,
                best["score"],
            )
            return best["path"]

        min_ms = MIN_AUDIO_DURATION_SECONDS * 1000
        ranked = self._rank_audio_files(
            project_path,
            min_duration_ms=min_ms,
            limit=1,
        )
        if ranked:
            logger.warning(
                "No bounce/mix found for %s — falling back to stem: %s",
                os.path.basename(project_path),
                ranked[0]["name"],
            )
            return ranked[0]["path"]
        return None

    def find_audio_files_in_project(self, project_path: str) -> list[str]:
        playback = self.resolve_playback_audio(project_path)
        return [playback] if playback else []

    def resolve_preview_audio(self, project_path: str, track_index: int = 0) -> str | None:
        """Return playback audio (bounce/mix) when available."""
        candidates = self._collect_playback_candidates(project_path)
        if not candidates:
            candidates = self._rank_audio_files(
                project_path,
                min_duration_ms=3000,
                limit=MAX_PREVIEW_TRACKS,
            )
        if not candidates:
            return None
        if track_index < 0 or track_index >= len(candidates):
            track_index = 0
        return candidates[track_index]["path"]

    def mime_type_for_path(self, audio_path: str) -> str:
        _, ext = os.path.splitext(audio_path.lower())
        return AUDIO_MIME_TYPES.get(ext, "audio/mpeg")

    def _format_duration(self, duration_ms: int) -> str:
        total_sec = max(0, duration_ms // 1000)
        mins, secs = divmod(total_sec, 60)
        return f"{mins}:{secs:02d}"

    def list_preview_tracks(self, project_path: str) -> list[dict]:
        playback_candidates = self._collect_playback_candidates(project_path)[:MAX_PREVIEW_TRACKS]
        if not playback_candidates:
            ranked = self._rank_audio_files(
                project_path,
                min_duration_ms=3000,
                limit=MAX_PREVIEW_TRACKS,
            )
            playback_candidates = ranked

        tracks = []
        for idx, item in enumerate(playback_candidates):
            label = item["name"]
            if idx == 0 and item.get("score", 0) >= 40:
                label = f"{label} (playback)"
            tracks.append({
                "index": idx,
                "name": f"{label} ({self._format_duration(item['duration_ms'])})",
                "mime": self.mime_type_for_path(item["path"]),
            })
        return tracks

    def _clean_transcript_line(self, text: str) -> str:
        text = (text or "").strip()
        if not text:
            return ""
        prompt = WHISPER_INITIAL_PROMPT.strip().lower()
        if prompt and text.lower().startswith(prompt):
            text = text[len(WHISPER_INITIAL_PROMPT.strip()):].strip()
        if prompt and text.lower() == prompt:
            return ""
        return text

    def _is_duplicate_line(
        self,
        text: str,
        seen: list[tuple[str, float]],
        timestamp: float,
    ) -> bool:
        lower = text.lower()
        for prev_text, prev_ts in seen:
            if lower != prev_text.lower():
                continue
            if abs(timestamp - prev_ts) <= 12.0:
                return True
        return False

    def _collect_all_stems(self, project_path: str) -> list[dict]:
        """Every audio file inside a project — no ranking, no stem limit."""
        min_ms = int(MIN_STEM_DURATION_SECONDS * 1000)
        _, ext = os.path.splitext(project_path.lower())

        if ext in SUPPORTED_AUDIO_FORMATS and os.path.isfile(project_path):
            duration_ms = self._get_duration_ms(project_path)
            if duration_ms < min_ms:
                return []
            return [{
                "path": project_path,
                "name": os.path.basename(project_path),
                "duration_ms": duration_ms,
            }]

        if not os.path.isdir(project_path):
            return []

        stems: list[dict] = []
        seen_paths: set[str] = set()
        for root, _, files in os.walk(project_path):
            depth = root[len(project_path):].count(os.sep)
            if depth > 12:
                continue
            for name in files:
                _, file_ext = os.path.splitext(name.lower())
                if file_ext not in SUPPORTED_AUDIO_FORMATS:
                    continue
                full_path = os.path.join(root, name)
                if full_path in seen_paths:
                    continue
                seen_paths.add(full_path)
                try:
                    os.path.getsize(full_path)
                except OSError:
                    continue
                duration_ms = self._get_duration_ms(full_path)
                if duration_ms < min_ms:
                    continue
                stems.append({
                    "path": full_path,
                    "name": name,
                    "duration_ms": duration_ms,
                })

        stems.sort(key=lambda item: item["path"].lower())
        return stems

    def get_transcription_sources(self, project_path: str) -> list[str]:
        """Every stem in the project, transcribed start-to-finish."""
        stems = self._collect_all_stems(project_path)
        if not stems:
            return []

        total_min = sum(item["duration_ms"] for item in stems) / 60000.0
        logger.info(
            "Listening to ALL %s stem(s) in %s (%.1f min total audio)",
            len(stems),
            os.path.basename(project_path),
            total_min,
        )
        for item in stems:
            logger.info(
                "  stem: %s (%.1fs)",
                item["name"],
                item["duration_ms"] / 1000.0,
            )
        return [item["path"] for item in stems]

    def lyrics_look_incomplete(self, lyrics: list, audio_duration_sec: float) -> bool:
        """Detect transcripts that clearly miss the opening of the song."""
        if not lyrics or audio_duration_sec <= 0:
            return True
        first_ts = min(item["timestamp"] for item in lyrics)
        last_ts = max(item["timestamp"] for item in lyrics)
        if first_ts > 20 and audio_duration_sec > 90:
            return True
        if audio_duration_sec > 120 and last_ts < audio_duration_sec * 0.45:
            return True
        return False

    def transcription_version(self) -> int:
        return TRANSCRIPTION_VERSION

    def estimate_source_duration_sec(self, project_path: str) -> float:
        stems = self._collect_all_stems(project_path)
        if not stems:
            return 0.0
        return max(item["duration_ms"] for item in stems) / 1000.0

    def transcribe_audio(
        self,
        audio_path: str,
        progress_callback: Callable[..., None] | None = None,
    ) -> list[dict]:
        """Transcribe the entire audio file in chunks (full song, not just the start)."""
        lyrics: list[dict] = []
        temp_paths: list[str] = []

        try:
            try:
                audio = AudioSegment.from_file(audio_path)
            except Exception as e:
                logger.error("Could not load audio %s: %s", audio_path, e)
                return []

            model = self.get_whisper_model()
            chunk_ms = MAX_TRANSCRIBE_SECONDS * 1000
            max_ms = len(audio)
            if MAX_FILE_DURATION_CAP > 0:
                max_ms = min(max_ms, MAX_FILE_DURATION_CAP * 1000)
            if MAX_TOTAL_TRANSCRIBE_SECONDS > 0:
                max_ms = min(max_ms, MAX_TOTAL_TRANSCRIBE_SECONDS * 1000)

            overlap_ms = CHUNK_OVERLAP_SECONDS * 1000
            step_ms = max(chunk_ms - overlap_ms, chunk_ms // 2)
            starts = list(range(0, max_ms, step_ms))
            if not starts:
                starts = [0]
            total_chunks = len(starts)
            duration_min = max_ms / 60000.0
            logger.info(
                "Full listen: %s — %.1f min, %s chunks (model=%s)",
                os.path.basename(audio_path),
                duration_min,
                total_chunks,
                WHISPER_MODEL,
            )

            context_prompt = WHISPER_INITIAL_PROMPT or None
            seen_lines: list[tuple[str, float]] = []
            for chunk_idx, start_ms in enumerate(starts):
                if progress_callback:
                    progress_callback(
                        chunk_index=chunk_idx + 1,
                        chunk_total=total_chunks,
                    )
                end_ms = min(start_ms + chunk_ms, max_ms)
                chunk = self._prepare_chunk_for_whisper(audio[start_ms:end_ms])
                temp_wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
                temp_wav_path = temp_wav.name
                temp_wav.close()
                temp_paths.append(temp_wav_path)
                chunk.export(temp_wav_path, format="wav")

                offset_sec = start_ms / 1000.0
                logger.info(
                    "Transcribing chunk %s/%s (%.0fs) of %s",
                    chunk_idx + 1,
                    total_chunks,
                    offset_sec,
                    os.path.basename(audio_path),
                )
                transcribe_kwargs = {
                    "fp16": False,
                    "language": WHISPER_LANGUAGE,
                    "temperature": 0.0,
                    "beam_size": 5,
                    "condition_on_previous_text": False,
                    "no_speech_threshold": 0.35,
                    "logprob_threshold": -1.0,
                }
                if context_prompt:
                    transcribe_kwargs["initial_prompt"] = context_prompt

                result = model.transcribe(temp_wav_path, **transcribe_kwargs)

                segments = result.get("segments") or []
                if segments:
                    for segment in segments:
                        segment_text = self._clean_transcript_line(segment.get("text") or "")
                        ts = offset_sec + float(segment.get("start", 0.0))
                        if not segment_text or self._is_duplicate_line(segment_text, seen_lines, ts):
                            continue
                        seen_lines.append((segment_text, ts))
                        lyrics.append({
                            "text": segment_text,
                            "confidence": 1.0,
                            "timestamp": ts,
                        })
                else:
                    chunk_text = self._clean_transcript_line(result.get("text") or "")
                    if chunk_text and not self._is_duplicate_line(chunk_text, seen_lines, offset_sec):
                        seen_lines.append((chunk_text, offset_sec))
                        lyrics.append({
                            "text": chunk_text,
                            "confidence": 1.0,
                            "timestamp": offset_sec,
                        })

                if seen_lines:
                    context_prompt = seen_lines[-1][0][-224:]

            lyrics.sort(key=lambda item: item["timestamp"])
            return lyrics
        except Exception as e:
            logger.error("Error transcribing %s: %s", audio_path, e)
            logger.error(traceback.format_exc())
            return []
        finally:
            for path in temp_paths:
                if os.path.exists(path):
                    try:
                        os.unlink(path)
                    except OSError:
                        pass

    def extract_lyrics(
        self,
        project_path: str,
        progress_callback: Callable[..., None] | None = None,
    ) -> list[dict]:
        """Transcribe every stem in the project from first second to last."""
        sources = self.get_transcription_sources(project_path)
        if not sources:
            logger.info("No audio found for project: %s", project_path)
            return []

        if progress_callback:
            progress_callback(
                stem_total=len(sources),
                stem_index=0,
                chunk_index=0,
                chunk_total=0,
                current_stem=None,
            )

        all_lyrics: list[dict] = []
        seen: list[tuple[str, float]] = []
        for source_idx, audio_path in enumerate(sources):
            stem_name = os.path.basename(audio_path)
            if progress_callback:
                progress_callback(
                    stem_index=source_idx + 1,
                    stem_total=len(sources),
                    current_stem=stem_name,
                    chunk_index=0,
                    chunk_total=0,
                )
            logger.info(
                "Stem %s/%s — full listen: %s",
                source_idx + 1,
                len(sources),
                stem_name,
            )
            stem_lyrics = self.transcribe_audio(
                audio_path,
                progress_callback=progress_callback,
            )
            if not stem_lyrics:
                logger.info("  (no vocals detected on this stem)")
                continue
            for item in stem_lyrics:
                ts = float(item["timestamp"])
                if self._is_duplicate_line(item["text"], seen, ts):
                    continue
                seen.append((item["text"], ts))
                all_lyrics.append(item)

        all_lyrics.sort(key=lambda item: item["timestamp"])
        logger.info(
            "Captured %s lyric line(s) across %s stem(s) for %s",
            len(all_lyrics),
            len(sources),
            os.path.basename(project_path),
        )
        return all_lyrics

    def scan_directory(self, directory_path: str, target_daw: str | None = None) -> list[dict]:
        target = normalize_daw_name(target_daw)
        project_files: list[dict] = []
        seen_paths: set[str] = set()

        for root, dirs, files in os.walk(directory_path):
            # macOS GarageBand / Logic bundles are directories.
            for dirname in list(dirs):
                dir_path = os.path.join(root, dirname)
                if not self.is_project_file(dir_path):
                    continue
                daw_type = normalize_daw_name(self.get_daw_type(dir_path))
                if target and daw_type != target:
                    continue
                if dir_path in seen_paths:
                    continue
                seen_paths.add(dir_path)
                file_info = self.get_file_info(dir_path)
                if file_info:
                    project_files.append(file_info)

            for filename in files:
                file_path = os.path.join(root, filename)
                if not self.is_project_file(file_path):
                    continue
                daw_type = normalize_daw_name(self.get_daw_type(file_path))
                if target and daw_type != target:
                    continue
                if file_path in seen_paths:
                    continue
                seen_paths.add(file_path)
                file_info = self.get_file_info(file_path)
                if file_info:
                    project_files.append(file_info)

        return project_files
