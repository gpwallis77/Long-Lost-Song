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

# Supported audio formats
SUPPORTED_AUDIO_FORMATS = ['.wav', '.mp3', '.m4a', '.aiff', '.aif', '.flac', '.ogg']

# Common DAW-specific file extensions
DAW_FILE_EXTENSIONS = {
    '.band': 'GarageBand',
    '.logicx': 'Logic Pro',
    '.als': 'Ableton Live',
    '.flp': 'FL Studio',
    '.ptx': 'Pro Tools',
    '.cpr': 'Cubase',
    '.rpp': 'REAPER',
    '.reason': 'Reason',
    '.sesx': 'Adobe Audition',
    '.sng': 'Studio One'
}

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
            
    def is_audio_file(self, file_path):
        """Check if the file is a supported audio file"""
        _, ext = os.path.splitext(file_path.lower())
        return ext in SUPPORTED_AUDIO_FORMATS
    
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
        try:
            temp_wav_path = None
            
            # Convert to WAV if needed
            if not audio_path.lower().endswith('.wav'):
                temp_wav_path = self.convert_to_wav(audio_path)
                if not temp_wav_path:
                    logger.error(f"Failed to convert {audio_path} to WAV")
                    return []
                audio_path_to_process = temp_wav_path
            else:
                audio_path_to_process = audio_path
            
            # Load the audio file
            with sr.AudioFile(audio_path_to_process) as source:
                # Use recognizer to split into chunks based on silence
                audio_data = self.recognizer.record(source)
                
                # Attempt to recognize speech
                text = self.recognizer.recognize_google(audio_data)
                
                # For now, we'll just return the full text with no timestamp
                # In a more advanced version, we could segment the audio and get timestamps
                return [{
                    'text': text,
                    'confidence': 0.9,  # Placeholder confidence
                    'timestamp': 0.0    # Placeholder timestamp
                }]
                
        except sr.UnknownValueError:
            logger.warning(f"Speech Recognition could not understand audio in {audio_path}")
            return []
        except sr.RequestError as e:
            logger.error(f"Could not request results from Speech Recognition service: {e}")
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
    
    def scan_directory(self, directory_path):
        """Scan a directory for audio files"""
        audio_files = []
        
        for root, _, files in os.walk(directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                
                if self.is_audio_file(file_path):
                    file_info = self.get_file_info(file_path)
                    if file_info:
                        audio_files.append(file_info)
        
        return audio_files
