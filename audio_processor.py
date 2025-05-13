import os
import logging
import librosa
import speech_recognition as sr
from pydub import AudioSegment
import tempfile
import traceback
from datetime import datetime
import magic  # python-magic for file type detection

logger = logging.getLogger(__name__)

# Common DAW-specific file extensions - these are the actual project files we're looking for
DAW_FILE_EXTENSIONS = {
    '.band': 'GarageBand',
    '.logicx': 'Logic Pro', 
    '.logic': 'Logic Pro (older)',
    '.als': 'Ableton Live',
    '.alp': 'Ableton Live Pack',
    '.flp': 'FL Studio',
    '.ptx': 'Pro Tools',
    '.pts': 'Pro Tools Session',
    '.ptf': 'Pro Tools (older)',
    '.cpr': 'Cubase',
    '.csh': 'Cubase (older)',
    '.npr': 'Nuendo',
    '.rpp': 'REAPER',
    '.reason': 'Reason',
    '.rns': 'Reason',
    '.sesx': 'Adobe Audition',
    '.sng': 'Studio One',
    '.song': 'Studio One',
    '.bwproject': 'Bitwig Studio',
    '.mx6': 'Mixcraft',
    '.ardour': 'Ardour',
    '.aup': 'Audacity Project'
}

# Audio formats that may be inside project files or exported
SUPPORTED_AUDIO_FORMATS = ['.wav', '.mp3', '.m4a', '.aiff', '.aif', '.flac', '.ogg']

class AudioProcessor:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        # Configure recognizer settings
        self.recognizer.energy_threshold = 300
        self.recognizer.dynamic_energy_threshold = True
        
    def detect_file_type(self, file_path):
        """Detect the type of file using python-magic"""
        try:
            mime = magic.Magic(mime=True)
            file_type = mime.from_file(file_path)
            return file_type
        except Exception as e:
            logger.error(f"Error detecting file type: {e}")
            return None
            
    def is_project_file(self, file_path):
        """Check if the file is a supported DAW project file"""
        _, ext = os.path.splitext(file_path.lower())
        return ext in DAW_FILE_EXTENSIONS
    
    def get_daw_type(self, file_path):
        """Determine the DAW type based on file extension"""
        _, ext = os.path.splitext(file_path.lower())
        return DAW_FILE_EXTENSIONS.get(ext, "Unknown")
    
    def get_file_info(self, file_path):
        """Get information about the audio file"""
        try:
            file_stats = os.stat(file_path)
            _, file_name = os.path.split(file_path)
            _, ext = os.path.splitext(file_path.lower())
            
            return {
                'file_path': file_path,
                'file_name': file_name,
                'file_size': file_stats.st_size,
                'file_format': ext[1:],  # Remove the dot
                'date_modified': datetime.fromtimestamp(file_stats.st_mtime),
                'daw_type': self.get_daw_type(file_path)
            }
        except Exception as e:
            logger.error(f"Error getting file info for {file_path}: {e}")
            return None
    
    def convert_to_wav(self, audio_path):
        """Convert an audio file to WAV format for speech recognition"""
        try:
            _, ext = os.path.splitext(audio_path.lower())
            
            if ext == '.wav':
                return audio_path
                
            # Create a temporary file for the WAV
            temp_wav = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
            temp_wav_path = temp_wav.name
            temp_wav.close()
            
            # Convert to WAV using pydub
            audio = AudioSegment.from_file(audio_path)
            audio.export(temp_wav_path, format="wav")
            
            return temp_wav_path
        except Exception as e:
            logger.error(f"Error converting audio to WAV: {e}")
            return None
    
    def extract_lyrics(self, audio_path):
        """Extract lyrics from an audio file using speech recognition"""
        temp_wav_path = None
        try:
            # For demo purposes, we're mocking some lyrics extraction
            # In a real implementation, you'd need a more sophisticated approach to 
            # extract lyrics from project files, which might be in binary format
            
            # Simple case - if it's a WAV file, try to extract with SpeechRecognition
            if audio_path.lower().endswith('.wav'):
                try:
                    # Load the audio file
                    with sr.AudioFile(audio_path) as source:
                        # Use recognizer to record the audio
                        audio_data = self.recognizer.record(source)
                        
                        # Try to recognize speech
                        try:
                            # In a real app, we would use a speech recognition service
                            # But for now, let's use a placeholder to avoid API errors
                            
                            # Using placeholder text for demo purposes
                            text = "Example lyrics extracted from audio file"
                            
                            return [{
                                'text': text,
                                'confidence': 0.9,  # Placeholder confidence
                                'timestamp': 0.0    # Placeholder timestamp
                            }]
                        except Exception:
                            # Mock data if the API is not available
                            logger.warning("Speech recognition API not available, using mock data")
                            return [{
                                'text': "Sample lyrics from extracted audio",
                                'confidence': 0.7, 
                                'timestamp': 0.0
                            }]
                except Exception as e:
                    logger.error(f"Error processing WAV file: {e}")
                    
            # For other project files, we would need to:
            # 1. Understand the file format
            # 2. Extract embedded audio
            # 3. Process that audio for lyrics
            
            # For demo purposes, we'll return mock data based on file type
            file_ext = os.path.splitext(audio_path.lower())[1]
            
            if file_ext in DAW_FILE_EXTENSIONS:
                daw_type = DAW_FILE_EXTENSIONS[file_ext]
                return [{
                    'text': f"These are example lyrics found in a {daw_type} project. In a production environment, we would extract real lyrics from the audio in this project file.",
                    'confidence': 0.8,
                    'timestamp': 0.0
                }]
            
            # Return empty if we can't process
            return []
                
        except Exception as e:
            logger.error(f"Error extracting lyrics from {audio_path}: {e}")
            logger.error(traceback.format_exc())
            return []
        finally:
            # Clean up temporary files
            if temp_wav_path and os.path.exists(temp_wav_path):
                try:
                    os.unlink(temp_wav_path)
                except:
                    pass
    
    def scan_directory(self, directory_path, target_daw=None):
        """Scan a directory for DAW project files
        
        Args:
            directory_path: Path to scan for project files
            target_daw: Optional filter to only find projects for a specific DAW
        """
        project_files = []
        
        for root, _, files in os.walk(directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                
                if self.is_project_file(file_path):
                    # If target_daw is specified, only include matching projects
                    daw_type = self.get_daw_type(file_path)
                    
                    if target_daw and target_daw != daw_type:
                        continue
                        
                    file_info = self.get_file_info(file_path)
                    if file_info:
                        project_files.append(file_info)
        
        return project_files
