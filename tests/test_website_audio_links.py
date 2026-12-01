"""Cached missing episodes must not break newly published audio. Assisted-by: Briar."""
import unittest
import os
from pathlib import Path
import subprocess
import tempfile
from scripts.update_language_website import update_audio_links


class TestAudioLinks(unittest.TestCase):
    def test_source_preload_download_and_fallback_are_versioned(self):
        old = 'audio/news_digest_ai_2026_11_30.mp3'
        html = f'<link rel="preload" href="{old}" as="audio"><source src="{old}"><a download href="{old}">Download</a><a href="{old}">Fallback</a>'
        updated = update_audio_links(html, '2026_12_01', 2180685)
        self.assertNotIn(old, updated)
        self.assertEqual(updated.count('audio/news_digest_ai_2026_12_01.mp3?v=2180685'), 4)
        self.assertEqual(update_audio_links(updated, '2026_12_01', 2180685), updated)
        rerendered = update_audio_links(updated, '2026_12_01', 2300000)
        self.assertNotIn('v=2180685', rerendered)
        self.assertEqual(rerendered.count('?v=2300000'), 4)

    def test_same_day_pages_are_rebuilt_after_workflow_sync(self):
        root = Path(__file__).resolve().parent.parent
        workflow = (root / '.github/workflows/daily-news-digest.yml').read_text()
        block = workflow.split('# Re-apply HTML updates after syncing:', 1)[1]
        block = block.split('# Always re-generate RSS feeds after pull', 1)[0]
        block = '# Re-apply HTML updates after syncing:' + block
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            for language in ('en_GB', 'pl_PL', 'bella'):
                page = work / 'docs' / language
                (page / 'audio').mkdir(parents=True)
                (page / 'index.html').write_text('2026-12-01 December 01, 2026')
                (page / 'news_digest_ai_2026_12_01.txt').write_text('Existing bulletin')
                (page / 'audio/news_digest_ai_2026_12_01.mp3').write_bytes(b'audio fixture')
            calls = work / 'calls'
            stubs = 'set -e\ngit() { :; }\ndate() { echo 2026_12_01; }\npython3() { printf "%s\\n" "$*" >> "$CALLS"; }\n'
            result = subprocess.run(['bash', '-c', stubs + block], cwd=work,
                                    env={'PATH': os.environ['PATH'], 'CALLS': str(calls)},
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(calls.read_text().splitlines(), [
                f'scripts/update_language_website.py --language {language}'
                for language in ('en_GB', 'pl_PL', 'bella')])
