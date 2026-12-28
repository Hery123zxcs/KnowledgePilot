import os, tempfile, unittest, sqlite3
from pathlib import Path
from unittest.mock import patch,MagicMock
import model_gateway as g

@patch('visitor_workspace.is_temporary',new=lambda:False)
class WorkspaceSafety(unittest.TestCase):
    def test_chat_retry_and_history(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        from test_conversations import fixture
        import tempfile
        c=fixture(tempfile.mkdtemp(dir='work'))
        c.upload(c.save('资料'),'说明.md','团队版99元'.encode())
        with patch('knowledge.Catalog',return_value=c),patch('core.Store'),patch('requests.post') as post,patch.object(g,'generate') as api:
            api.side_effect=[g.APIError('error',401),dict(text='回复[1]',citations=[1])]
            app=AppTest.from_file('app.py').run(timeout=30)
            app.text_area(key='kp_draft').set_value('问题').run()
            next(x for x in app.button if x.label=='发送').click().run()
            self.assertTrue(any('认证失败' in x.value for x in app.text))
            next(x for x in app.button if x.label=='重试').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(x.value=='回复[1]' for x in app.text))
            app.button(key='nav_问答历史').click().run()
            next(b for b in app.button if b.label=='打开').click().run()
            self.assertTrue(any(x.value=='回复[1]' for x in app.text))
            self.assertEqual(api.call_count,2)
            post.assert_not_called()
    def test_unified_product(self):
        import streamlit as st
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        from streamlit.testing.v1 import AppTest
        with patch.dict(os.environ,{'KNOWLEDGEPILOT_PRIVATE_MODE':'true','KP_DEVELOPER':'false'}),patch('core.Store'),patch('knowledge.Catalog') as fixture:
            fixture.return_value.bases.return_value=[]
            app=AppTest.from_file('app.py').run(timeout=30)
            self.assertEqual([b.label for b in app.sidebar.button if b.key and b.key.startswith('nav_')],['知识问答','知识库','问答历史','我的收藏','系统设置'])
            self.assertFalse(app.sidebar.toggle)
            app.button(key='nav_'+'知识库').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(b.label=='创建知识库' for b in app.button))
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for p in (patch.object(g,'LEDGER',Path(temp.name)/'usage.sqlite3'),
                  patch.dict(os.environ,{'KP_DAILY_CALLS':'20','DEEPSEEK_API_KEY':'unit-key','DEEPSEEK_MODEL':'test'})):
            p.start()
            self.addCleanup(p.stop)
        self.hits=[dict(id='h',text='private-evidence',metadata=dict(knowledge_base_id='a',name='示例'))]
    def ask(self,q,state):
        return g.answer(q,self.hits,state,lambda _:None,base_id='a')
    def test_cross_base_blocked(self):
        with patch.object(g,'generate') as model, self.assertRaises(g.Blocked):
            g.answer('q',self.hits,{},print,base_id='b')
        model.assert_not_called()
    def test_cache_respects_base_and_reasoning(self):
        state={}
        with patch.object(g,'generate',return_value=dict(text='answer[1]',citations=[1])) as model:
            self.ask('q',state)
            self.hits[0]['metadata']['knowledge_base_id']='b'
            for flag in [False,True]:
                g.answer('q',self.hits,state,print,flag,base_id='b')
            self.assertEqual(model.call_count,3)

    def test_zero_budget_both_models(self):
        with patch.dict(os.environ,{'KP_DAILY_CALLS':'0'}),patch.object(g,'generate') as model:
            for flag in [False,True]:
                with self.assertRaisesRegex(g.Blocked,'今日'):
                    g.answer('q',self.hits,{},print,flag,base_id='a')
            model.assert_not_called()

    def test_quota(self):
        with patch.dict(os.environ,{'KP_DAILY_CALLS':'1'}):
            row=g.reserve('1',100)
            g.finish(row,'network',1,{},0)
            with self.assertRaisesRegex(g.Blocked,'今日'): g.reserve('2',101)
            g.reserve('2',86500)
    def test_rate(self):
        for i in range(5):
            g.finish(g.reserve('same',100+i),'ok',1,{},0)
        with self.assertRaisesRegex(g.Blocked,'频繁'):g.reserve('same',110)
    def test_shared(self):
        for i in range(10):
            g.finish(g.reserve(str(i),100+i),'ok',1,{},0)
        with self.assertRaisesRegex(g.Blocked,'频繁'):g.reserve('other',110)
    def test_concurrency(self):
        g.reserve('a',100);g.reserve('b',100)
        with self.assertRaisesRegex(g.Blocked,'较多'):g.reserve('c',100)
    def test_cache_and_logs(self):
        with patch.object(g,'generate',return_value=dict(text='answer[1]',citations=[1],usage={'prompt_tokens':10})) as model:
            state={}
            for n in range(2): result=self.ask('private-question',state)
            self.assertTrue(result['cached'])
            model.assert_called_once()
            self.assertNotIn(b'private-',g.LEDGER.read_bytes())
            self.assertNotIn(b'unit-key',g.LEDGER.read_bytes())
    def test_failure(self):
        with patch.object(g,'generate',side_effect=g.APIError('unit-key',401)):
            with self.assertRaisesRegex(g.Blocked,'认证失败') as error:self.ask('q',{})
            self.assertNotIn('unit-key',str(error.exception))
    def test_missing_key(self):
        with patch.dict(os.environ,{'DEEPSEEK_API_KEY':''}),patch('requests.post') as post:
            with self.assertRaisesRegex(g.Blocked,'管理员'):self.ask('q',{})
            post.assert_not_called()
    def test_input_limit(self):
        self.hits[0]['text']='x'*9000
        with patch('requests.post') as post:
            with self.assertRaisesRegex(g.Blocked,'过长'):self.ask('q',{})
            post.assert_not_called()
    def test_no_console_from_url(self):
        from streamlit.testing.v1 import AppTest
        with patch.dict(os.environ,{'KP_DEVELOPER':'false','KNOWLEDGEPILOT_PRIVATE_MODE':'false'}),patch('core.Store'):
            app=AppTest.from_file('app.py')
            app.query_params['kp_nav']='评测实验'
            app.run(timeout=30)
            self.assertEqual(app.session_state['kp_product'],'知识问答')
            self.assertFalse(app.sidebar.toggle)
            self.assertFalse(app.dataframe)
            self.assertFalse(app.exception)
