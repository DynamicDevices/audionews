"""Exercise offline Phonon routing and integrity without loading a model."""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from digest import phonon, tts
from digest.config_loader import VOICE_CONFIG
from scripts.github_ai_news_digest import GitHubAINewsDigest


class TestPhonon(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.renderer = self.root / "render.py"
        self.renderer.write_text("# reviewed renderer fixture\n")
        self.config = self.root / "config.json"
        self.config.write_text(json.dumps({
            "voice": "phonon_bryony", "language": "en-gb", "temperature": 0.3,
            "sdk_version": "0.1.6",
        }))
        self.output = str(self.root / "digest.mp3")
        self.process = SimpleNamespace(returncode=0, kill=MagicMock(), wait=AsyncMock())
        self.segment = MagicMock()
        self.segment.__len__.return_value = 1000
        self.segment.export.side_effect = lambda path, **kw: Path(path).write_bytes(b"MP3 fixture")
        self.meta_voice = "phonon_bryony"
        self.meta_hash = None

        async def launch(*args, **kwargs):
            self.assertNotIn("ANTHROPIC_API_KEY", kwargs["env"])
            self.assertNotIn("GITHUB_TOKEN", kwargs["env"])
            async def communicate(text):
                self.assertEqual(text, b"A complete news bulletin.")
                wav = Path(args[args.index("--output") + 1])
                wav.write_bytes(b"WAV fixture")
                return json.dumps({
                    "voice": self.meta_voice, "temperature": 0.3, "seconds": 1,
                    "sha256": self.meta_hash or hashlib.sha256(wav.read_bytes()).hexdigest(),
                }).encode(), b""
            self.process.communicate = communicate
            return self.process

        for mock_patch in (
            patch.dict(os.environ, {"PHONON_PYTHON": "/fixture/python", "PHONON_RENDERER": str(self.renderer), "PHONON_CONFIG": str(self.config)}),
            patch.object(phonon, "RENDERER_SHA256", hashlib.sha256(self.renderer.read_bytes()).hexdigest()),
            patch.object(phonon.asyncio, "create_subprocess_exec", side_effect=launch),
            patch.dict("sys.modules", {"pydub": SimpleNamespace(AudioSegment=SimpleNamespace(from_wav=MagicMock(return_value=self.segment)))}),
        ):
            mock_patch.start()
            self.addCleanup(mock_patch.stop)

    async def generate(self, language="bella"):
        await phonon.generate_audio("A complete news bulletin.", self.output, VOICE_CONFIG, language)

    async def test_offline_render_and_provenance(self):
        await self.generate()
        self.assertTrue(Path(self.output).is_file())
        meta = json.loads(Path(self.output + ".tts.json").read_text())
        self.assertEqual(meta["voice"], "phonon_bryony")
        self.assertEqual(meta["provider"], "phonon")
        self.assertNotIn("output", meta)
        self.segment.export.assert_called_once_with(self.output, format="mp3", bitrate="192k")

    async def test_wrong_voice_is_not_published(self):
        self.meta_voice = "neutral"
        with self.assertRaisesRegex(ValueError, "wrong voice"):
            await self.generate()
        self.assertFalse(Path(self.output).exists())

    async def test_evaluation_preserves_lossless_wav(self):
        config = {"tts_settings": {"phonon": {"keep_wav": True}}}
        await phonon.generate_audio("A complete news bulletin.", self.output, config, "en_GB")
        self.assertEqual(Path(self.output).with_suffix(".wav").read_bytes(), b"WAV fixture")

    async def test_audio_hash_mismatch_is_not_published(self):
        self.meta_hash = "0" * 64
        with self.assertRaisesRegex(ValueError, "audio identity"):
            await self.generate()

    async def test_changed_renderer_is_rejected(self):
        self.renderer.write_text("changed")
        with self.assertRaisesRegex(ValueError, "renderer identity"):
            await self.generate()

    async def test_wrong_recipe_is_rejected(self):
        self.config.write_text('{"voice": "another voice"}')
        with self.assertRaisesRegex(ValueError, "recipe mismatch"):
            await self.generate()

    async def test_polish_is_not_routed_to_bryony(self):
        with self.assertRaisesRegex(ValueError, "two English"):
            await self.generate("pl_PL")

    async def test_failed_renderer_does_not_use_edge(self):
        self.process.returncode = 1
        with patch.object(tts.edge_tts, "Communicate") as edge:
            with self.assertRaisesRegex(RuntimeError, "rendering failed"):
                await tts.generate_audio_digest(
                    "A complete news bulletin.", self.output, tts_provider="phonon",
                    voice_name="en-GB-SoniaNeural", language="bella", voice_config=VOICE_CONFIG,
                )
            edge.assert_not_called()

    async def test_timeout_and_cancellation_stop_renderer(self):
        for error in (asyncio.TimeoutError(), asyncio.CancelledError()):
            with self.subTest(error=type(error).__name__):
                self.process.returncode = None
                self.process.communicate = AsyncMock(side_effect=error)
                with patch.object(phonon.asyncio, "create_subprocess_exec", new=AsyncMock(return_value=self.process)):
                    with self.assertRaises(type(error)):
                        await self.generate()
                self.process.kill.assert_called()
                self.process.wait.assert_awaited()

    def test_selected_providers_and_explicit_recovery(self):
        for edition, edge_voice in (("en_GB", "en-IE-EmilyNeural"), ("bella", "en-GB-SoniaNeural")):
            digest = GitHubAINewsDigest(edition, use_existing_transcript=True)
            self.assertEqual(digest.tts_provider, "phonon")
            self.assertEqual(digest.voice_name, edge_voice)
            recovery = GitHubAINewsDigest(edition, tts_provider_override="edge_tts", use_existing_transcript=True)
            self.assertEqual(recovery.voice_name, edge_voice)
        self.assertEqual(GitHubAINewsDigest("pl_PL", use_existing_transcript=True).tts_provider, "edge_tts")
        with self.assertRaisesRegex(ValueError, "Unsupported TTS"):
            GitHubAINewsDigest("bella", tts_provider_override="typo", use_existing_transcript=True)

    def test_workflow_does_not_override_phonon_with_edge(self):
        root = Path(__file__).resolve().parent.parent
        workflow = (root / ".github/workflows/daily-news-digest.yml").read_text()
        generation = workflow.split("  generate-one-language:", 1)[1].split("\n  merge:", 1)[0]
        self.assertIn("Phonon image", generation)
        self.assertNotIn("TTS_ARG", generation)
        self.assertNotIn("DD_TTS_TOKEN", generation)
        self.assertIn('matrix: { language: [en_GB, pl_PL, bella] }', generation)

    def test_publishing_keeps_provenance_and_orders_pages_jobs(self):
        root = Path(__file__).resolve().parent.parent
        workflow = (root / ".github/workflows/daily-news-digest.yml").read_text()
        self.assertIn('image: dynamicdevices/audionews-digest@sha256:', workflow)
        self.assertNotIn('phonon-bryony-0.1.6-candidate', workflow)
        self.assertIn('cp -a "docs/${LANG}/audio/news_digest_ai_${TODAY}.mp3.tts.json"', workflow)
        self.assertIn('cp -a "$GENERATED_BACKUP/${LANG}/audio/news_digest_ai_${TODAY}.mp3.tts.json"', workflow)
        prepare, deploy = workflow.split('  deploy-website:', 1)
        self.assertIn('uses: actions/upload-pages-artifact@v5', prepare)
        self.assertIn('needs: prepare-website', deploy)
        self.assertNotIn('uses: actions/upload-pages-artifact', deploy)
        self.assertIn('uses: actions/deploy-pages@v5', deploy)
