import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import alias_index
from alias_index import alias_for, has_aliases
from query_rewrite import interleave


class AliasForTest(unittest.TestCase):
    def test_exact_chunk_hit(self):
        text = "禁止售卖违禁药物"
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with patch.object(alias_index, "_INDEX", {digest: "卖减肥药 瘦身胶囊"}):
            self.assertEqual(alias_for(text), "卖减肥药 瘦身胶囊")

    def test_unknown_chunk_empty(self):
        with patch.object(alias_index, "_INDEX", {}):
            self.assertEqual(alias_for("用户自己上传的文档"), "")
            self.assertFalse(has_aliases(["用户自己上传的文档"]))

    def test_blank_empty(self):
        self.assertEqual(alias_for(""), "")

    def test_shipped_index_loads(self):
        path = Path(__file__).resolve().parent / "alias_index.json"
        if not path.exists():
            self.skipTest("alias_index.json not generated yet")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertGreater(len(data), 100)
        self.assertTrue(all(isinstance(v, str) and v for v in data.values()))


class InterleaveThreeTest(unittest.TestCase):
    def test_round_robin_three(self):
        a = [("a1", 3), ("a2", 2)]
        b = [("b1", 3), ("a1", 2)]
        c = [("c1", 3), ("c2", 2)]
        self.assertEqual(
            interleave(a, b, c), ["a1", "b1", "c1", "a2", "c2"]
        )


if __name__ == "__main__":
    unittest.main()
