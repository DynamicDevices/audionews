"""Isolated offline Phonon adapter. Assisted-by: Briar."""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

RENDERER_SHA256 = "17f68fdda276ae9555f576d698aa2e343c14963314a9e2ba24544cfab3f7d8f4"


async def generate_audio(text, output_filename, voice_config, language):
    """Use the reviewed public renderer, never another voice or a network API."""
    if language not in ("en_GB", "bella"):
        raise ValueError("Phonon Bryony is qualified only for the two English editions")
    if not text.strip():
        raise ValueError("Digest text is empty")
    settings = voice_config.get("tts_settings", {}).get("phonon", {})
    # Fail before synthesis if the destination cannot be written.
    with tempfile.TemporaryFile(dir=Path(output_filename).parent):
        pass
    if settings.get("keep_wav", False) and Path(output_filename).with_suffix(".wav").exists():
        raise FileExistsError("Evaluation WAV already exists")
    python = os.environ.get("PHONON_PYTHON", "/opt/phonon/bin/python")
    renderer = Path(os.environ.get("PHONON_RENDERER", "/opt/phonon/render.py"))
    config = Path(os.environ.get("PHONON_CONFIG", "/opt/phonon/config.json"))
    if hashlib.sha256(renderer.read_bytes()).hexdigest() != RENDERER_SHA256:
        raise ValueError("Phonon renderer identity mismatch")
    recipe = json.loads(config.read_text())
    if (recipe.get("voice"), recipe.get("language"), recipe.get("temperature"),
            recipe.get("sdk_version")) != ("phonon_bryony", "en-gb", 0.3, "0.1.6"):
        raise ValueError("Phonon voice recipe mismatch")

    with tempfile.TemporaryDirectory(prefix="audionews-phonon-") as temp:
        wav = Path(temp) / "digest.wav"
        process = await asyncio.create_subprocess_exec(
            python, str(renderer), "--config", str(config), "--stdin", "--output", str(wav),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            # Inference needs no news API, GitHub or Qwen credentials.
            env={key: value for key, value in os.environ.items() if key in (
                "PATH", "LANG", "LC_ALL", "HOME", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            )},
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(text.encode("utf-8")),
                timeout=settings.get("request_timeout_s", 600),
            )
        except (asyncio.TimeoutError, asyncio.CancelledError):
            if process.returncode is None:
                process.kill()
            await process.wait()
            raise
        if process.returncode != 0:
            raise RuntimeError("Phonon rendering failed: " + stderr.decode(errors="replace")[-1500:])
        lines = stdout.decode("utf-8").splitlines()
        if not lines or len(lines[-1]) > 4096:
            raise ValueError("Phonon renderer returned invalid metadata")
        meta = json.loads(lines[-1])
        if meta.get("voice") != "phonon_bryony" or meta.get("temperature") != 0.3:
            raise ValueError("Phonon returned the wrong voice recipe")
        if hashlib.sha256(wav.read_bytes()).hexdigest() != meta.get("sha256"):
            raise ValueError("Phonon audio identity mismatch")
        from pydub import AudioSegment
        audio = AudioSegment.from_wav(str(wav))
        if len(audio) <= 0:
            raise ValueError("Phonon returned empty audio")
        if settings.get("keep_wav", False):
            with wav.open("rb") as source, Path(output_filename).with_suffix(".wav").open("xb") as target:
                shutil.copyfileobj(source, target)
        # Preserve native pacing: no silence compression, speed or pitch edits.
        audio.export(output_filename, format="mp3", bitrate="192k")
        provenance = {key: meta.get(key) for key in (
            "voice", "temperature", "seconds", "sample_rate", "synthesis_seconds", "sha256",
        )}
        provenance.update(provider="phonon", sdk_version="0.1.6", renderer_sha256=RENDERER_SHA256)
        Path(output_filename + ".tts.json").write_text(json.dumps(provenance, indent=2) + "\n")
