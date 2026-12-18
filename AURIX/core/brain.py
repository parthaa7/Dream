import requests
from config import OLLAMA_CHAT_URL, OLLAMA_MODEL


class LocalBrain:
    def __init__(self):
        self.system_prompt = (
            "You are AURIX, a concise, helpful personal Windows assistant. "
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
                    "think": False,
                    "stream": False,
                    "options": {"num_predict": 60},
                },
                timeout=90,
            )
            if resp.status_code == 200:
                return resp.json().get("message", {}).get("content", "").strip()
            return f"Ollama returned status {resp.status_code}: {resp.text}"
        except Exception as e:
            return f"Local AI brain error: {e}"
