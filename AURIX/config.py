import os
import socket
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
VOICEPRINT_PATH = DATA_DIR / "voiceprints" / "owner_voiceprint.npy"
SCREENSHOT_DIR = DATA_DIR / "screenshots"

# Assistant Identity & Voice Security
ASSISTANT_NAME = "AURIX"
WAKE_WORD = "aurix"
REQUIRE_VOICE_AUTH = True
VOICE_SIMILARITY_THRESHOLD = 0.78
SAMPLE_RATE = 16000
LISTEN_SECONDS = 5

# Default Audio Toggles (switchable ON/OFF anytime)
STT_ENABLED_DEFAULT = True
TTS_ENABLED_DEFAULT = True

# Offline Speech Models
WHISPER_MODEL_SIZE = "base.en"
WHISPER_DEVICE = "cpu"
PIPER_VOICE_MODEL = str(DATA_DIR / "en_US-lessac-medium.onnx")

# Local Offline LLM (Ollama)
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen3.5:4b"

# Safety Gate
CONFIRMATION_TIMEOUT_SEC = 15

# Remote Control Server
REMOTE_HOST = "0.0.0.0"
REMOTE_PORT = 8765
REMOTE_PIN = os.getenv("AURIX_PIN", "1234")

# Common Windows Directories
USER_HOME = Path.home()
KNOWN_FOLDERS = {
    "desktop": USER_HOME / "Desktop",
    "downloads": USER_HOME / "Downloads",
    "documents": USER_HOME / "Documents",
    "pictures": USER_HOME / "Pictures",
    "music": USER_HOME / "Music",
    "videos": USER_HOME / "Videos",
    "screenshots": SCREENSHOT_DIR,
}


def is_online(timeout: float = 1.5) -> bool:
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=timeout).close()
        return True
    except OSError:
        return False
