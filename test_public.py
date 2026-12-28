import unittest,json
from unittest.mock import patch,MagicMock
from streamlit.testing.v1 import AppTest
@patch('visitor_workspace.is_temporary',new=lambda:False)
class UnifiedWorkspace(unittest.TestCase):
    def test_pages_without_paid_calls(self):
        db=MagicMock();db.c.get.return_value={'metadatas':[]}
        with patch.dict('os.environ',{'KNOWLEDGEPILOT_PRIVATE_MODE':'false'}),patch('core.Store',return_value=db),patch('knowledge.Catalog') as factory,patch('requests.post') as post:
            factory.return_value.bases.return_value=[]
            app=AppTest.from_file('app.py').run(timeout=30)
            self.assertEqual([b.label for b in app.sidebar.button if b.key and b.key.startswith('nav_')],['知识问答','知识库','问答历史','我的收藏','系统设置'])
            for page in ['知识问答','知识库','问答历史','我的收藏','系统设置']:
                app.button(key='nav_'+page).click().run()
                self.assertFalse(app.exception,page)
            post.assert_not_called()
    def test_legacy_switch_ignored(self):
        import streamlit as st
        self.addCleanup(st.cache_resource.clear)
        for value in ('true','false'):
            st.cache_resource.clear()
            with patch.dict('os.environ',{'KNOWLEDGEPILOT_PRIVATE_MODE':value,'KP_DEVELOPER':'false'}),patch('core.Store'),patch('knowledge.Catalog') as factory:
                c=factory.return_value
                base=dict(id='a',name='资料',description='',created_at=None,updated_at=None,document_count=0,status='empty',collection_name='documents')
                c.base.return_value=base
                c.bases.return_value=[base]
                c.docs.return_value=[]
                c.scope.return_value.ready.return_value={}
                app=AppTest.from_file('app.py').run(timeout=30)
                self.assertEqual([b.label for b in app.sidebar.button if b.key and b.key.startswith('nav_')],['知识问答','知识库','问答历史','我的收藏','系统设置'])
                app.button(key='nav_'+'知识库').click().run()
                self.assertFalse(app.exception)
                self.assertFalse(app.get('file_uploader'))
                self.assertTrue({'创建知识库','编辑','删除'} <= {b.label for b in app.button})
                app.button(key='view_a').click().run()
                self.assertTrue(app.get('file_uploader'))
                app.button(key='nav_'+'系统设置').click().run()
                self.assertTrue(any(t.label=='深度推理' for t in app.toggle))

    def test_public_data(self):
        from pathlib import Path
        rows=json.loads(Path('public_data/retrieval_results.json').read_text(encoding='utf-8'))
        raw=json.loads(Path('evaluation_results.json').read_text(encoding='utf-8'))
        self.assertEqual(len(rows),252)
        for row,source in zip(rows,raw):
            self.assertNotIn('hits',row)
            for key,value in row.items(): self.assertEqual(value,source[key])
