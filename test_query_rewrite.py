import os
import unittest
from unittest.mock import patch

import query_rewrite
from query_rewrite import interleave, rewrite_query


class InterleaveTest(unittest.TestCase):
    def test_alternates_and_dedupes(self):
        a = [("a1", 3), ("a2", 2), ("a3", 1)]
        b = [("a2", 3), ("b1", 2), ("b2", 1)]
        self.assertEqual(interleave(a, b), ["a1", "a2", "b1", "a3", "b2"])

    def test_empty(self):
        self.assertEqual(interleave([], []), [])
        self.assertEqual(interleave([("x", 1)], []), ["x"])


class RewriteFallbackTest(unittest.TestCase):
    def setUp(self):
        query_rewrite._cache.clear()

    def test_no_key_returns_empty(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(rewrite_query("卖瘦身胶囊会不会被封号"), "")

    def test_blank_question(self):
        self.assertEqual(rewrite_query("  "), "")

    def test_api_failure_returns_empty(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "sk-test"}), patch(
            "query_rewrite.requests.post", side_effect=RuntimeError("down")
        ):
            self.assertEqual(rewrite_query("探店收钱装自费行吗"), "")


if __name__ == "__main__":
    unittest.main()
