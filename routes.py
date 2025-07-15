import os
import logging
from flask import render_template, request, redirect, url_for, flash, jsonify, send_file, session
from app import app, db
from models import AudioFile, Lyric, ScanHistory
from audio_processor import AudioProcessor
from replit_auth import require_login, make_replit_blueprint
from flask_login import current_user
from sqlalchemy import or_
import threading
import time

logger = logging.getLogger(__name__)
audio_processor = AudioProcessor()

# Register the Replit Auth blueprint
app.register_blueprint(make_replit_blueprint(), url_prefix="/auth")

# Make session permanent
@app.before_request
def make_session_permanent():
    session.permanent = True

# Global variable to track scanning status
scanning_status = {
    "in_progress": False,
    "total_files": 0,
    "processed_files": 0,
    "current_directory": None,
    "start_time": None
}

@app.route('/')
def index():
    """Home page - shows landing page for logged out users, search form for logged in users"""
    if not current_user.is_authenticated:
        # Show landing page for logged out users
        return render_template('landing.html')
    
    # For logged in users, show the main app
    recent_scans = ScanHistory.query.order_by(ScanHistory.scan_date.desc()).limit(5).all()
    
    # Get stats for the dashboard
    total_files = AudioFile.query.count()
    files_with_lyrics = db.session.query(AudioFile).join(Lyric).distinct().count()
    
    return render_template('index.html', 
                          recent_scans=recent_scans,
                          total_files=total_files,
                          files_with_lyrics=files_with_lyrics,
                          scanning_status=scanning_status)

@app.route('/scan', methods=['POST'])
def scan():
    """Handle directory scan request"""
    directory = request.form.get('directory', '')
    daw_type = request.form.get('daw_type', '')
    
    if not directory:
        flash('Please specify a directory to scan', 'danger')
        return redirect(url_for('index'))
    
    if not os.path.isdir(directory):
        flash(f'Directory not found: {directory}', 'danger')
        return redirect(url_for('index'))
    
    # Check if scan is already in progress
    if scanning_status["in_progress"]:
        flash('A scan is already in progress. Please wait for it to complete.', 'warning')
        return redirect(url_for('index'))
    
    # Create a scan history record
    scan_history = ScanHistory()
    scan_history.directory = directory
    scan_history.status = "in_progress"
    db.session.add(scan_history)
    db.session.commit()
    
    # Start the scan in a background thread
    scan_thread = threading.Thread(target=scan_directory_thread, 
                                  args=(directory, scan_history.id, daw_type))
    scan_thread.daemon = True
    scan_thread.start()
    
    flash(f'Started scanning {directory} for {daw_type or "all DAW"} projects', 'info')
    return redirect(url_for('index'))

def scan_directory_thread(directory, scan_history_id, daw_type=None):
    """Background thread for scanning directory for project files
    
    Args:
        directory: Directory to scan
        scan_history_id: ID of the scan history record
        daw_type: Optional DAW type to filter projects by
    """
    global scanning_status
    
    logger.info(f"Started scanning directory: {directory} for {daw_type} projects")
    
    scanning_status["in_progress"] = True
    scanning_status["current_directory"] = directory
    scanning_status["processed_files"] = 0
    scanning_status["start_time"] = time.time()
    
    try:
        # Get all project files in the directory
        project_files = audio_processor.scan_directory(directory, daw_type)
        scanning_status["total_files"] = len(project_files)
        
        files_with_lyrics = 0
        
        # Process each project file
        for idx, file_info in enumerate(project_files):
            try:
                # Check if the file is already in the database
                existing_file = AudioFile.query.filter_by(file_path=file_info['file_path']).first()
                
                if existing_file:
                    # Update existing file info
                    for key, value in file_info.items():
                        setattr(existing_file, key, value)
                    audio_file = existing_file
                else:
                    # Create a new AudioFile record
                    audio_file = AudioFile(**file_info)
                    db.session.add(audio_file)
                
                db.session.commit()
                
                # Extract lyrics - for future development, we might need a different approach
                # for extracting lyrics from project files vs audio files
                lyrics_data = audio_processor.extract_lyrics(file_info['file_path'])
                
                if lyrics_data:
                    # Clear existing lyrics
                    if existing_file:
                        Lyric.query.filter_by(audio_file_id=audio_file.id).delete()
                    
                    # Add new lyrics
                    for lyric_info in lyrics_data:
                        lyric = Lyric()
                        lyric.text = lyric_info['text']
                        lyric.confidence = lyric_info['confidence']
                        lyric.timestamp = lyric_info['timestamp']
                        lyric.audio_file_id = audio_file.id
                        db.session.add(lyric)
                    
                    files_with_lyrics += 1
                
                db.session.commit()
                
                # Update status
                scanning_status["processed_files"] = idx + 1
                
            except Exception as e:
                logger.error(f"Error processing file {file_info['file_path']}: {e}")
                db.session.rollback()
        
        # Update scan history record
        scan_history = ScanHistory.query.get(scan_history_id)
        if scan_history:
            scan_history.status = "completed"
            scan_history.files_scanned = len(project_files)
            scan_history.files_with_lyrics = files_with_lyrics
            db.session.commit()
        
    except Exception as e:
        logger.error(f"Error during directory scan: {e}")
        
        # Update scan history record with error
        scan_history = ScanHistory.query.get(scan_history_id)
        if scan_history:
            scan_history.status = "failed"
            scan_history.error_message = str(e)
            db.session.commit()
    
    finally:
        # Reset scanning status
        scanning_status["in_progress"] = False
        scanning_status["current_directory"] = None

@app.route('/scan_status')
def get_scan_status():
    """Return the current scanning status as JSON"""
    return jsonify(scanning_status)

@app.route('/search')
@require_login
def search_form():
    """Display the search form"""
    return render_template('search.html')

def get_default_search_paths_for_daw(daw_type):
    """Return a list of likely directories to search based on the DAW type"""
    # Platform-specific paths
    is_windows = os.name == 'nt'
    home_dir = os.path.expanduser('~')
    
    default_paths = []
    music_dir = os.path.join(home_dir, 'Music' if not is_windows else 'Music')
    documents_dir = os.path.join(home_dir, 'Documents' if not is_windows else 'Documents')
    
    # Define paths for each DAW type
    if daw_type == "GarageBand":
        default_paths = [
            os.path.join(music_dir, 'GarageBand'),
            os.path.join(documents_dir, 'GarageBand')
        ]
    elif daw_type == "Logic Pro":
        default_paths = [
            os.path.join(music_dir, 'Logic'),
            os.path.join(documents_dir, 'Logic')
        ]
    elif daw_type == "Ableton Live":
        default_paths = [
            os.path.join(music_dir, 'Ableton'),
            os.path.join(documents_dir, 'Ableton'),
            os.path.join(home_dir, 'Ableton Projects')
        ]
    elif daw_type == "FL Studio":
        if is_windows:
            default_paths = [
                os.path.join(documents_dir, 'Image-Line', 'FL Studio', 'Projects'),
                os.path.join(music_dir, 'FL Studio Projects')
            ]
        else:
            default_paths = [
                os.path.join(documents_dir, 'FL Studio', 'Projects'),
                os.path.join(music_dir, 'FL Studio Projects')
            ]
    elif daw_type == "Pro Tools":
        default_paths = [
            os.path.join(documents_dir, 'Pro Tools Projects'),
            os.path.join(music_dir, 'Pro Tools Projects')
        ]
    elif daw_type == "Cubase":
        default_paths = [
            os.path.join(documents_dir, 'Steinberg', 'Cubase'),
            os.path.join(music_dir, 'Cubase Projects')
        ]
    elif daw_type == "REAPER":
        default_paths = [
            os.path.join(documents_dir, 'REAPER Media'),
            os.path.join(music_dir, 'REAPER Media')
        ]
    else:
        # Generic paths for other DAWs
        default_paths = [
            music_dir,
            documents_dir,
            home_dir
        ]
    
    # Add some common locations
    default_paths.extend([
        os.path.join(documents_dir, 'Music Projects'),
        os.path.join(music_dir, 'Projects'),
    ])
    
    # Filter to only directories that exist
    return [path for path in default_paths if os.path.isdir(path)]

@app.route('/search/results')
@require_login
def search_results():
    """Search for lyrics and return results"""
    query = request.args.get('query', '')
    daw_type = request.args.get('daw_type', '')
    
    if not query or not daw_type:
        flash('Please select your music software and enter lyrics to search for', 'warning')
        return redirect(url_for('index'))
    
    # Get default directories to search based on the DAW type
    search_directories = get_default_search_paths_for_daw(daw_type)
    
    if not search_directories:
        # If no specific directories found, search common music locations
        home_dir = os.path.expanduser('~')
        search_directories = [
            os.path.join(home_dir, 'Music'),
            os.path.join(home_dir, 'Documents'),
        ]
    
    # Only scan if not already scanning
    if not scanning_status["in_progress"]:
        for directory in search_directories:
            # Create a scan history record
            scan_history = ScanHistory()
            scan_history.directory = directory
            scan_history.status = "in_progress"
            db.session.add(scan_history)
            db.session.commit()
            
            # Start the scan in a background thread
            scan_thread = threading.Thread(target=scan_directory_thread, 
                                         args=(directory, scan_history.id, daw_type))
            scan_thread.daemon = True
            scan_thread.start()
            
            flash(f'Searching {directory} for {daw_type} projects...', 'info')
    
    # Build the query
    query_obj = db.session.query(AudioFile).join(Lyric).filter(Lyric.text.ilike(f'%{query}%'))
    
    # Filter by DAW type if specified
    if daw_type:
        query_obj = query_obj.filter(AudioFile.daw_type == daw_type)
    
    # Get distinct results
    results = query_obj.distinct().all()
    
    return render_template('results.html', results=results, query=query, daw_type=daw_type)

@app.route('/file/<int:file_id>')
@require_login
def file_details(file_id):
    """Show details for a specific file"""
    audio_file = AudioFile.query.get_or_404(file_id)
    lyrics = Lyric.query.filter_by(audio_file_id=file_id).all()
    
    return render_template('file_details.html', file=audio_file, lyrics=lyrics)

@app.route('/preview/<int:file_id>')
@require_login
def preview_file(file_id):
    """Stream an audio file for preview"""
    audio_file = AudioFile.query.get_or_404(file_id)
    
    if not os.path.exists(audio_file.file_path):
        flash('File not found on disk', 'danger')
        return redirect(url_for('search_form'))
    
    return send_file(audio_file.file_path)

@app.route('/clear_database', methods=['POST'])
@require_login
def clear_database():
    """Clear all data from the database"""
    try:
        Lyric.query.delete()
        AudioFile.query.delete()
        ScanHistory.query.delete()
        db.session.commit()
        flash('Database cleared successfully', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error clearing database: {str(e)}', 'danger')
    
    return redirect(url_for('index'))

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e):
    return render_template('500.html'), 500
