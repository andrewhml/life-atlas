"""Private settings (lives in the cloud drive, never in this repo)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import List


@dataclass
class Settings:
    scheme: List[str]
    work_folders: List[str]
    decisions_path: str
    outputs_dir: str
    note_path: str

    def valid_folders(self) -> List[str]:
        return list(self.scheme) + [f"Work/{w}" for w in self.work_folders]


def load_settings(path: str) -> Settings:
    with open(os.path.expanduser(path), encoding="utf-8") as fh:
        raw = json.load(fh)
    return Settings(
        scheme=list(raw["scheme"]),
        work_folders=list(raw.get("work_folders", [])),
        decisions_path=os.path.expanduser(raw["decisions_path"]),
        outputs_dir=os.path.expanduser(raw["outputs_dir"]),
        note_path=os.path.expanduser(raw["note_path"]),
    )
