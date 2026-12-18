import json
import os
import sys
import tempfile
import wave
import subprocess
import numpy as np
import sounddevice as sd
import pyttsx3
from faster_whisper import WhisperModel
from config import (
    DATA_DIR,
    SAMPLE_RATE,
    WHISPER_MODEL_SIZE,
    WHISPER_DEVICE,
    STT_ENABLED_DEFAULT,
    TTS_ENABLED_DEFAULT,
)


class AudioIO:
    def __init__(self, load_stt: bool = True):
        self.stt_enabled = STT_ENABLED_DEFAULT
        self.tts_enabled = TTS_ENABLED_DEFAULT
        self.tts_engine = pyttsx3.init()
        self.tts_engine.setProperty("rate", 175)
        self.piper_model_path = self._load_selected_voice()
        self.stt_model = None
        if load_stt:
            self._ensure_stt_loaded()

    @staticmethod
    def _load_selected_voice() -> str | None:
        cfg = DATA_DIR / "voice_config.json"
        if cfg.exists():
            try:
                vid = json.loads(cfg.read_text(encoding="utf-8")).get("voice_id")
                if vid and vid != "windows_default":
                    candidate = DATA_DIR / "voices" / f"{vid}.onnx"
                    if candidate.exists():
                        return str(candidate)
            except Exception:
                pass
        return None

    def _ensure_stt_loaded(self):
        if self.stt_model is None:
            compute_type = "int8" if WHISPER_DEVICE == "cpu" else "float16"
            print(f"[AudioIO] Loading offline Whisper '{WHISPER_MODEL_SIZE}' on {WHISPER_DEVICE}...")
            self.stt_model = WhisperModel(WHISPER_MODEL_SIZE, device=WHISPER_DEVICE, compute_type=compute_type)

    def set_tts(self, enabled: bool) -> str:
        self.tts_enabled = enabled
        return "Text to speech enabled." if enabled else "Text to speech muted. Replying in text only."

    def set_stt(self, enabled: bool) -> str:
        self.stt_enabled = enabled
        if enabled:
            self._ensure_stt_loaded()
            return "Speech to text enabled. Voice listening is active."
        return "Speech to text disabled. Switched to silent/text mode."

    def speak(self, text: str):
        print(f"[AURIX]: {text}")
        if not self.tts_enabled:
            return
        if self.piper_model_path and os.path.exists(self.piper_model_path):
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                    wav_path = tmp.name
                subprocess.run(
                    [sys.executable, "-m", "piper", "-m", self.piper_model_path, "-f", wav_path],
                    input=text.encode("utf-8"),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                )
                with wave.open(wav_path, "rb") as wf:
                    sr = wf.getframerate()
                    audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
                sd.play(audio, sr)
                sd.wait()
                os.remove(wav_path)
                return
            except Exception:
                pass
        self.tts_engine.say(text)
        self.tts_engine.runAndWait()

    def record_audio(self, duration: float = 4.5) -> np.ndarray:
        recording = sd.rec(int(duration * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="float32")
        sd.wait()
        return recording.flatten()

    def transcribe(self, audio: np.ndarray) -> str:
        if not self.stt_enabled:
            return ""
        self._ensure_stt_loaded()
        # Ignore quiet background fan/room noise using RMS loudness
        rms = float(np.sqrt(np.mean(audio ** 2)))
        if rms < 0.012:
            return ""
        segments, _ = self.stt_model.transcribe(
            audio,
            language="en",
            beam_size=5,
            vad_filter=True,
            condition_on_previous_text=False,
            no_speech_threshold=0.7,
            initial_prompt="Aurix, enable gestures, disable gestures, set volume, set brightness, take screenshot.",
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
        if text.lower().strip(".!? ") in {"thank you", "thanks", "okay", "bye", "you", "okay. thanks. thank you"}:
            return ""
        return text
