import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from test_catalog import Encoder
from core import Store
from knowledge import Catalog
import conversations as cv

def fixture(folder):
    root=Path(folder)
    with patch('core.SentenceTransformer',return_value=Encoder()):
        store=Store(root/'vectors')
    c=Catalog(store,root/'catalog')
    cv.migrate(c)
    return c

class Chats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=fixture(tempfile.mkdtemp(dir='work'))

    def test_scope(self):
        c=self.c
        a,b=c.save('A'),c.save('B')
        self.assertRaises(ValueError,cv.create,c,a,[],'q')
        x=c.upload(a,'one.txt',b'alpha')
        c.upload(a,'two.txt',b'other')
        y=c.upload(b,'one.txt',b'beta')
        self.assertRaises(ValueError,cv.create,c,a,[y],'q')
        first=cv.create(c,a,[x],'first')
        second=cv.create(c,b,[],'second')
        for mode in ['vector','bm25','hybrid']:
            for cid,word in [(first,'alpha'),(second,'beta')]:
                hits=cv.search(c,cid,word,5,mode)
                self.assertTrue(all(h['text']==word for h in hits))
        hits=cv.search(c,first,'alpha',5,'hybrid')
        a1=dict(content='alpha [1]',hits=hits,citations=[1])
        self.assertRaises(ValueError,cv.save,c,second,'q',a1)
        cv.save(c,first,'q',a1)
        self.assertFalse(cv.messages(c,second))
        self.assertEqual(cv.messages(Catalog(c.store,c.root),first)[1]['content'],'alpha [1]')
        c.remove_doc(a,x)
        self.assertRaises(ValueError,cv.search,c,first,'q',5,'vector')
        self.assertTrue(cv.messages(c,first)[1]['hits'][0]['unavailable'])
        c.remove_doc(b,y)
        c.remove_base(b)
        self.assertRaises(ValueError,cv.scope,c,second)
        cv.remove(c,first)
        self.assertRaises(ValueError,cv.get,c,first)

    def test_partial(self):
        c=self.c
        k=c.save('partial')
        c.upload(k,'good.md',b'good')
        self.assertRaises(ValueError,c.upload,k,'bad.pdf',b'%PDF-bad')
        cid=cv.create(c,k,[],'q')
        self.assertEqual(len(cv.scope(c,cid)[1]),1)
        self.assertEqual(c.base(k)['status'],'partial_failure')

    def test_interrupted_upload(self):
        c=self.c
        k=c.save('interrupted')
        def refresh(stage):
            if stage=='解析中': raise InterruptedError()
        self.assertRaises(InterruptedError,c.upload,k,'file.txt',b'input',refresh)
        reopened=Catalog(c.store,c.root)
        self.assertEqual(reopened.docs(k)[0]['index_status'],'failed')
        self.assertRaises(ValueError,cv.create,reopened,k,[],'q')
        reopened.process(k,reopened.docs(k)[0]['id'])
        self.assertEqual(reopened.base(k)['status'],'ready')

    def test_replay_without_search(self):
        c=self.c
        k=c.save('replay')
        d=c.upload(k,'evidence.txt',b'original')
        cid=cv.create(c,k,[d],'Question')
        hits=cv.search(c,cid,'original',5,'hybrid')
        cv.save(c,cid,'Question',dict(content='original [1]',hits=hits,citations=[1]))
        with patch('knowledge.Scoped.search') as search,patch('requests.post') as post:
            self.assertEqual(cv.messages(c,cid)[1]['hits'][0]['text'],'original')
            c.remove_doc(k,d)
            c.remove_base(k)
            self.assertTrue(cv.messages(c,cid)[1]['hits'][0]['unavailable'])
            self.assertEqual(cv.recent(c,'original')[0]['id'],cid)
            search.assert_not_called()
            post.assert_not_called()

