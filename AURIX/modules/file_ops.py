import os
import re
import shutil
from pathlib import Path
from send2trash import send2trash
from config import KNOWN_FOLDERS, USER_HOME


class FileOps:
    def __init__(self):
        self.copied_path: Path | None = None

    def resolve_path(self, raw: str) -> Path:
        cleaned = raw.strip().strip('"').strip("'")
        cleaned = re.sub(r"^(?:the|my)\s+", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+(?:folder|directory|file)$", "", cleaned, flags=re.IGNORECASE).strip()
        lower = cleaned.lower()

        # Match drive names like "c drive", "d:", "d"
        m = re.match(r"^([a-z])(?:\s+drive|:|\\)?$", lower)
        if m:
            drive = Path(f"{m.group(1).upper()}:\\")
            if drive.exists():
                return drive

        if lower in KNOWN_FOLDERS:
            return KNOWN_FOLDERS[lower]

        p = Path(cleaned)
        if p.exists():
            return p

        # Search known user folders + root of C:\ and D:\
        search_roots = list(KNOWN_FOLDERS.values()) + [Path("C:\\"), Path("D:\\")]
        for folder in search_roots:
            if not folder.exists():
                continue
            candidate = folder / cleaned
            if candidate.exists():
                return candidate
            try:
                for item in folder.iterdir():
                    name_l = item.name.lower()
                    if name_l == lower or item.stem.lower() == lower or lower in name_l:
                        return item
            except PermissionError:
                continue

        return USER_HOME / cleaned

    def open_item(self, target: str) -> str:
        path = self.resolve_path(target)
        if not path.exists():
            return f"Could not find '{target}'."
        os.startfile(str(path))
        return f"Opened {path}."

    def copy_item(self, target: str) -> str:
        path = self.resolve_path(target)
        if not path.exists():
            return f"Could not find '{target}' to copy."
        self.copied_path = path
        return f"Copied {path.name}. Tell me where to paste it."

    def paste_item(self, destination: str) -> str:
        if not self.copied_path or not self.copied_path.exists():
            return "Nothing is copied yet."
        dest_dir = self.resolve_path(destination)
        if not dest_dir.exists() or not dest_dir.is_dir():
            return f"Destination folder '{destination}' does not exist."
        dest_path = dest_dir / self.copied_path.name
        if self.copied_path.is_dir():
            shutil.copytree(self.copied_path, dest_path, dirs_exist_ok=True)
        else:
            shutil.copy2(self.copied_path, dest_path)
        return f"Pasted {self.copied_path.name} into {dest_dir.name}."

    def delete_to_trash(self, target: str) -> str:
        path = self.resolve_path(target)
        if not path.exists():
            return f"Could not find '{target}'."
        send2trash(str(path))
        return f"Moved {path.name} to the Recycle Bin."

    def delete_permanently(self, target: str) -> str:
        path = self.resolve_path(target)
        if not path.exists():
            return f"Could not find '{target}'."
        if path.is_dir():
            shutil.rmtree(path)
        else:
            os.remove(path)
        return f"Permanently deleted {path.name}."
