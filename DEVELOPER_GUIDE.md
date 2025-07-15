# Developer Guide - Music Project Finder

## Project Overview
A Flask web application that helps music producers find lost project files by searching for lyrics they remember. The app supports multiple Digital Audio Workstations (DAWs) and uses Replit Auth for user authentication.

## Key Features
- **User Authentication**: Replit Auth integration with user profiles
- **Smart Search**: Automatically determines search locations based on selected DAW
- **Lyric Extraction**: Uses speech recognition to extract lyrics from audio files
- **Multi-DAW Support**: GarageBand, Logic Pro, FL Studio, Ableton Live, and more
- **Background Processing**: Threaded scanning for better user experience

## Project Structure

### Core Files
- `app.py` - Flask application setup and database configuration
- `main.py` - Application entry point
- `models.py` - Database models (User, OAuth, AudioFile, Lyric, ScanHistory)
- `routes.py` - All application routes and request handlers
- `replit_auth.py` - Replit authentication configuration
- `audio_processor.py` - Audio file processing and lyric extraction

### Templates
- `landing.html` - Landing page for logged-out users
- `index.html` - Main search interface for logged-in users
- `results.html` - Search results display
- `file_details.html` - Individual file details
- `layout.html` - Base template with navigation and auth UI

### Static Files
- `static/css/custom.css` - Custom styles
- `static/js/main.js` - JavaScript functionality

## Technology Stack
- **Backend**: Flask, SQLAlchemy, PostgreSQL
- **Authentication**: Replit Auth (OAuth2)
- **Audio Processing**: librosa, speechrecognition, pydub
- **Frontend**: Bootstrap 5 (Replit dark theme), Font Awesome
- **Deployment**: Gunicorn on Replit

## Database Schema

### Users Table
- Stores user authentication data from Replit Auth
- Fields: id, email, first_name, last_name, profile_image_url

### AudioFile Table
- Stores information about discovered project files
- Fields: file_path, file_name, file_size, file_format, daw_type, date_added

### Lyric Table
- Stores extracted lyrics with confidence scores
- Links to AudioFile via foreign key
- Fields: text, confidence, timestamp, audio_file_id

### ScanHistory Table
- Tracks scanning operations and their status
- Fields: directory, scan_date, files_scanned, status, error_message

## Key Components

### Authentication Flow
1. Landing page shows for logged-out users
2. "Get Started" button redirects to Replit Auth
3. After login, users see the main search interface
4. All search/file routes are protected with `@require_login`

### Search Process
1. User selects DAW type and enters lyrics
2. App automatically determines search directories based on DAW
3. Background thread scans directories for project files
4. Speech recognition extracts lyrics from audio files
5. Results are stored in database and displayed

### Audio Processing
- Supports multiple file formats (MP3, WAV, FLAC, etc.)
- Converts audio to WAV for speech recognition
- Extracts lyrics with confidence scores
- Handles different DAW project file types

## Development Workflow

### Running the Application
```bash
# The app runs automatically with Gunicorn
# Check the "Start application" workflow status
```

### Database Operations
- Uses PostgreSQL with SQLAlchemy ORM
- Tables are created automatically on startup
- No manual migrations needed - uses `db.create_all()`

### Adding New DAW Support
1. Update `get_default_search_paths_for_daw()` in routes.py
2. Add file extension handling in `audio_processor.py`
3. Update the landing page with new DAW information

### Testing Authentication
- Use Replit's built-in auth system
- Test login/logout flows
- Verify route protection works correctly

## Common Tasks

### Adding New Routes
1. Add route function to `routes.py`
2. Add `@require_login` decorator for protected routes
3. Create corresponding template if needed

### Modifying Search Logic
- Update `search_results()` function in routes.py
- Modify database queries in the search logic
- Test with different DAW types and search terms

### UI Changes
- Bootstrap 5 classes for styling
- Replit dark theme CSS variables
- Font Awesome icons for UI elements

## Environment Variables
- `SESSION_SECRET` - Flask session secret
- `DATABASE_URL` - PostgreSQL connection string
- `REPL_ID` - Replit application ID (auto-set)

## Debugging Tips
- Check workflow console logs for errors
- Use `logging.basicConfig(level=logging.DEBUG)` for detailed logs
- Test authentication flow in incognito/private browsing
- Verify database connections with PostgreSQL tools

## Future Enhancements
- Add support for more DAW types
- Implement fuzzy search for lyrics
- Add audio preview functionality
- Batch processing for large directories
- Export search results