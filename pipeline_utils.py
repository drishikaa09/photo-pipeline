import json
from pathlib import Path


def person_from_path(path: str) -> str:
    return Path(path).parent.name


def build_event(path: str) -> bytes:
    return json.dumps({"image_path": path}).encode()