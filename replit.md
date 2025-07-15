# Music Project Finder

## Overview

This is a Flask-based web application that helps musicians find their lost music projects by searching through lyrics. The app scans project files from various Digital Audio Workstations (DAWs) like GarageBand, Logic Pro, Ableton Live, and FL Studio, extracts lyrics using speech recognition, and provides a search interface to locate projects based on remembered lyrics.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: Traditional server-side rendering with Flask/Jinja2 templates
- **UI Framework**: Bootstrap 5 with dark theme (Replit-themed)
- **Icons**: Font Awesome 6.4.0
- **Client-side**: Vanilla JavaScript for interactive features (tooltips, popovers, clipboard functionality)
- **Responsive Design**: Mobile-first approach with Bootstrap grid system

### Backend Architecture
- **Framework**: Flask (Python web framework)
- **Database ORM**: SQLAlchemy with Flask-SQLAlchemy
- **Authentication**: Replit Auth with OAuth2 integration using Flask-Dance
- **Session Management**: Flask-Login for user session handling
- **Audio Processing**: Custom audio processor using librosa and speech_recognition libraries
- **File Processing**: python-magic for file type detection, pydub for audio manipulation

### Database Schema
- **Users**: Standard user table with Replit Auth integration (id, email, names, profile_image_url)
- **OAuth**: OAuth token storage for Replit Auth (required for authentication)
- **AudioFile**: Stores metadata about music project files (file_path, file_name, file_size, file_format, daw_type, timestamps)
- **Additional Models**: References to Lyric and ScanHistory models (not fully visible in provided code)

## Key Components

### Authentication System
- **Replit Auth Integration**: Custom OAuth2 implementation with Flask-Dance
- **User Session Storage**: Database-backed OAuth token storage
- **Login Manager**: Flask-Login for session management
- **Access Control**: `@require_login` decorator for protected routes

### Audio Processing Engine
- **File Type Detection**: Supports major DAW project formats (.band, .logicx, .als, .flp, .rpp, etc.)
- **Speech Recognition**: Uses Google's speech recognition API via speech_recognition library
- **Audio Format Support**: Handles common audio formats (WAV, MP3, M4A, AIFF, FLAC, OGG)
- **Batch Processing**: Designed for scanning multiple files with progress tracking

### Search System
- **Lyric-based Search**: Full-text search through extracted lyrics
- **DAW-specific Filtering**: Filter results by specific music software
- **File Metadata**: Displays file information, location, and modification dates

### User Interface
- **Landing Page**: Marketing page for unauthenticated users
- **Dashboard**: Main search interface with DAW selection and lyrics input
- **Search Results**: Table view with file details and actions
- **File Details**: Individual file view with lyrics and metadata
- **Error Handling**: Custom 403, 404, and 500 error pages

## Data Flow

1. **Authentication**: User logs in via Replit Auth OAuth2 flow
2. **File Scanning**: Background process scans default DAW directories for project files
3. **Audio Processing**: Extracts audio from project files and runs speech recognition
4. **Lyric Storage**: Stores extracted lyrics in database linked to audio files
5. **Search**: User selects DAW and enters remembered lyrics
6. **Results**: System performs database search and returns matching projects
7. **File Access**: User can view details and locate files on their system

## External Dependencies

### Audio Processing
- **librosa**: Audio analysis and feature extraction
- **speech_recognition**: Speech-to-text conversion
- **pydub**: Audio file manipulation and format conversion
- **python-magic**: File type detection

### Web Framework
- **Flask**: Core web framework
- **Flask-SQLAlchemy**: Database ORM
- **Flask-Login**: User session management
- **Flask-Dance**: OAuth2 integration
- **Werkzeug**: WSGI utilities and middleware

### Authentication
- **Replit Auth**: OAuth2 provider integration
- **PyJWT**: JSON Web Token handling

### Frontend
- **Bootstrap 5**: CSS framework with dark theme
- **Font Awesome**: Icon library
- **Vanilla JavaScript**: Client-side interactivity

## Deployment Strategy

### Environment Configuration
- **Database**: Uses `DATABASE_URL` environment variable (designed for PostgreSQL)
- **Session Secret**: `SESSION_SECRET` environment variable for Flask sessions
- **WSGI**: Configured for Gunicorn deployment with ProxyFix middleware
- **Connection Pooling**: SQLAlchemy configured with connection pooling and health checks

### Production Considerations
- **Logging**: Comprehensive logging throughout the application
- **Error Handling**: Custom error pages and graceful error handling
- **Security**: ProxyFix middleware for proper HTTPS handling behind reverse proxy
- **Database**: Connection pooling with pre-ping and recycling for reliability

### File System Access
- **Local Storage**: Scans user's local file system for project files
- **Path Handling**: Cross-platform path handling for different operating systems
- **Permissions**: Requires read access to user's music production directories

The application is designed to run on Replit with their authentication system, but can be adapted for other deployment environments with minimal configuration changes.

## Collaboration Setup

### Adding Collaborators (Leila)
To add Leila as a collaborator to this project:

1. **Use Replit's Share Feature**: Click the "Share" button in the top-right corner of the Replit interface
2. **Add Collaborator**: Enter Leila's Replit username or email address
3. **Set Permissions**: Give her "Edit" permissions so she can modify the code
4. **Documentation**: The `DEVELOPER_GUIDE.md` file contains comprehensive information about:
   - Project structure and architecture
   - Key components and how they work
   - Development workflow and common tasks
   - Debugging tips and environment setup

### Getting Started for New Developers
1. Review the `DEVELOPER_GUIDE.md` for technical details
2. Check the workflow console logs for any issues
3. Test the authentication flow by logging in/out
4. Familiarize yourself with the codebase structure
5. Start with small changes to understand the system

### Recent Changes (Date: 2025-07-15)
- Added Replit Auth integration with full OAuth2 flow
- Created landing page for unauthenticated users
- Protected all routes with authentication decorators
- Added user profile management in navigation
- Updated database models to include User and OAuth tables
- Migrated from SQLite to PostgreSQL for production readiness