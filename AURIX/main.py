import sys
from config import ASSISTANT_NAME, WAKE_WORD, LISTEN_SECONDS
from core.audio_io import AudioIO
from core.voice_auth import VoiceAuthenticator
from core.router import CommandRouter
from modules.gesture_control import GestureController

WAKE_ALIASES = (WAKE_WORD, "orix", "aurex", "oricks", "aurics", "orex", "audience")


def extract_command(transcript: str) -> str | None:
    lower = transcript.lower()
    for alias in WAKE_ALIASES:
        idx = lower.find(alias)
        if idx != -1:
            return transcript[idx + len(alias):].strip(" ,.!?")
    return None


def main():
    text_mode = "--text" in sys.argv
    audio = AudioIO(load_stt=not text_mode)
    auth = VoiceAuthenticator()
    gestures = GestureController()
    router = CommandRouter(audio=audio, gestures=gestures)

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
            print(f"\n[Heard]: {transcript}")

            if not router.safety.has_pending():
                command = extract_command(transcript)
                if command is None:
                    continue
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
    finally:
        gestures.stop()
    print(f"\n[{ASSISTANT_NAME}]: Shutting down.")


if __name__ == "__main__":
    main()
