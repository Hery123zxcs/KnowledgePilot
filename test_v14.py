import unittest,json,statistics
from pathlib import Path
from xml.etree import ElementTree
from streaming import retrieval_question

class Release(unittest.TestCase):
    def test_followup(self):
        history=[dict(role='user',content='团队版价格'),dict(role='assistant',content='错误事实')]
        self.assertEqual(retrieval_question('退款期限是多少',history),'退款期限是多少')
        self.assertEqual(retrieval_question('它有哪些权限',history),'团队版价格 它有哪些权限')
        self.assertEqual(retrieval_question('它呢',[None]),'它呢')
        self.assertEqual(retrieval_question('它呢',[]),'它呢')

    def test_portfolio(self):
        for n in ('product','technical','flow'):
            ElementTree.parse('portfolio/'+n+'.svg')
            self.assertTrue(Path('portfolio/'+n+'.mmd').is_file())
        corpus=''.join(p.read_text(encoding='utf8') for p in Path('examples').glob('*.md'))
        rows=json.loads(Path('portfolio/candidates.json').read_text(encoding='utf8'))
        self.assertEqual(len(rows),24)
        self.assertEqual(len(set(x['type'] for x in rows)),8)
        for row in rows:
            self.assertEqual(row['human_review'],'pending')
            for quote in row['evidence']: self.assertIn(quote,corpus)

    def test_report(self):
        p=Path('reports/v13_20261207_165226/retrieval.json')
        if not p.exists(): self.skipTest('local archived retrieval run unavailable')
        rows=json.loads(p.read_text(encoding='utf8'))
        self.assertEqual(len({(r['id'],r['mode'],r['size'],r['k']) for r in rows}),252)
        for m,v in [('vector',98.68),('bm25',94.08),('hybrid',96.05)]:
            self.assertEqual(round(100*statistics.mean(r['document_recall'] for r in rows if r['mode']==m and r['document_recall'] is not None),2),v)
