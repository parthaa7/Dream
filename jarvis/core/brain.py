import requests
from config import OLLAMA_CHAT_URL, OLLAMA_MODEL


class LocalBrain:
    """Offline conversational brain powered by local Ollama (qwen3.5:4b)."""

    def __init__(self):
        self.system_prompt = (
            "You are J.A.R.V.I.S., a concise, helpful personal Windows assistant. "
            "Answer in 1 to 2 short, clear sentences suitable for voice output."
        )

    def ask(self, prompt: str) -> str:
        try:
            resp = requests.post(
                OLLAMA_CHAT_URL,
                json={
                    "model": OLLAMA_MODEL,
                    "messages": [
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                },
                timeout=30,
            )
            if resp.status_code == 200:
                return resp.json().get("message", {}).get("content", "").strip()
            return f"Ollama returned status {resp.status_code}."
        except Exception:
            return "Local AI brain is offline. Make sure Ollama is running."
