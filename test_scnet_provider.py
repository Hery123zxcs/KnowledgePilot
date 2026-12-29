import json
import os
import unittest
from unittest.mock import patch

import core
import streaming


class FakeResponse:
    status_code = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def iter_lines(self):
        event = {
            "model": "SCNet-Max",
            "choices": [{"delta": {"content": "结论 [1]"}, "finish_reason": "stop"}],
            "usage": {"total_tokens": 3},
        }
        return [b"data: " + json.dumps(event).encode(), b"data: [DONE]"]


class ScnetProviderTest(unittest.TestCase):
    def test_provider_for_model(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(core.provider_for_model("SCNet-Max"), "scnet")
            self.assertEqual(core.provider_for_model("deepseek-chat"), "deepseek")
            self.assertEqual(core.provider_for_model(None), "deepseek")

    def test_scnet_config_defaults(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                core.api_config("scnet"),
                ("https://api.scnet.cn/api/llm/v1", "SCNet-Max"),
            )

    def test_scnet_config_rejects_other_base(self):
        env = {"SCNET_BASE_URL": "https://example.com/api/llm/v1"}
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(ValueError):
                core.api_config("scnet")

    def test_scnet_key_from_env(self):
        with patch.dict(os.environ, {"SCNET_API_KEY": "test-scnet-key"}, clear=True):
            self.assertEqual(core.validated_api_key("scnet"), "test-scnet-key")
            with self.assertRaises(ValueError):
                core.validated_api_key()  # deepseek default unchanged

    def test_streaming_scnet_request(self):
        env = {"SCNET_API_KEY": "test-scnet-key"}
        with patch.dict(os.environ, env, clear=True), patch(
            "streaming.requests.post", return_value=FakeResponse()
        ) as post:
            result = streaming.generate(
                "问题",
                [{"text": "证据原文"}],
                lambda text: None,
                reasoning=True,
                model="SCNet-Max",
            )
        self.assertEqual(result["text"], "结论 [1]")
        url = post.call_args.args[0]
        self.assertEqual(url, "https://api.scnet.cn/api/llm/v1/chat/completions")
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "SCNet-Max")
        self.assertNotIn("thinking", payload)
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"],
            "Bearer test-scnet-key",
        )

    def test_streaming_deepseek_keeps_thinking(self):
        env = {"DEEPSEEK_API_KEY": "test-deepseek-key"}
        with patch.dict(os.environ, env, clear=True), patch(
            "streaming.requests.post", return_value=FakeResponse()
        ) as post:
            streaming.generate(
                "问题",
                [{"text": "证据原文"}],
                lambda text: None,
                reasoning=True,
                model="deepseek-chat",
            )
        self.assertEqual(
            post.call_args.args[0], "https://api.deepseek.com/chat/completions"
        )
        self.assertEqual(
            post.call_args.kwargs["json"]["thinking"], {"type": "enabled"}
        )


if __name__ == "__main__":
    unittest.main()
