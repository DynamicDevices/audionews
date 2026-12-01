"""Offline regression tests for the supported Claude request contract."""

import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from digest.ai_analysis import ai_analyze_stories, ai_synthesize_content
from digest.config_loader import AI_PROMPTS_CONFIG
from digest.models import NewsStory


class TestClaudeRequests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = Mock()
        self.config = copy.deepcopy(AI_PROMPTS_CONFIG)
        self.story = NewsStory("Bank announces interest rate decision", "Test", None, "2026-12-01")

    def respond(self, text):
        self.client.messages.create.return_value = SimpleNamespace(
            content=[
                SimpleNamespace(type="thinking", thinking="", signature="test"),
                SimpleNamespace(type="text", text=text),
            ]
        )

    def assert_request(self, token_key):
        request = self.client.messages.create.call_args.kwargs
        self.assertEqual(request["model"], "claude-sonnet-5-5")
        self.assertEqual(request["extra_body"], {
            "thinking": {"type": "between_tools"},
            "output_config": {"effort": "low"},
        })
        self.assertEqual(request["max_tokens"], self.config["ai_model"][token_key])
        for sampling_parameter in ("temperature", "top_p", "top_k"):
            self.assertNotIn(sampling_parameter, request)

    def test_analysis_uses_supported_request_for_every_edition(self):
        for language in ("en_GB", "pl_PL", "bella"):
            with self.subTest(language=language):
                self.respond('{"economy": [{"index": 1, "significance": 8}]}')
                themes = ai_analyze_stories(
                    self.client, language, [self.story], self.config
                )
                self.assertEqual(themes["economy"], [self.story])
                self.assert_request("analysis_max_tokens")

    async def test_synthesis_uses_supported_request_for_every_edition(self):
        for language in ("en_GB", "pl_PL", "bella"):
            with self.subTest(language=language):
                self.respond("  A short digest of today's news.  ")
                text = await ai_synthesize_content(
                    self.client, language, "economy", [self.story], "", self.config
                )
                self.assertEqual(text, "A short digest of today's news.")
                self.assert_request("synthesis_max_tokens")

    async def test_sdk_forwards_new_api_fields_without_new_sdk_types(self):
        import anthropic
        import httpx

        requests = []

        def handle(request):
            body = json.loads(request.content)
            requests.append(body)
            self.assertEqual(body["model"], "claude-sonnet-5-5")
            self.assertEqual(body["thinking"], {"type": "between_tools"})
            self.assertEqual(body["output_config"], {"effort": "low"})
            self.assertNotIn("temperature", body)
            text = (
                '{"economy": [{"index": 1, "significance": 8}]}'
                if body["max_tokens"] == 1500 else "A short digest."
            )
            return httpx.Response(200, json={
                "id": "msg_test", "type": "message", "role": "assistant",
                "model": body["model"],
                "content": [{"type": "text", "text": text}],
                "stop_reason": "end_turn", "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            })

        with anthropic.Anthropic(
            api_key="offline-test-only", max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(handle)),
        ) as client:
            themes = ai_analyze_stories(client, "bella", [self.story], self.config)
            self.assertEqual(themes["economy"], [self.story])
            text = await ai_synthesize_content(
                client, "bella", "economy", [self.story], "", self.config
            )
            self.assertEqual(text, "A short digest.")
        self.assertEqual(len(requests), 2)
