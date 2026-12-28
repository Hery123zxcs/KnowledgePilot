import tempfile, unittest, numpy as np
from unittest.mock import patch
from pathlib import Path
from core import Store
from knowledge import Catalog, MAX

class Encoder:
    def encode(self,x,**kwargs):
        return np.array([[1.,0.,1.] for _ in x] if isinstance(x,list) else [1.,0.,1.])

@patch('visitor_workspace.is_temporary',new=lambda:False)
class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Path('work').mkdir(exist_ok=True)
        root=Path(tempfile.mkdtemp(dir="work"))
        with patch('core.SentenceTransformer',return_value=Encoder()):
            cls.store=Store(root/'db')
        cls.cat=Catalog(cls.store,root/'catalog')
    def setUp(self):
        self.k=self.cat.save(self._testMethodName)
    def test_crud(self):
        c=self.cat
        self.assertRaises(ValueError,c.save,' ')
        self.assertRaises(ValueError,c.save,self._testMethodName)
        c.save('changed','description',self.k)
        self.assertEqual(c.base(self.k)['name'],'changed')
        self.assertEqual(c.scope(self.k).search('x'),[])
        c.remove_base(self.k)
        self.assertRaises(ValueError,c.base,self.k)
    def test_validation(self):
        for n,b in [('a.csv',b'1'),('../a.txt',b'1'),('a.txt',b''),('a.txt',b'x'*(MAX+1)),('a.pdf',b'fake')]:
            self.assertRaises(ValueError,self.cat.upload,self.k,n,b)
        self.assertRaises(ValueError,self.cat.upload,self.k,'a.pdf',b'%PDF-error')
        self.assertEqual(self.cat.docs(self.k)[0]['parse_status'],'failed')
    def test_isolation(self):
        c=self.cat
        other=c.save('other')
        for k in [self.k,other]:
            for text in ['common',k,'other text','more words']:
                c.upload(k,'same.md',text.encode())
        self.assertRaises(ValueError,c.upload,self.k,'another.txt',b'common')
        self.assertRaises(ValueError,c.remove_base,self.k)
        for k in [self.k,other]:
            for mode in ['vector','bm25','hybrid']:
                hits=c.scope(k).search('common',5,mode)
                self.assertTrue(hits)
                self.assertTrue(all(h['metadata']['knowledge_base_id']==k and h['text'] not in ({other,self.k}-{k}) for h in hits))
        d=next(x for x in c.docs(self.k) if c.original(self.k,x['id'])==b'common')
        c.remove_doc(self.k,d['id'])
        self.assertFalse(c.file(d).exists())
        self.assertFalse(any(h['text']=='common' for h in c.scope(self.k).search('common')))
        self.assertEqual(Catalog(self.store,c.root).base(other)['document_count'],4)
    def test_recovery(self):
        c=self.cat
        with patch.object(self.store.model,'encode',side_effect=RuntimeError):
            self.assertRaises(ValueError,c.upload,self.k,'x.txt',b'private')
        d=c.docs(self.k)[0]['id']
        self.assertEqual(c.scope(self.k).search('x'),[])
        with patch.object(type(c.scope(self.k).c),'upsert',side_effect=RuntimeError):
            self.assertRaises(ValueError,c.process,self.k,d)
        c.process(self.k,d)
        with patch.object(type(c.scope(self.k).c),'delete',side_effect=RuntimeError):
            self.assertRaises(ValueError,c.remove_doc,self.k,d)
        self.assertEqual(c.original(self.k,d),b'private')
        c.remove_doc(self.k,d)

    def test_trace_and_access(self):
        c=self.cat
        events=[]
        d=c.upload(self.k,'report.md',b'# Original',events.append)
        self.assertEqual(events,['已上传','解析中','索引中','已完成'])
        other=c.save('Access')
        self.assertRaises(ValueError,c.original,other,d)
        self.assertRaises(ValueError,c.remove_doc,other,d)
        self.assertEqual(c.scope(self.k).search('original',hashes=['not-in-scope']),[])
        with c.tx() as db:
            self.assertEqual(db.execute('SELECT content FROM chunks WHERE knowledge_base_id=? AND document_id=?',(self.k,d)).fetchone()[0],'# Original')
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_empty_workspace(self):
        from streamlit.testing.v1 import AppTest
        import os
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,{'KP_WORKSPACE_ROOT':folder,'KNOWLEDGEPILOT_PRIVATE_MODE':'true','KP_DEVELOPER':'false'}), patch('core.Store',return_value=self.store),patch('requests.post') as post:
            app=AppTest.from_file('app.py').run(timeout=30)
            self.assertFalse(app.exception)
            self.assertFalse(app.chat_input)
            self.assertTrue(any(b.label=='创建知识库' for b in app.button))
            post.assert_not_called()
