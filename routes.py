import os
import logging
from flask import render_template, request, redirect, url_for, flash, jsonify, send_file
from app import app, db
from models import AudioFile, Lyric, ScanHistory
from audio_processor import AudioProcessor
from sqlalchemy import or_
import threading
import time

logger = logging.getLogger(__name__)
audio_processor = AudioProcessor()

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
    """Home page with scan form and recent scan history"""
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
def search_form():
    """Display the search form"""
    return render_template('search.html')

@app.route('/search/results')
def search_results():
    """Search for lyrics and return results"""
    query = request.args.get('query', '')
    directory = request.args.get('directory', '')
    daw_type = request.args.get('daw_type', '')
    
    if not query:
        return render_template('results.html', results=[], query='')
    
    # If a directory was provided, scan it first
    if directory:
        if not os.path.isdir(directory):
            flash(f'Directory not found: {directory}', 'danger')
        else:
            # Only scan if not already scanning
            if not scanning_status["in_progress"]:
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
    
    # Build the query
    query_obj = db.session.query(AudioFile).join(Lyric).filter(Lyric.text.ilike(f'%{query}%'))
    
    # Filter by DAW type if specified
    if daw_type:
        query_obj = query_obj.filter(AudioFile.daw_type == daw_type)
    
    # Get distinct results
    results = query_obj.distinct().all()
    
    return render_template('results.html', results=results, query=query, daw_type=daw_type)

@app.route('/file/<int:file_id>')
def file_details(file_id):
    """Show details for a specific file"""
    audio_file = AudioFile.query.get_or_404(file_id)
    lyrics = Lyric.query.filter_by(audio_file_id=file_id).all()
    
    return render_template('file_details.html', file=audio_file, lyrics=lyrics)

@app.route('/preview/<int:file_id>')
def preview_file(file_id):
    """Stream an audio file for preview"""
    audio_file = AudioFile.query.get_or_404(file_id)
    
    if not os.path.exists(audio_file.file_path):
        flash('File not found on disk', 'danger')
        return redirect(url_for('search_form'))
    
    return send_file(audio_file.file_path)

@app.route('/clear_database', methods=['POST'])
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
