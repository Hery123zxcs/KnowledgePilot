import sys
import unittest
from unittest.mock import MagicMock
# streaming imports core, which needs heavy deps absent in this env.
for name in ('chromadb','chromadb.config','pymupdf','rank_bm25','sentence_transformers','dotenv'):
    sys.modules.setdefault(name, MagicMock())
from streaming import TextBatcher

class BatcherTest(unittest.TestCase):
    def test_100_chunks_coalesced(self):
        out=[]; now=[0.0]
        b=TextBatcher(out.append, clock=lambda: now[0])
        text=''
        for i in range(100):
            text+='字字'; now[0]+=0.01  # chunk every 10ms
            b.push(text)
        b.push(text, force=True)
        self.assertLess(len(out), 15)
        self.assertEqual(out[-1], text)

    def test_time_trigger(self):
        out=[]; now=[0.0]
        b=TextBatcher(out.append, clock=lambda: now[0])
        b.push('一'); now[0]+=0.05; b.push('一二')
        self.assertEqual(out, ['一'])
        now[0]+=0.2; b.push('一二三')
        self.assertEqual(out[-1], '一二三')

    def test_no_emit_without_new_text(self):
        out=[]; now=[0.0]
        b=TextBatcher(out.append, clock=lambda: now[0])
        b.push('一'); now[0]+=1; b.push('一')
        self.assertEqual(out, ['一'])

if __name__=='__main__':
    unittest.main()
