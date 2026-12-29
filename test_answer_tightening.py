import unittest
import streaming

class CitationTightening(unittest.TestCase):
    def test_one_citation_per_sentence(self):
        text='导流违规[1][2][3]。处罚包括限流[2][4]。'
        self.assertEqual(streaming.tighten_citations(text),'导流违规[1]。处罚包括限流[2]。')

    def test_distinct_citation_cap(self):
        text='甲[1]。乙[2]。丙[3]。丁[4]。戊[5]。'
        self.assertEqual(streaming.tighten_citations(text),'甲[1]。乙[2]。丙[3]。丁。戊。')

    def test_wording_untouched_without_stacking(self):
        text='推论：属于导流违规[1]。具体处罚未列明。'
        self.assertEqual(streaming.tighten_citations(text),text)

    def test_partial_refusal_normalized(self):
        text='违规[1]。具体处罚未列明，证据不足。'
        self.assertEqual(streaming.tighten_citations(text),'违规[1]。具体处罚未列明，细节未列明。')
        refusal='证据不足。现有材料未涉及该问题[1]。'
        self.assertEqual(streaming.tighten_citations(refusal),refusal)

    def test_prompt_rules(self):
        self.assertIn('主结论优先引用 [1]',streaming.PROMPT)
        self.assertIn('每句最多一个引用',streaming.PROMPT)
        self.assertIn('以“推论：”标明',streaming.PROMPT)
        self.assertIn('不得仅因措辞不完全相同就拒答',streaming.PROMPT)

if __name__=='__main__': unittest.main(verbosity=2)
