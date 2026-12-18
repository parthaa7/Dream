import time
import subprocess
import webbrowser
from datetime import datetime
from pathlib import Path
import pyautogui
import pyperclip
from config import SCREENSHOT_DIR

pyautogui.FAILSAFE = True

APP_COMMANDS = {
    "settings": "start ms-settings:",
    "whatsapp": "start whatsapp:",
    "notepad": "notepad",
    "calculator": "calc",
    "explorer": "explorer",
    "file explorer": "explorer",
    "cmd": "start cmd",
    "terminal": "start wt",
    "chrome": "start chrome",
    "brave": "start brave",
    "vs code": "code",
    "vscode": "code",
    "spotify": "start spotify:",
}

WEB_APPS = {
    "instagram": "https://www.instagram.com/direct/inbox/",
    "gmail": "https://mail.google.com/",
    "youtube": "https://www.youtube.com/",
    "whatsapp web": "https://web.whatsapp.com/",
}


class AppAutomation:
    def __init__(self):
        self.last_screenshot: Path | None = None
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    def is_known_app(self, name: str) -> bool:
        key = name.lower().strip()
        return key in APP_COMMANDS or key in WEB_APPS

    def open_app(self, app_name: str) -> str:
        key = app_name.lower().strip()
        if key in APP_COMMANDS:
            subprocess.Popen(APP_COMMANDS[key], shell=True)
            return f"Opening {app_name}."
        if key in WEB_APPS:
            webbrowser.open(WEB_APPS[key])
            return f"Opening {app_name}."
        pyautogui.press("win")
        time.sleep(0.4)
        pyautogui.write(app_name, interval=0.04)
        time.sleep(0.5)
        pyautogui.press("enter")
        return f"Opening {app_name}."

    def open_chat(self, contact_name: str) -> str:
        pyautogui.hotkey("ctrl", "f")
        time.sleep(0.4)
        pyperclip.copy(contact_name)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.8)
        pyautogui.press("down")
        time.sleep(0.2)
        pyautogui.press("enter")
        return f"Opened chat for {contact_name}."

    def write_message(self, message: str, send: bool = True) -> str:
        pyperclip.copy(message)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.2)
        if send:
            pyautogui.press("enter")
            return f"Sent message: {message}"
        return f"Typed message: {message}"

    def scroll(self, direction: str, amount: int = 600) -> str:
        pyautogui.scroll(amount if direction.lower() == "up" else -amount)
        return f"Scrolled {direction}."

    def take_screenshot(self) -> str:
        path = SCREENSHOT_DIR / f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        pyautogui.screenshot().save(path)
        self.last_screenshot = path
        return f"Screenshot saved to {path.name}."

    def share_last_screenshot(self, recipient: str | None = None) -> str:
        if not self.last_screenshot or not self.last_screenshot.exists():
            return "No recent screenshot found. Say 'take screenshot' first."
        ps_cmd = (
            f'Add-Type -AssemblyName System.Windows.Forms; '
            f'$img = [System.Drawing.Image]::FromFile("{self.last_screenshot}"); '
            f'[System.Windows.Forms.Clipboard]::SetImage($img)'
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=False)
        if recipient:
            self.open_chat(recipient)
            time.sleep(0.7)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.8)
        pyautogui.press("enter")
        return f"Shared the latest screenshot with {recipient or 'the active chat'}."
