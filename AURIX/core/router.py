import re
from concurrent.futures import ThreadPoolExecutor
from core.audio_io import AudioIO
from core.brain import LocalBrain
from core.safety_gate import SafetyGate
from modules import os_control
from modules.file_ops import FileOps


class CommandRouter:
    def __init__(self, audio: AudioIO):
        self.audio = audio
        self.brain = LocalBrain()
        self.safety = SafetyGate()
        self.files = FileOps()

    def execute(self, raw_text: str) -> str:
        text = raw_text.strip()
        if not text:
            return ""
        lower = text.lower()

        # 1. Pending safety confirmation always takes priority
        if self.safety.has_pending():
            reply = self.safety.handle_reply(lower)
            if reply is not None:
                return reply

        # 2. Collect all independent tasks from the input
        tasks = []

        # --- STT / TTS Toggles ---
        if any(p in lower for p in ["turn off tts", "disable tts", "mute voice", "silent mode"]):
            tasks.append(lambda: self.audio.set_tts(False))
        elif any(p in lower for p in ["turn on tts", "enable tts", "unmute voice", "speak mode"]):
            tasks.append(lambda: self.audio.set_tts(True))

        if any(p in lower for p in ["turn off stt", "disable stt", "stop listening"]):
            tasks.append(lambda: self.audio.set_stt(False))
        elif any(p in lower for p in ["turn on stt", "enable stt", "start listening"]):
            tasks.append(lambda: self.audio.set_stt(True))

        # --- Volume ---
        m = re.search(r"volume\s*(?:to|at|=)?\s*(\d+)", lower)
        if m:
            val = int(m.group(1))
            tasks.append(lambda v=val: os_control.set_volume(v))
        elif "increase volume" in lower or "volume up" in lower:
            tasks.append(lambda: os_control.change_volume(+15))
        elif "decrease volume" in lower or "volume down" in lower:
            tasks.append(lambda: os_control.change_volume(-15))

        # --- Brightness ---
        m = re.search(r"brightness\s*(?:to|at|=)?\s*(\d+)", lower)
        if m:
            val = int(m.group(1))
            tasks.append(lambda v=val: os_control.set_brightness(v))
        elif "increase brightness" in lower or "brightness up" in lower:
            tasks.append(lambda: os_control.change_brightness(+15))
        elif "decrease brightness" in lower or "brightness down" in lower:
            tasks.append(lambda: os_control.change_brightness(-15))

        # --- Wi-Fi & Bluetooth ---
        m = re.search(r"(?:connect|switch|change)(?: wifi| wi-fi| network)? to ([^,]+?)(?:\s+(?:and|then)\s+|$)", lower)
        if m and ("wifi" in lower or "wi-fi" in lower or "network" in lower):
            net = m.group(1).strip().rstrip(".")
            tasks.append(lambda n=net: os_control.connect_wifi(n))
        elif "turn on wifi" in lower or "enable wifi" in lower or "turn on wi-fi" in lower:
            tasks.append(lambda: os_control.set_wifi_state(True))
        elif "turn off wifi" in lower or "disable wifi" in lower or "turn off wi-fi" in lower:
            tasks.append(lambda: os_control.set_wifi_state(False))

        if "turn on bluetooth" in lower or "enable bluetooth" in lower:
            tasks.append(lambda: os_control.set_bluetooth_state(True))
        elif "turn off bluetooth" in lower or "disable bluetooth" in lower:
            tasks.append(lambda: os_control.set_bluetooth_state(False))
        elif "bluetooth" in lower and ("connect" in lower or "change" in lower or "settings" in lower):
            tasks.append(os_control.open_bluetooth_settings)

        # --- File Operations (split by clause so multiple file commands work too) ---
        clauses = [c.strip() for c in re.split(r",|\s+(?:and|then)\s+", text, flags=re.IGNORECASE) if c.strip()]
        for clause in clauses:
            cl = clause.lower()
            m = re.search(r"open (?:folder |file )?(.+)", cl)
            if m:
                target = clause[m.start(1):m.end(1)].strip().rstrip(".")
                tasks.append(lambda t=target: self.files.open_item(t))
                continue
            if cl.endswith(("folder", "drive", "directory")):
                target = clause.strip().rstrip(".")
                tasks.append(lambda t=target: self.files.open_item(t))
                continue

            m = re.search(r"copy (.+?) (?:to|into) (.+)", cl)
            if m:
                src = clause[m.start(1):m.end(1)].strip()
                dst = clause[m.start(2):m.end(2)].strip().rstrip(".")
                tasks.append(lambda s=src, d=dst: self._copy_and_paste(s, d))
                continue

            m = re.search(r"copy (.+)", cl)
            if m:
                src = clause[m.start(1):m.end(1)].strip().rstrip(".")
                tasks.append(lambda s=src: self.files.copy_item(s))
                continue

            m = re.search(r"paste (?:in|into|to) (.+)", cl)
            if m:
                dst = clause[m.start(1):m.end(1)].strip().rstrip(".")
                tasks.append(lambda d=dst: self.files.paste_item(d))
                continue

            m = re.search(r"(?:permanently delete|delete permanently) (.+)", cl)
            if m:
                target = clause[m.start(1):m.end(1)].strip().rstrip(".")
                tasks.append(
                    lambda t=target: self.safety.request_confirmation(
                        f"permanently delete {t}", lambda: self.files.delete_permanently(t)
                    )
                )
                continue

            m = re.search(r"delete (.+)", cl)
            if m:
                target = clause[m.start(1):m.end(1)].strip().rstrip(".")
                tasks.append(
                    lambda t=target: self.safety.request_confirmation(
                        f"delete {t} to the Recycle Bin", lambda: self.files.delete_to_trash(t)
                    )
                )

        # --- Power Controls ---
        if "lock pc" in lower or "lock screen" in lower:
            tasks.append(os_control.lock_pc)
        elif "shutdown" in lower or "shut down" in lower:
            tasks.append(lambda: self.safety.request_confirmation("shut down the PC", os_control.shutdown_pc))
        elif "restart" in lower or "reboot" in lower:
            tasks.append(lambda: self.safety.request_confirmation("restart the PC", os_control.restart_pc))

        # 3. Execute all matched tasks concurrently
        if tasks:
            if len(tasks) == 1:
                return tasks[0]()
            with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
                futures = [pool.submit(fn) for fn in tasks]
                results = [f.result() for f in futures]
            return " ".join(r for r in results if r)

        # 4. Fallback to Local Offline AI Brain (Ollama qwen3.5:4b)
        return self.brain.ask(text)

    def _copy_and_paste(self, src: str, dst: str) -> str:
        res = self.files.copy_item(src)
        return self.files.paste_item(dst) if "Copied" in res else res

