import sys
from config import ASSISTANT_NAME, WAKE_WORD, LISTEN_SECONDS
from core.audio_io import AudioIO
from core.voice_auth import VoiceAuthenticator
from core.router import CommandRouter


def main():
    text_mode = "--text" in sys.argv
    audio = AudioIO(load_stt=not text_mode)
    auth = VoiceAuthenticator()
    router = CommandRouter(audio=audio)

    audio.speak(f"{ASSISTANT_NAME} is online and ready.")

    try:
        while True:
            if text_mode or not audio.stt_enabled:
                spoken = input("You > ").strip()
                if spoken.lower() in {"exit", "quit"}:
                    break
                if spoken:
                    reply = router.execute(spoken)
                    if reply:
                        audio.speak(reply)
                continue

            clip = audio.record_audio(duration=LISTEN_SECONDS)
            transcript = audio.transcribe(clip)
            if not transcript:
                continue
            print(f"[Heard]: {transcript}")
            lower = transcript.lower()

            if not router.safety.has_pending():
                if WAKE_WORD not in lower:
                    continue
                command = transcript[lower.find(WAKE_WORD) + len(WAKE_WORD):].strip(" ,.!?")
                if not command:
                    audio.speak("Yes? I am listening.")
                    continue
            else:
                command = transcript

            authorized, score = auth.verify(clip)
            if not authorized:
                print(f"[VoiceAuth] Rejected voice (similarity={score:.2f})")
                continue

            reply = router.execute(command)
            if reply:
                audio.speak(reply)
    except KeyboardInterrupt:
        pass
    print(f"\n[{ASSISTANT_NAME}]: Shutting down.")


if __name__ == "__main__":
    main()
