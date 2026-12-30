from _thread import LockType
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock


@dataclass
class ChatContext:
    user_id: int
    idol_number: int
    database_path: Path
    project_dir: Path
    profile: dict
    memories: list[str]
    now: str
    photo_url: str | None = None
    photo_error: bool = False
    photo_limit_reached: bool = False
    photo_lock: LockType = field(default_factory=Lock)
