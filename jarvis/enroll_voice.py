import numpy as np
from core.audio_io import AudioIO
from core.voice_auth import extract_voice_embedding
from config import VOICEPRINT_PATH

PROMPTS = [
    "Jarvis, open settings and increase brightness.",
    "Jarvis, turn on Wi-Fi and connect to my network.",
    "Jarvis, take a screenshot and open WhatsApp.",
]


def main():
    VOICEPRINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    audio = AudioIO(load_stt=False)
    embeddings = []
    print("=== J.A.R.V.I.S. Owner Voice Enrollment ===")
    for i, sentence in enumerate(PROMPTS, 1):
        input(f"[{i}/3] Press ENTER, then say: '{sentence}'")
        print("Recording for 4 seconds...")
        embeddings.append(extract_voice_embedding(audio.record_audio(duration=4.0)))
        print("Captured.\n")
    mean_emb = np.mean(embeddings, axis=0)
    np.save(VOICEPRINT_PATH, mean_emb / (np.linalg.norm(mean_emb) + 1e-8))
    print(f"Voiceprint saved to {VOICEPRINT_PATH}.")


if __name__ == "__main__":
    main()
