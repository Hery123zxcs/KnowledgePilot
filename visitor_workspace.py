"""Session-scoped catalogs. Only the encoder and empty Chroma client are shared."""
from pathlib import Path
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
import streamlit as st
from knowledge import Catalog, LOCK
from conversations import migrate

slots=threading.BoundedSemaphore(12)
# Chroma 0.6 uses thread-local SQLite connections. Keep the initial
# in-memory connection alive across Streamlit's short-lived script threads.
_owner=ThreadPoolExecutor(max_workers=1,thread_name_prefix='kp-vector-owner')

def is_temporary():
    import os
    return not (os.getenv('KP_LOCAL_WORKSPACE')=='1' and st.get_option('server.address') in ('127.0.0.1','::1'))

class VisitorCatalog(Catalog):
    temporary=True

    def save(self,name,description='',k=None):
        with LOCK:
            if not k and len(self.bases())>=6: raise ValueError('临时工作区最多 6 个知识库。')
            return super().save(name,description,k)

    def upload(self,k,name,raw,*args,**kwargs):
        with LOCK:
            with self.tx() as db:
                count,size=db.execute('SELECT count(*),coalesce(sum(file_size),0) FROM documents').fetchone()
            if count>=16 or size+len(raw)>12*1024*1024:
                raise ValueError('临时工作区最多 16 份文件，总计 12 MiB。')
            return super().upload(k,name,raw,*args,**kwargs)

    def scope(self,k):
        with LOCK:
            base=self.base(k)
            if base['collection_name']!='kb_'+k.replace('-',''):
                raise ValueError('知识库标识不匹配。')
            return super().scope(k)

def release(c):
    with LOCK:
        if c.closed: return
        c.closed=True
        try:
            existing={str(v) if isinstance(v,str) else v.name for v in c.store.client.list_collections()}
            for b in c.bases():
                name='kb_'+b['id'].replace('-','')
                if name in existing: c.store.client.delete_collection(name)
        finally:
            try: c.folder.cleanup()
            finally: slots.release()

@st.cache_resource
def encoder_store():
    from core import Store
    return _owner.submit(Store,volatile=True).result()

RULE_SEEDS=(
    ('小红书规则','小红书官方社区规范（公开原文）','examples_xiaohongshu'),
    ('抖音规则','抖音官方社区自律公约（公开原文）','examples_douyin'),
)

def _ensure_seed(c,name,description,dirname):
    """Idempotently add one seeded rules base to an existing workspace.

    Workspaces are cached per session, so sessions created before a seed
    existed never re-run create(); app.py calls this once per session.
    Returns True when the base was added. Never overwrites user data: an
    existing base with the same name is left untouched, and a workspace at
    its base/document limit simply skips seeding instead of failing.
    """
    with LOCK:
        if any(b['name']==name for b in c.bases()):
            return False
        files=sorted(Path(__file__).with_name(dirname).glob('*.md'))
        if not files:
            return False
        try:
            x=c.save(name,description)
        except ValueError:
            return False
        try:
            for f in files:
                c.upload(x,f.name,f.read_bytes())
        except ValueError:
            # Workspace at its document limit: keep user data, skip seeding.
            try:
                for d in c.docs(x): c.remove_doc(x,d['id'])
                c.remove_base(x)
            except Exception: pass
            return False
        except BaseException:
            try:
                for d in c.docs(x): c.remove_doc(x,d['id'])
                c.remove_base(x)
            except Exception: pass
            raise
        return True

def ensure_xiaohongshu_seed(c):
    return _ensure_seed(c,*RULE_SEEDS[0])

def ensure_douyin_seed(c):
    return _ensure_seed(c,*RULE_SEEDS[1])

def cleanup_example_seed(c):
    """Remove the old seeded example base/docs from an existing workspace.

    Only the untouched seed is removed: the base must still be named
    默认知识库 with description 示例文档, and a document is deleted only
    when its name and content hash match a bundled example file. User
    documents in that base (or anywhere else) are kept; if any remain,
    the base itself is kept too. Idempotent.
    """
    import hashlib
    with LOCK:
        examples={f.name:hashlib.sha256(f.read_bytes()).hexdigest()
                  for f in Path(__file__).with_name('examples').glob('*.md')}
        removed=False
        for b in c.bases():
            if b['name']!='默认知识库' or b.get('description')!='示例文档':
                continue
            for d in c.docs(b['id']):
                if examples.get(d['file_name'])==d['file_hash']:
                    c.remove_doc(b['id'],d['id']); removed=True
            if not c.docs(b['id']):
                c.remove_base(b['id']); removed=True
        return removed

def reindex_rule_seeds(c):
    """Re-chunk seeded rules docs indexed with the old 500/80 defaults.

    Only untouched seed documents are reprocessed: the base must still
    carry the seed name+description and the document name+hash must match
    a bundled rules file. User documents (including any added to a seed
    base) are never touched. Idempotent; returns reprocessed doc count.
    """
    import hashlib, json
    done=0
    with LOCK:
        for name,description,dirname in RULE_SEEDS:
            seeds={f.name:hashlib.sha256(f.read_bytes()).hexdigest()
                   for f in Path(__file__).with_name(dirname).glob('*.md')}
            for b in c.bases():
                if b['name']!=name or b.get('description')!=description:
                    continue
                for d in c.docs(b['id']):
                    if seeds.get(d['file_name'])!=d['file_hash']:
                        continue
                    with c.tx() as db:
                        rows=[r[0] for r in db.execute(
                            'SELECT metadata FROM chunks WHERE document_id=?',(d['id'],))]
                    stale=not rows or any(
                        (json.loads(m).get('size'),json.loads(m).get('overlap'))!=(200,40)
                        for m in rows)
                    if not stale:
                        continue
                    try:
                        c.process(b['id'],d['id'])  # current 200/40 defaults
                        done+=1
                    except Exception:
                        pass  # keep the old index rather than break the session
    return done

def ensure_rule_seeds(c):
    """Drop the example seed, then backfill both real rules bases."""
    cleanup_example_seed(c)
    added=[ensure_xiaohongshu_seed(c),ensure_douyin_seed(c)]
    reindex_rule_seeds(c)
    return added

def create(store):
    if not slots.acquire(blocking=False):
        raise OverflowError('临时工作区已满，请稍后重试。')
    try:
        folder=tempfile.TemporaryDirectory(prefix='knowledgepilot-')
        c=VisitorCatalog(store,Path(folder.name))
        c.folder=folder
        c.closed=False
    except BaseException:
        slots.release()
        raise
    try:
        migrate(c)
        # Only real public rules are seeded (official text, see file headers).
        ensure_xiaohongshu_seed(c)
        ensure_douyin_seed(c)
        return c
    except BaseException:
        release(c)
        raise

@st.cache_resource(scope='session',on_release=release,show_spinner=False)
def acquire():
    return create(encoder_store())

