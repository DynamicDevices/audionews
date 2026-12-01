"""Build-time download of reviewed stock assets, never private voice files."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys


def prepare(config):
    root = Path(config["model_root"])
    seen = set()
    for asset in config["assets"]:
        relative = Path(asset["name"])
        if relative.is_absolute() or ".." in relative.parts or str(relative) in seen:
            raise ValueError("Invalid asset name")
        seen.add(str(relative))
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([
            "curl", "--fail", "--silent", "--show-error", "--location",
            "--max-time", "600", "--output", str(target),
            "https://download.moonshine.ai/tts/" + relative.as_posix(),
        ], check=True)
        with target.open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        if actual != asset["sha256"]:
            raise ValueError("Downloaded asset identity mismatch: " + str(relative))
    if not seen:
        raise ValueError("Empty model asset inventory")
    print(f"Verified {len(seen)} reviewed Phonon assets")


if __name__ == "__main__":
    prepare(json.loads(Path(sys.argv[1]).read_text()))
