import numpy as np
from scipy.signal import stft
from config import VOICEPRINT_PATH, VOICE_SIMILARITY_THRESHOLD, SAMPLE_RATE, REQUIRE_VOICE_AUTH


def extract_voice_embedding(audio: np.ndarray, sr: int = SAMPLE_RATE) -> np.ndarray:
    audio = audio.astype(np.float32)
    audio = audio / (np.max(np.abs(audio)) + 1e-8)
    active = audio[np.abs(audio) > 0.03]
    if len(active) < sr * 0.25:
        active = audio
    _, _, zxx = stft(active, fs=sr, nperseg=512, noverlap=256)
    mag_vocal = np.log1p(np.abs(zxx))[3:128, :]
    emb = np.concatenate([np.mean(mag_vocal, axis=1), np.std(mag_vocal, axis=1)])
    return emb / (np.linalg.norm(emb) + 1e-8)


class VoiceAuthenticator:
    def __init__(self):
        self.owner_embedding = None
        if VOICEPRINT_PATH.exists():
            self.owner_embedding = np.load(VOICEPRINT_PATH)
            print("[VoiceAuth] Owner voiceprint loaded.")
        else:
            print("[VoiceAuth] No voiceprint yet. Run 'python enroll_voice.py' to lock Jarvis to your voice.")

    def verify(self, audio: np.ndarray) -> tuple[bool, float]:
        if not REQUIRE_VOICE_AUTH or self.owner_embedding is None:
            return True, 1.0
        score = float(np.dot(extract_voice_embedding(audio), self.owner_embedding))
        return score >= VOICE_SIMILARITY_THRESHOLD, score
