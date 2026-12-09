import unittest,json
from unittest.mock import patch,MagicMock
from streamlit.testing.v1 import AppTest
class PublicDemo(unittest.TestCase):
    def test_pages_without_paid_calls(self):
        db=MagicMock();db.c.get.return_value={'metadatas':[]}
        with patch.dict('os.environ',{'KNOWLEDGEPILOT_PRIVATE_MODE':'false'}),patch('core.Store',return_value=db),patch('requests.post') as post:
            app=AppTest.from_file('app.py').run(timeout=30)
            for page in ['知识问答','文档管理','检索调试','评测实验']:
                app.sidebar.radio[0].set_value(page).run()
                self.assertFalse(app.exception,page)
            post.assert_not_called()
    def test_public_data(self):
        from pathlib import Path
        rows=json.loads(Path('public_data/retrieval_results.json').read_text(encoding='utf-8'))
        raw=json.loads(Path('evaluation_results.json').read_text(encoding='utf-8'))
        self.assertEqual(len(rows),252)
        for row,source in zip(rows,raw):
            self.assertNotIn('hits',row)
            for key,value in row.items(): self.assertEqual(value,source[key])
