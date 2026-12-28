import unittest
from retrieval_terms import expand_query


class ExpandQuery(unittest.TestCase):
    def test_colloquial_triggers_expand_to_rule_terms(self):
        self.assertIn("虚假宣传", expand_query("笔记里写全网最低价违规吗？"))
        self.assertIn("价格欺诈", expand_query("笔记里写全网最低价违规吗？"))
        self.assertIn("知识产权", expand_query("抄袭搬运他人的视频侵犯什么权利？"))
        self.assertIn("限制展示", expand_query("这样发会不会被限流？"))

    def test_no_trigger_returns_question_unchanged(self):
        q = "哪些内容会被限制展示？"
        self.assertEqual(expand_query(q), q)

    def test_expansion_dedupes_terms(self):
        out = expand_query("抄袭又搬运，还盗图")
        self.assertEqual(out.count("知识产权"), 1)
        self.assertEqual(out.count("著作权"), 1)


if __name__ == "__main__":
    unittest.main()
