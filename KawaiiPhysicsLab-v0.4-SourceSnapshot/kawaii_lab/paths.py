from pathlib import Path
import os

APP_NAME = "KawaiiPhysicsLab"


def user_data_dir() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    path = root / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    for folder in ("Projects", "Presets", "Backups", "Logs"):
        (path / folder).mkdir(exist_ok=True)
    return path


def projects_dir() -> Path:
    path = user_data_dir() / "Projects"
    path.mkdir(parents=True, exist_ok=True)
    return path


def backups_dir() -> Path:
    path = user_data_dir() / "Backups"
    path.mkdir(parents=True, exist_ok=True)
    return path
