import unittest
from pathlib import Path
from unittest.mock import patch
from visitor_workspace import (create,release,_owner,ensure_xiaohongshu_seed,
                               ensure_douyin_seed,ensure_rule_seeds,
                               cleanup_example_seed)
import conversations as cv
from core import Store
from test_catalog import Encoder

def drop_base(c,name):
    for b in c.bases():
        if b['name']==name:
            for d in c.docs(b['id']): c.remove_doc(b['id'],d['id'])
            c.remove_base(b['id'])

class Visitor(unittest.TestCase):
    def make(self):
        with patch('core.SentenceTransformer',return_value=Encoder()):
            store=_owner.submit(Store,volatile=True).result()
        return create(store)

    def test_sessions(self):
        with patch('core.SentenceTransformer',return_value=Encoder()):
            store=_owner.submit(Store,volatile=True).result()
        a,b=create(store),create(store)
        try:
            # Only the real rules bases are seeded, no example base.
            self.assertEqual(sorted(x['name'] for x in a.bases()),
                             ['小红书规则','抖音规则'])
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
            self.assertTrue(b.docs(y))
            self.assertTrue(b.scope(y).search('微信号'))
        finally:
            release(a)
            release(b)

    def test_backfill_seed_into_existing_workspace(self):
        c=self.make()
        try:
            # Simulate a workspace created before the seeds existed.
            drop_base(c,'小红书规则'); drop_base(c,'抖音规则')
            self.assertEqual(c.bases(),[])
            self.assertEqual(ensure_rule_seeds(c),[True,True])
            self.assertEqual(sorted(b['name'] for b in c.bases()),
                             ['小红书规则','抖音规则'])
            for b in c.bases(): self.assertTrue(c.docs(b['id']))
            # Idempotent: a second call must not duplicate the bases.
            self.assertEqual(ensure_rule_seeds(c),[False,False])
            self.assertFalse(ensure_xiaohongshu_seed(c))
            self.assertFalse(ensure_douyin_seed(c))
            self.assertEqual(len(c.bases()),2)
        finally:
            release(c)

    def test_cleanup_example_seed_keeps_user_data(self):
        c=self.make()
        try:
            # Recreate the old seeded example base, plus a user document.
            k=c.save('默认知识库','示例文档')
            for f in sorted(Path('examples').glob('*.md')):
                c.upload(k,f.name,f.read_bytes())
            mine=c.upload(k,'我的笔记.txt','用户自己的内容'.encode())
            own=c.save('我的库','')
            own_doc=c.upload(own,'服务规则.md','用户同名文件'.encode())
            self.assertTrue(cleanup_example_seed(c))
            # Example docs gone, user doc and base kept.
            self.assertEqual([d['id'] for d in c.docs(k)],[mine])
            self.assertEqual([d['id'] for d in c.docs(own)],[own_doc])
            # Idempotent, and an untouched example base is removed whole.
            self.assertFalse(cleanup_example_seed(c))
            c.remove_doc(k,mine)
            drop_base(c,'我的库')
            k2=k  # empty seed-named base left after user doc removal
            for f in sorted(Path('examples').glob('*.md')):
                c.upload(k2,f.name,f.read_bytes())
            self.assertTrue(cleanup_example_seed(c))
            self.assertNotIn('默认知识库',[b['name'] for b in c.bases()])
            self.assertEqual(sorted(b['name'] for b in c.bases()),
                             ['小红书规则','抖音规则'])
        finally:
            release(c)
