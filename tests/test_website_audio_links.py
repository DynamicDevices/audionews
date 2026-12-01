"""Cached missing episodes must not break newly published audio. Assisted-by: Briar."""
import unittest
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
