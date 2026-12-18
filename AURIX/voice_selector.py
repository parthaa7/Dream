import json
import subprocess
import sys
import tempfile
import wave
import os
from pathlib import Path
import numpy as np
import sounddevice as sd
from config import DATA_DIR

VOICES_DIR = DATA_DIR / "voices"
VOICE_CONFIG = DATA_DIR / "voice_config.json"

AVAILABLE_VOICES = {
    "1": ("en_GB-alan-medium", "British Male (Calm, classic AI tone)"),
    "2": ("en_US-ryan-high", "Deep US Male (Crisp, modern tech tone)"),
    "3": ("en_US-amy-medium", "Clear US Female (Smooth, conversational)"),
    "4": ("en_GB-cori-medium", "British Female (Sharp, articulate)"),
    "5": ("windows_default", "Built-in Windows Voice (pyttsx3, zero download)"),
}


def download_if_needed(voice_id: str) -> Path | None:
    if voice_id == "windows_default":
        return None
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    onnx_path = VOICES_DIR / f"{voice_id}.onnx"
    if not onnx_path.exists():
        print(f"\nDownloading '{voice_id}' (~60MB, one-time)...")
        subprocess.run(
            [sys.executable, "-m", "piper.download_voices", voice_id, "--data-dir", str(VOICES_DIR)],
            check=True,
        )
    return onnx_path


def preview_voice(voice_id: str):
    sample_text = "Hello, I am Aurix. All systems are online and ready for your command."
    if voice_id == "windows_default":
        import pyttsx3
        eng = pyttsx3.init()
        eng.setProperty("rate", 175)
        eng.say(sample_text)
        eng.runAndWait()
        return

    onnx_path = download_if_needed(voice_id)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        subprocess.run(
            [sys.executable, "-m", "piper", "-m", str(onnx_path), "-f", wav_path],
            input=sample_text.encode("utf-8"),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        with wave.open(wav_path, "rb") as wf:
            sr = wf.getframerate()
            audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        sd.play(audio, sr)
        sd.wait()
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)


def save_choice(voice_id: str):
    VOICE_CONFIG.write_text(json.dumps({"voice_id": voice_id}, indent=2), encoding="utf-8")
    print(f"\nSaved '{voice_id}' as AURIX's active voice!")


def main():
    print("=== AURIX Voice Preview & Selector ===")
    while True:
        print("\nAvailable Voices:")
        for key, (vid, label) in AVAILABLE_VOICES.items():
            print(f"  [{key}] {label} ({vid})")
        choice = input("\nEnter 1-5 to PREVIEW a voice (or 'q' to quit): ").strip().lower()
        if choice == "q":
            break
        if choice not in AVAILABLE_VOICES:
            print("Invalid choice.")
            continue

        vid, label = AVAILABLE_VOICES[choice]
        print(f"Playing preview for: {label}...")
        preview_voice(vid)

        use_it = input("Set this as AURIX's voice? (y/n): ").strip().lower()
        if use_it == "y":
            save_choice(vid)
            break


if __name__ == "__main__":
    main()
