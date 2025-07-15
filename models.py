from app import db
from datetime import datetime
from flask_dance.consumer.storage.sqla import OAuthConsumerMixin
from flask_login import UserMixin
from sqlalchemy import UniqueConstraint


# (IMPORTANT) This table is mandatory for Replit Auth, don't drop it.
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.String, primary_key=True)
    email = db.Column(db.String, unique=True, nullable=True)
    first_name = db.Column(db.String, nullable=True)
    last_name = db.Column(db.String, nullable=True)
    profile_image_url = db.Column(db.String, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime,
                           default=datetime.now,
                           onupdate=datetime.now)

# (IMPORTANT) This table is mandatory for Replit Auth, don't drop it.
class OAuth(OAuthConsumerMixin, db.Model):
    user_id = db.Column(db.String, db.ForeignKey(User.id))
    browser_session_key = db.Column(db.String, nullable=False)
    user = db.relationship(User)

    __table_args__ = (UniqueConstraint(
        'user_id',
        'browser_session_key',
        'provider',
        name='uq_user_browser_session_key_provider',
    ),)


class AudioFile(db.Model):
    """Model to store information about music project files"""
    id = db.Column(db.Integer, primary_key=True)
    file_path = db.Column(db.String(512), nullable=False)
    file_name = db.Column(db.String(256), nullable=False)
    file_size = db.Column(db.Integer)  # Size in bytes
    file_format = db.Column(db.String(10))  # e.g., MP3, WAV
    date_added = db.Column(db.DateTime, default=datetime.utcnow)
    date_modified = db.Column(db.DateTime)
    daw_type = db.Column(db.String(50))  # e.g., GarageBand, Logic Pro
    
    # Relationships
    lyrics = db.relationship('Lyric', backref='audio_file', lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<AudioFile {self.file_name}>"


class Lyric(db.Model):
    """Model to store extracted lyrics from audio files"""
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    confidence = db.Column(db.Float)  # Confidence level of the speech recognition
    timestamp = db.Column(db.Float)  # Position in seconds where this lyric appears
    
    # Foreign key
    audio_file_id = db.Column(db.Integer, db.ForeignKey('audio_file.id'), nullable=False)

    def __repr__(self):
        return f"<Lyric '{self.text[:30]}...'>"


class ScanHistory(db.Model):
    """Model to store scan history and statistics"""
    id = db.Column(db.Integer, primary_key=True)
    directory = db.Column(db.String(512), nullable=False)
    scan_date = db.Column(db.DateTime, default=datetime.utcnow)
    files_scanned = db.Column(db.Integer, default=0)
    files_with_lyrics = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default="completed")  # in_progress, completed, failed
    error_message = db.Column(db.Text)

    def __repr__(self):
        return f"<ScanHistory {self.directory} {self.scan_date}>"
