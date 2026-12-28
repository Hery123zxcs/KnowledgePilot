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

def ensure_xiaohongshu_seed(c):
    """Idempotently add the Xiaohongshu rules base to an existing workspace.

    Workspaces are cached per session, so sessions created before this seed
    existed never re-run create(); app.py calls this once per session.
    Returns True when the base was added. Never overwrites user data: an
    existing base with the same name is left untouched, and a workspace at
    its base/document limit simply skips seeding instead of failing.
    """
    with LOCK:
        if any(b['name']=='小红书规则' for b in c.bases()):
            return False
        files=sorted(Path(__file__).with_name('examples_xiaohongshu').glob('*.md'))
        if not files:
            return False
        try:
            x=c.save('小红书规则','小红书官方社区规范（公开原文）')
        except ValueError:
            return False
        try:
            for f in files:
                c.upload(x,f.name,f.read_bytes())
        except ValueError:
            # Workspace at its document limit: keep user data, skip seeding.
            try: c.remove_base(x)
            except Exception: pass
            return False
        except BaseException:
            try: c.remove_base(x)
            except Exception: pass
            raise
        return True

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
        k=c.save('默认知识库','示例文档')
        for f in sorted(Path(__file__).with_name('examples').glob('*.md')):
            c.upload(k,f.name,f.read_bytes())
        # Real public rules as a second seeded base (official text, see file header).
        ensure_xiaohongshu_seed(c)
        return c
    except BaseException:
        release(c)
        raise

@st.cache_resource(scope='session',on_release=release,show_spinner=False)
def acquire():
    return create(encoder_store())

