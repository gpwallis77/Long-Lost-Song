from __future__ import annotations

import os
import re
import logging
import shutil
import threading
import time

from flask import (
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    send_file,
    session,
)
from flask_login import current_user
from sqlalchemy import or_

from app import app, db
from audio_processor import AudioProcessor, normalize_daw_name
from config import LOCAL_MODE, TRANSCRIPTION_VERSION
from models import AudioFile, Lyric, ScanHistory
from replit_auth import require_login, make_replit_blueprint

logger = logging.getLogger(__name__)
audio_processor = AudioProcessor()

replit_blueprint = make_replit_blueprint()
if replit_blueprint is not None:
    app.register_blueprint(replit_blueprint, url_prefix="/auth")


@app.before_request
def make_session_permanent():
    session.permanent = True


scanning_status = {
    "in_progress": False,
    "total_files": 0,
    "processed_files": 0,
    "current_directory": None,
    "current_file": None,
    "current_stem": None,
    "stem_index": 0,
    "stem_total": 0,
    "chunk_index": 0,
    "chunk_total": 0,
    "phase": "idle",
    "start_time": None,
}


def _reset_stem_progress() -> None:
    scanning_status["current_stem"] = None
    scanning_status["stem_index"] = 0
    scanning_status["stem_total"] = 0
    scanning_status["chunk_index"] = 0
    scanning_status["chunk_total"] = 0


def _progress_callback(**kwargs) -> None:
    scanning_status.update(kwargs)

_TRANSCRIPTION_VERSION_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "instance",
    "transcription_version.txt",
)


def _stored_transcription_version() -> int:
    try:
        with open(_TRANSCRIPTION_VERSION_FILE, encoding="utf-8") as handle:
            return int(handle.read().strip())
    except (OSError, ValueError):
        return 0


def _mark_transcription_version_current() -> None:
    os.makedirs(os.path.dirname(_TRANSCRIPTION_VERSION_FILE), exist_ok=True)
    with open(_TRANSCRIPTION_VERSION_FILE, "w", encoding="utf-8") as handle:
        handle.write(str(TRANSCRIPTION_VERSION))


def _should_retranscribe(audio_file: AudioFile, project_path: str) -> bool:
    """Re-run Whisper when lyrics are missing, incomplete, or transcription logic upgraded."""
    if _stored_transcription_version() < TRANSCRIPTION_VERSION:
        return True
    if not audio_file.lyrics:
        return True
    existing_lyrics = [
        {"text": lyric.text, "timestamp": lyric.timestamp}
        for lyric in audio_file.lyrics
    ]
    duration_sec = audio_processor.estimate_source_duration_sec(project_path)
    return audio_processor.lyrics_look_incomplete(existing_lyrics, duration_sec)


# Common words speech-to-text often inserts — matching these alone causes false hits.
_STOP_WORDS = {
    "the", "and", "with", "you", "your", "that", "this", "from", "have", "has",
    "are", "was", "were", "for", "not", "but", "out", "all", "can", "how", "its",
    "may", "new", "now", "old", "see", "way", "who", "did", "get", "let", "say",
    "she", "too", "use", "on", "in", "at", "to", "of", "is", "it", "be", "as",
    "or", "if", "so", "do", "go", "no", "up", "my", "me", "we", "he", "they",
    "them", "then", "than", "when", "what", "where", "there", "here", "just",
    "like", "know", "come", "down", "over", "into", "about", "live", "yeah",
    "oh", "ah", "um", "uh", "hey", "man", "boy", "girl", "got", "one", "two",
}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s']", " ", text.lower())).strip()


def _normalize_query(query: str) -> str:
    q = _normalize_text(query)
    q = q.replace("sea shells", "seashells")
    q = q.replace("sea shell", "seashells")
    return q


def _significant_words(query: str) -> list[str]:
    cleaned = _normalize_query(query)
    words = [w for w in cleaned.split() if len(w) > 2 and w not in _STOP_WORDS]
    return words


def _word_variants(word: str) -> set[str]:
    """Spelling and speech-to-text variants for a search word."""
    variants = {word}
    pairs = {
        "kneck": {"neck", "kneck"},
        "neck": {"neck", "kneck"},
        "beaches": {"beaches", "beach"},
        "beach": {"beaches", "beach"},
        "seashells": {"seashells", "sea shells", "shells", "shell"},
        "shells": {"shells", "shell", "seashells", "sea shells"},
        "shell": {"shell", "shells", "seashells"},
    }
    if word in pairs:
        variants |= pairs[word]
    return variants


def _word_in_text(word: str, text: str) -> bool:
    for variant in _word_variants(word):
        if variant in text:
            return True
    for token in text.split():
        if len(word) >= 4 and len(token) >= 4:
            if token.startswith(word[:4]) or word.startswith(token[:4]):
                return True
    return False


def _distinctive_words(query: str) -> list[str]:
    return [w for w in _significant_words(query) if len(w) >= 4]


def _phrase_order_bonus(query_words: list[str], text: str) -> int:
    """Bonus when key words appear in order and near each other in the transcript."""
    if len(query_words) < 2:
        return 0

    positions = []
    for word in query_words:
        found = []
        for variant in _word_variants(word):
            start = 0
            while True:
                idx = text.find(variant, start)
                if idx == -1:
                    break
                found.append(idx)
                start = idx + 1
        if not found:
            return 0
        positions.append(min(found))

    if positions != sorted(positions):
        return 5

    span = max(positions) - min(positions)
    if span <= 100:
        return 40
    if span <= 250:
        return 20
    return 8


def _match_words_in_order(words: list[str], text: str) -> list[str]:
    """Return the longest prefix of words that appear in order in the transcript."""
    pos = 0
    matched = []
    for word in words:
        hit = False
        for variant in sorted(_word_variants(word), key=len, reverse=True):
            idx = text.find(variant, pos)
            if idx != -1:
                matched.append(word)
                pos = idx + len(variant)
                hit = True
                break
        if not hit:
            break
    return matched


def _best_subphrase_match(significant: list[str], text: str) -> list[str]:
    """Find the longest group of query words that appear in order in the song."""
    best: list[str] = []
    for start in range(len(significant)):
        for end in range(len(significant), start, -1):
            sub = significant[start:end]
            if len(sub) < 2:
                continue
            ordered = _match_words_in_order(sub, text)
            if len(ordered) >= 2 and len(ordered) > len(best):
                best = ordered
        if len(best) >= len(significant) - start:
            break
    return best


def _required_word_matches(word_count: int) -> int:
    if word_count >= 3:
        return 2
    if word_count == 2:
        return 2
    return 1


def _score_project_match(query: str, combined_text: str) -> dict | None:
    """Same word-matching logic as the 'What the app heard' page."""
    search_words = _significant_words(query)
    if not search_words:
        return None

    text = _normalize_text(combined_text)
    if not text:
        return None

    phrase_compact = _normalize_query(query).replace(" ", "")
    text_compact = text.replace(" ", "")
    if len(phrase_compact) >= 12 and phrase_compact in text_compact:
        return {
            "score": 200,
            "matched_words": search_words,
            "heard_snippet": combined_text[:500],
            "match_quality": f"Full phrase ({len(search_words)} words)",
        }

    matched = [w for w in search_words if _word_in_text(w, text)]
    needed = _required_word_matches(len(search_words))
    if len(matched) < needed:
        return None

    order_bonus = _phrase_order_bonus(matched, text) if len(matched) >= 2 else 0
    in_order = _best_subphrase_match(matched, text)
    phrase_bonus = len(in_order) * 15 if len(in_order) >= 2 else 0

    return {
        "score": len(matched) * 30 + order_bonus + phrase_bonus,
        "matched_words": matched,
        "heard_snippet": combined_text[:500],
        "match_quality": f"{len(matched)}/{len(search_words)} words",
    }


def _query_audio_files(query: str, daw_type: str | None):
    normalized = normalize_daw_name(daw_type)
    files = AudioFile.query
    if normalized:
        files = files.filter(
            or_(
                AudioFile.daw_type == normalized,
                AudioFile.daw_type.ilike(f"{normalized}%"),
            )
        )
    return files


def find_matching_projects(
    query: str,
    daw_type: str | None,
    with_details: bool = False,
    *,
    use_daw_filter: bool = True,
):
    """Find projects whose transcripts contain the search words."""
    files = _query_audio_files(query, daw_type if use_daw_filter else None)

    results = []
    for audio_file in files.all():
        if not audio_file.lyrics:
            continue
        combined = " ".join(lyric.text for lyric in audio_file.lyrics)
        match_info = _score_project_match(query, combined)
        if not match_info:
            continue
        if with_details:
            results.append({
                "file": audio_file,
                "score": match_info["score"],
                "matched_words": match_info["matched_words"],
                "heard_snippet": match_info["heard_snippet"],
                "match_quality": match_info.get("match_quality", ""),
            })
        else:
            results.append(audio_file)

    if with_details:
        results.sort(key=lambda item: item["score"], reverse=True)

    if not results and use_daw_filter and daw_type:
        return find_matching_projects(
            query, daw_type, with_details, use_daw_filter=False
        )

    return results


def get_index_stats():
    total = AudioFile.query.count()
    with_lyrics = (
        db.session.query(AudioFile).join(Lyric).distinct().count()
    )
    return {"total": total, "with_lyrics": with_lyrics}


@app.route("/")
def index():
    if not LOCAL_MODE and not current_user.is_authenticated:
        return render_template("landing.html")

    recent_scans = ScanHistory.query.order_by(ScanHistory.scan_date.desc()).limit(5).all()
    total_files = AudioFile.query.count()
    files_with_lyrics = db.session.query(AudioFile).join(Lyric).distinct().count()

    return render_template(
        "index.html",
        recent_scans=recent_scans,
        total_files=total_files,
        files_with_lyrics=files_with_lyrics,
        scanning_status=scanning_status,
        local_mode=LOCAL_MODE,
    )


@app.route("/scan", methods=["POST"])
@require_login
def scan():
    directory = request.form.get("directory", "").strip()
    daw_type = request.form.get("daw_type", "")

    if not directory:
        flash("Please specify a directory to scan", "danger")
        return redirect(url_for("index"))

    if not os.path.isdir(directory):
        flash(f"Directory not found: {directory}", "danger")
        return redirect(url_for("index"))

    if scanning_status["in_progress"]:
        flash("A scan is already in progress. Please wait for it to complete.", "warning")
        return redirect(url_for("index"))

    scan_history = ScanHistory(directory=directory, status="in_progress")
    db.session.add(scan_history)
    db.session.commit()

    scanning_status["in_progress"] = True
    scan_thread = threading.Thread(
        target=scan_directory_thread,
        args=(directory, scan_history.id, daw_type or None),
        daemon=True,
    )
    scan_thread.start()

    flash(f"Started scanning {directory} for {daw_type or 'all DAW'} projects", "info")
    return redirect(url_for("index"))


def scan_directories_thread(
    directories, scan_history_id, daw_type=None, search_query=None
):
    with app.app_context():
        global scanning_status

        scanning_status["processed_files"] = 0
        scanning_status["start_time"] = time.time()
        scanning_status["total_files"] = 0
        scanning_status["phase"] = "discovering"
        scanning_status["current_file"] = None
        _reset_stem_progress()

        all_projects = []
        for directory in directories:
            logger.info("Discovering projects in %s", directory)
            scanning_status["current_directory"] = directory
            all_projects.extend(audio_processor.scan_directory(directory, daw_type))

        scanning_status["total_files"] = len(all_projects)
        scanning_status["phase"] = "transcribing"
        files_with_lyrics = 0

        try:
            for idx, file_info in enumerate(all_projects):
                try:
                    scanning_status["current_file"] = file_info["file_name"]
                    _reset_stem_progress()

                    existing_file = AudioFile.query.filter_by(
                        file_path=file_info["file_path"]
                    ).first()

                    if existing_file:
                        for key, value in file_info.items():
                            setattr(existing_file, key, value)
                        audio_file = existing_file
                    else:
                        audio_file = AudioFile(**file_info)
                        db.session.add(audio_file)

                    db.session.commit()

                    skip_transcribe = False
                    if existing_file and Lyric.query.filter_by(
                        audio_file_id=audio_file.id
                    ).first():
                        stored_mtime = existing_file.date_modified
                        new_mtime = file_info.get("date_modified")
                        unchanged = stored_mtime and new_mtime and stored_mtime >= new_mtime
                        if unchanged and not _should_retranscribe(
                            audio_file, file_info["file_path"]
                        ):
                            skip_transcribe = True
                            logger.info("Skipping (already indexed): %s", file_info["file_name"])
                        elif unchanged:
                            logger.info(
                                "Re-transcribing %s (incomplete or upgraded transcription)",
                                file_info["file_name"],
                            )

                    if skip_transcribe:
                        scanning_status["processed_files"] = idx + 1
                        continue

                    lyrics_data = audio_processor.extract_lyrics(
                        file_info["file_path"],
                        progress_callback=_progress_callback,
                    )

                    if lyrics_data:
                        if existing_file:
                            Lyric.query.filter_by(audio_file_id=audio_file.id).delete()

                        for lyric_info in lyrics_data:
                            lyric = Lyric(
                                text=lyric_info["text"],
                                confidence=lyric_info["confidence"],
                                timestamp=lyric_info["timestamp"],
                                audio_file_id=audio_file.id,
                            )
                            db.session.add(lyric)

                        files_with_lyrics += 1

                    db.session.commit()
                    scanning_status["processed_files"] = idx + 1

                except Exception as e:
                    logger.error("Error processing %s: %s", file_info["file_path"], e)
                    db.session.rollback()
                    scanning_status["processed_files"] = idx + 1

            scan_history = ScanHistory.query.get(scan_history_id)
            if scan_history:
                scan_history.status = "completed"
                scan_history.files_scanned = len(all_projects)
                scan_history.files_with_lyrics = files_with_lyrics
                db.session.commit()
            _mark_transcription_version_current()

        except Exception as e:
            logger.error("Error during directory scan: %s", e)
            scan_history = ScanHistory.query.get(scan_history_id)
            if scan_history:
                scan_history.status = "failed"
                scan_history.error_message = str(e)
                db.session.commit()
        finally:
            scanning_status["in_progress"] = False
            scanning_status["current_directory"] = None
            scanning_status["current_file"] = None
            _reset_stem_progress()
            scanning_status["phase"] = "idle"


def scan_directory_thread(directory, scan_history_id, daw_type=None):
    scan_directories_thread([directory], scan_history_id, daw_type)


@app.route("/scan_status")
def get_scan_status():
    data = dict(scanning_status)
    data["scanning"] = scanning_status["in_progress"]
    return jsonify(data)


@app.route("/search")
@require_login
def search_form():
    return redirect(url_for("index"))


# DAW-only folders — never scan all of ~/Music (macOS treats that as Apple Music / media library).
_DAW_SEARCH_PATHS: dict[str, list[str]] = {
    "GarageBand": [
        "~/Music/GarageBand",
        "~/Documents/GarageBand",
        "~/Library/Audio/GarageBand",
        "~/Music/Audio Music Apps/GarageBand",
    ],
    "Logic Pro": [
        "~/Music/Logic",
        "~/Documents/Logic",
        "~/Music/Audio Music Apps/Logic",
    ],
    "Ableton Live": [
        "~/Music/Ableton",
        "~/Documents/Ableton",
        "~/Ableton Projects",
    ],
    "FL Studio": [
        "~/Documents/FL Studio/Projects",
        "~/Documents/Image-Line/FL Studio/Projects",
        "~/Music/FL Studio Projects",
    ],
    "Pro Tools": [
        "~/Documents/Pro Tools Projects",
        "~/Music/Pro Tools Projects",
    ],
    "Cubase": [
        "~/Documents/Steinberg/Cubase",
        "~/Music/Cubase Projects",
    ],
    "REAPER": [
        "~/Documents/REAPER Media",
        "~/Music/REAPER Media",
    ],
    "Reason": [
        "~/Music/Reason",
        "~/Documents/Reason",
    ],
    "Studio One": [
        "~/Music/Studio One",
        "~/Documents/Studio One",
    ],
    "Bitwig Studio": [
        "~/Music/Bitwig Studio",
        "~/Documents/Bitwig Studio",
    ],
    "Adobe Audition": [
        "~/Documents/Adobe/Audition",
        "~/Music/Adobe Audition",
    ],
}


def _expand_daw_paths(path_templates: list[str]) -> list[str]:
    return [
        os.path.expanduser(path)
        for path in dict.fromkeys(path_templates)
    ]


def get_default_search_paths_for_daw(daw_type):
    home_dir = os.path.expanduser("~")
    documents_dir = os.path.join(home_dir, "Documents")
    music_projects = os.path.join(documents_dir, "Music Projects")

    if daw_type in _DAW_SEARCH_PATHS:
        default_paths = _expand_daw_paths(_DAW_SEARCH_PATHS[daw_type])
    else:
        # Unknown DAW: union of all known DAW folders (still never all of ~/Music).
        all_templates: list[str] = []
        for templates in _DAW_SEARCH_PATHS.values():
            all_templates.extend(templates)
        default_paths = _expand_daw_paths(all_templates)

    default_paths.append(music_projects)
    return [path for path in dict.fromkeys(default_paths) if os.path.isdir(path)]


def start_search_scans(
    daw_type: str,
    extra_directory: str | None = None,
    search_query: str | None = None,
):
    # If user gave a folder, ONLY scan that folder (much faster).
    if extra_directory and os.path.isdir(extra_directory):
        search_directories = [extra_directory]
    else:
        search_directories = get_default_search_paths_for_daw(daw_type)

    if not search_directories:
        home_dir = os.path.expanduser("~")
        search_directories = [
            p for p in (
                os.path.join(home_dir, "Music"),
                os.path.join(home_dir, "Documents"),
            )
            if os.path.isdir(p)
        ]

    if not search_directories:
        logger.warning("No DAW project folders found for %s", daw_type)
        return

    if scanning_status["in_progress"]:
        return

    scanning_status["in_progress"] = True

    scan_history = ScanHistory(
        directory="; ".join(search_directories),
        status="in_progress",
    )
    db.session.add(scan_history)
    db.session.commit()

    scan_thread = threading.Thread(
        target=scan_directories_thread,
        args=(search_directories, scan_history.id, daw_type, search_query),
        daemon=True,
    )
    scan_thread.start()
    logger.info("Started background scan in: %s", search_directories)


@app.route("/search/results")
@require_login
def search_results():
    query = request.args.get("query", "").strip()
    daw_type = request.args.get("daw_type", "").strip()
    extra_directory = request.args.get("extra_directory", "").strip()

    if not query or not daw_type:
        flash("Please select your music software and enter lyrics to search for", "warning")
        return redirect(url_for("index"))

    if request.args.get("format") != "json":
        start_search_scans(daw_type, extra_directory or None, search_query=query)

    match_results = find_matching_projects(query, daw_type, with_details=True)
    scanning = scanning_status["in_progress"]

    if request.args.get("format") == "json":
        stats = get_index_stats()
        processed = scanning_status["processed_files"]
        total = scanning_status["total_files"]
        return jsonify({
            "scanning": scanning,
            "processed_files": processed,
            "total_files": total,
            "current_directory": scanning_status["current_directory"],
            "current_file": scanning_status["current_file"],
            "current_stem": scanning_status["current_stem"],
            "stem_index": scanning_status["stem_index"],
            "stem_total": scanning_status["stem_total"],
            "chunk_index": scanning_status["chunk_index"],
            "chunk_total": scanning_status["chunk_total"],
            "phase": scanning_status["phase"],
            "scan_finished": not scanning and total > 0,
            "scan_incomplete": not scanning and total > 0 and processed < total,
            "index_stats": stats,
            "results": [
                {
                    "id": item["file"].id,
                    "file_name": item["file"].file_name,
                    "file_path": item["file"].file_path,
                    "daw_type": item["file"].daw_type,
                    "file_format": item["file"].file_format,
                    "date_modified": item["file"].date_modified.isoformat()
                    if item["file"].date_modified else None,
                    "matched_words": item["matched_words"],
                    "heard_snippet": item["heard_snippet"],
                    "match_quality": item.get("match_quality", ""),
                }
                for item in match_results
            ],
        })

    stats = get_index_stats()

    return render_template(
        "results.html",
        match_results=match_results,
        query=query,
        daw_type=daw_type,
        scanning=scanning,
        extra_directory=extra_directory,
        show_progress=True,
        index_stats=stats,
        ffmpeg_installed=bool(shutil.which("ffmpeg")),
    )


@app.route("/indexed")
@require_login
def browse_indexed():
    """Show transcribed text so the user can see what was actually captured."""
    stats = get_index_stats()
    filter_query = request.args.get("q", "").strip()
    search_words = _significant_words(filter_query) if filter_query else []

    projects = []
    for audio_file in AudioFile.query.order_by(AudioFile.file_name).all():
        lyrics = Lyric.query.filter_by(audio_file_id=audio_file.id).all()
        preview = " ".join(lyric.text for lyric in lyrics)[:3000]
        preview_lower = preview.lower()

        word_hits = 0
        if search_words:
            word_hits = sum(1 for w in search_words if _word_in_text(w, preview_lower))

        projects.append({
            "id": audio_file.id,
            "file_name": audio_file.file_name,
            "file_path": audio_file.file_path,
            "preview": preview,
            "word_hits": word_hits,
        })

    if search_words:
        projects = [p for p in projects if p["word_hits"] > 0]
        projects.sort(key=lambda p: p["word_hits"], reverse=True)

    return render_template(
        "indexed.html",
        projects=projects,
        stats=stats,
        filter_query=filter_query,
        search_words=search_words,
    )


@app.route("/file/<int:file_id>")
@require_login
def file_details(file_id):
    audio_file = AudioFile.query.get_or_404(file_id)
    lyrics = Lyric.query.filter_by(audio_file_id=file_id).all()
    preview_tracks = audio_processor.list_preview_tracks(audio_file.file_path)
    return render_template(
        "file_details.html",
        file=audio_file,
        lyrics=lyrics,
        preview_tracks=preview_tracks,
    )


@app.route("/preview/<int:file_id>")
@require_login
def preview_file(file_id):
    audio_file = AudioFile.query.get_or_404(file_id)
    track_index = request.args.get("track", 0, type=int)

    preview_path = audio_processor.resolve_preview_audio(
        audio_file.file_path, track_index
    )
    if not preview_path or not os.path.isfile(preview_path):
        return "No playable audio found in this project.", 404

    mime = audio_processor.mime_type_for_path(preview_path)
    return send_file(
        preview_path,
        mimetype=mime,
        conditional=True,
        download_name=os.path.basename(preview_path),
    )


@app.route("/clear_database", methods=["POST"])
@require_login
def clear_database():
    try:
        Lyric.query.delete()
        AudioFile.query.delete()
        ScanHistory.query.delete()
        db.session.commit()
        flash("Database cleared successfully", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error clearing database: {str(e)}", "danger")

    return redirect(url_for("index"))


@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("500.html"), 500
