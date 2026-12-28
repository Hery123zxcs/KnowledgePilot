import unittest
from unittest.mock import patch
from visitor_workspace import create,release,_owner,ensure_xiaohongshu_seed
import conversations as cv
from core import Store
from test_catalog import Encoder

class Visitor(unittest.TestCase):
    def test_sessions(self):
        with patch('core.SentenceTransformer',return_value=Encoder()):
            store=_owner.submit(Store,volatile=True).result()
        a,b=create(store),create(store)
        try:
            x,y=a.bases()[0]['id'],b.bases()[0]['id']
            self.assertNotEqual(x,y)
            doc=a.upload(x,'private.txt',b'visitor-one')
            self.assertRaises(ValueError,b.original,x,doc)
            self.assertRaises(ValueError,b.scope,x)
            self.assertRaises(ValueError,cv.create,b,y,[doc],'bad')
            cv.create(a,x,[doc],'only A')
            self.assertEqual(cv.recent(b),[])
            self.assertNotIn('visitor-one',[h['text'] for h in b.scope(y).search('visitor-one')])
            release(a)
            self.assertFalse(a.root.exists())
            self.assertEqual(len(b.docs(y)),3)
            self.assertTrue(b.scope(y).search('PDF'))
        finally:
            release(a)
            release(b)

    def test_backfill_seed_into_existing_workspace(self):
        with patch('core.SentenceTransformer',return_value=Encoder()):
            store=_owner.submit(Store,volatile=True).result()
        c=create(store)
        try:
            # Simulate a workspace created before the seed existed.
            seeded=[b for b in c.bases() if b['name']=='小红书规则']
            self.assertEqual(len(seeded),1)
            c.remove_base(seeded[0]['id'])
            self.assertNotIn('小红书规则',[b['name'] for b in c.bases()])
            self.assertTrue(ensure_xiaohongshu_seed(c))
            restored=[b for b in c.bases() if b['name']=='小红书规则']
            self.assertEqual(len(restored),1)
            self.assertTrue(c.docs(restored[0]['id']))
            # Idempotent: a second call must not duplicate the base.
            self.assertFalse(ensure_xiaohongshu_seed(c))
            self.assertEqual(
                len([b for b in c.bases() if b['name']=='小红书规则']),1)
        finally:
            release(c)

