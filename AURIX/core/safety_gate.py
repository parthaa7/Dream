import time
from typing import Callable, Optional
from config import CONFIRMATION_TIMEOUT_SEC


class SafetyGate:
    def __init__(self):
        self._pending_action: Optional[Callable[[], str]] = None
        self._pending_description: str = ""
        self._expires_at: float = 0.0

    def has_pending(self) -> bool:
        if self._pending_action and time.time() > self._expires_at:
            self.clear()
        return self._pending_action is not None

    def request_confirmation(self, description: str, action: Callable[[], str]) -> str:
        self._pending_action = action
        self._pending_description = description
        self._expires_at = time.time() + CONFIRMATION_TIMEOUT_SEC
        return f"Permission required: {description}. Say 'confirm' to proceed or 'cancel' to abort."

    def handle_reply(self, text: str) -> Optional[str]:
        if not self.has_pending():
            return None
        t = text.lower().strip()
        if any(w in t for w in ["confirm", "yes", "proceed", "do it", "okay", "ok"]):
            action = self._pending_action
            self.clear()
            return action()
        if any(w in t for w in ["cancel", "no", "stop", "abort"]):
            desc = self._pending_description
            self.clear()
            return f"Cancelled: {desc}."
        return f"Still waiting for confirmation to {self._pending_description}. Say 'confirm' or 'cancel'."

    def clear(self):
        self._pending_action = None
        self._pending_description = ""
        self._expires_at = 0.0
