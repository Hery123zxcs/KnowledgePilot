"""Single-workspace knowledge-base catalog."""
from contextlib import contextmanager, closing
from pathlib import Path
import copy, hashlib, json, sqlite3, threading, unicodedata, uuid
from kb_catalog import connect, SCHEMA

LOCK = threading.RLock()
MAX = 10*1024*1024

class Catalog:
    def __init__(self, store, root):
        self.store = store
        self.root = Path(root)
        self.path = self.root/'catalog.sqlite3'
        self.root.mkdir(parents=True, exist_ok=True)
        with LOCK, self.tx() as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='knowledge_bases'").fetchone():
                if store.c.count():
                    raise ValueError('检测到未登记的旧库，请先运行 kb_catalog.py。')
                db.executescript(SCHEMA)

    @contextmanager
    def tx(self):
        with closing(connect(self.path)) as db,db:
            db.row_factory=sqlite3.Row
            yield db

    def bases(self):
        with self.tx() as db:
            return [dict(r) for r in db.execute('SELECT * FROM kb_summary ORDER BY registered_at,id')]

    def base(self,k):
        for b in self.bases():
            if b['id']==k: return b
        raise ValueError('知识库不存在，请刷新。')

    def save(self,name,description='',k=None):
        name=name.strip()
        if not 1<=len(name)<=64 or len(description)>500 or not name.isprintable():
            raise ValueError('名称须为 1–64 个可打印字符，描述最多 500 字。')
        norm=unicodedata.normalize('NFKC',name).casefold()
        try:
            with LOCK,self.tx() as db:
                if k:
                    self.base(k)
                    db.execute('UPDATE knowledge_bases SET name=?,name_key=?,description=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(name,norm,description,k))
                else:
                    k=str(uuid.uuid4())
                    db.execute('INSERT INTO knowledge_bases VALUES(?,?,?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)',(k,name,norm,description,'kb_'+k.replace('-','')))
                return k
        except sqlite3.IntegrityError:
            raise ValueError('此名称已存在，请更换名称。') from None

    def docs(self,k):
        self.base(k)
        with self.tx() as db:
            return [dict(r) for r in db.execute('SELECT * FROM documents WHERE knowledge_base_id=? ORDER BY rowid DESC',(k,))]

    def doc(self,k,d):
        for row in self.docs(k):
            if row['id']==d: return row
        raise ValueError('当前知识库没有该文件。')

    def writable(self,k):
        self.base(k)

    def remove_base(self,k):
        with LOCK,self.tx() as db:
            self.writable(k)
            if self.docs(k): raise ValueError('请先删除库内文档。')
            name=self.base(k)['collection_name']
            if name!='documents' and name in [str(c) if isinstance(c,str) else c.name for c in self.store.client.list_collections()]:
                self.store.client.delete_collection(name)
            db.execute('DELETE FROM knowledge_bases WHERE id=?',(k,))

    def scope(self,k):
        return Scoped(self,k)

    def file(self,row):
        p=self.root/'originals'/row['knowledge_base_id']/row['id']
        if p.relative_to(self.root).as_posix()!=row['storage_path'] or not p.resolve().is_relative_to(self.root.resolve()):
            raise ValueError('文件路径不匹配。')
        return p

    def upload(self,k,name,raw,notify=lambda s:None,size=200,overlap=40):  # mirrors core.DEFAULT_CHUNK_*
        with LOCK:
            self.writable(k)
            ext=Path(name).suffix.lower()
            if ext not in ('.pdf','.md','.txt') or len(name)>200 or not name.isprintable() or any(c in name for c in '/\\:<>'):
                raise ValueError('文件名或格式无效，仅支持 PDF、TXT、MD。')
            if not raw or not raw.strip() or len(raw)>MAX:
                raise ValueError('文件为空或超过 10 MiB。')
            if (ext=='.pdf')!=raw.startswith(b'%PDF-') or (ext!='.pdf' and b'\0' in raw):
                raise ValueError('文件内容与扩展名不符。')
            digest=hashlib.sha256(raw).hexdigest()
            if any(x['file_hash']==digest for x in self.docs(k)):
                raise ValueError('此知识库已包含相同内容。')
            d=str(uuid.uuid4())
            path=self.root/'originals'/k/d
            path.parent.mkdir(parents=True,exist_ok=True)
            if not path.resolve().is_relative_to(self.root.resolve()): raise ValueError('存储目录无效。')
            f=path.open('xb')
            try:
                with f: f.write(raw)
                with self.tx() as db:
                    db.execute("""INSERT INTO documents VALUES(?,?,?,?,?,?,?,'uploaded','pending',NULL,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
                               (d,k,name,ext[1:],len(raw),digest,path.relative_to(self.root).as_posix()))
            except Exception:
                path.unlink(missing_ok=True)
                raise
            try:
                notify('已上传')
            except BaseException:
                self.status(k,d,'failed','failed','上传后处理已中断，请重新处理。')
                raise
            self.process(k,d,notify,size,overlap)
            return d

    def status(self,k,d,parse,index,error=None):
        with self.tx() as db:
            db.execute('UPDATE documents SET parse_status=?,index_status=?,error=?,updated_at=CURRENT_TIMESTAMP WHERE knowledge_base_id=? AND id=?',(parse,index,error,k,d))
            db.execute('UPDATE knowledge_bases SET updated_at=CURRENT_TIMESTAMP WHERE id=?',(k,))

    def original(self,k,d):
        row=self.doc(k,d)
        raw=self.file(row).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row['file_hash']: raise ValueError('文件校验失败。')
        return raw

    def process(self,k,d,notify=lambda s:None,size=200,overlap=40):  # mirrors core.DEFAULT_CHUNK_*
        with LOCK:
            self.writable(k)
            row=self.doc(k,d)
            indexing=False
            def stage():
                nonlocal indexing
                indexing=True
                self.status(k,d,'parsed','indexing')
                notify('索引中')
            self.status(k,d,'parsing','pending')
            try:
                notify('解析中')
                store=self.scope(k).engine
                raw=self.original(k,d)
                store.ingest(row['file_name'],raw,size,overlap,on_index=stage,force=True)
                result=store.c.get(where={'hash':row['file_hash']})
                if not result['ids']: raise RuntimeError()
                entries=sorted(zip(result['ids'],result['documents'],result['metadatas']),key=lambda x:(x[2]['page'],x[2]['start']))
                with self.tx() as db:
                    db.execute('DELETE FROM chunks WHERE document_id=?',(d,))
                    db.executemany('INSERT INTO chunks VALUES(?,?,?,?,?,?)',[(cid,k,d,text,i,json.dumps(m)) for i,(cid,text,m) in enumerate(entries)])
            except BaseException as exc:
                # Streamlit interrupts synchronous callbacks on refresh. Preserve
                # the original file and propagate the control-flow exception.
                if not isinstance(exc,Exception) or isinstance(exc,InterruptedError):
                    self.status(k,d,'parsed' if indexing else 'failed','failed','处理已中断，请重新处理。')
                    raise
                err='索引失败，请检查模型和存储后重新处理。' if indexing else '解析失败，请检查 PDF 或 UTF-8 文本。'
                self.status(k,d,'parsed' if indexing else 'failed','failed',err)
                raise ValueError(err) from None
            self.status(k,d,'parsed','ready')
            notify('已完成')

    def remove_doc(self,k,d):
        with LOCK:
            self.writable(k)
            row=self.doc(k,d)
            self.status(k,d,row['parse_status'],'deleting')
            try:
                c=self.scope(k).engine.c
                where={'hash':row['file_hash']}
                if c.get(where=where)['ids']: c.delete(where=where)
                if c.get(where=where)['ids']: raise RuntimeError()
                with self.tx() as db:
                    db.execute('DELETE FROM chunks WHERE document_id=?',(d,))
                    db.execute('DELETE FROM documents WHERE id=? AND knowledge_base_id=?',(d,k))
                    db.execute('UPDATE knowledge_bases SET updated_at=CURRENT_TIMESTAMP WHERE id=?',(k,))
                    self.file(row).unlink(missing_ok=True)
            except Exception:
                self.status(k,d,row['parse_status'],'failed','删除未完成，请重试删除。')
                raise ValueError('删除未完成，已保留记录，请重试。') from None

class Scoped:
    def __init__(self,catalog,k):
        self.catalog,self.k=catalog,k
        self.engine=copy.copy(catalog.store)
        name=catalog.base(k)['collection_name']
        if name!='documents':
            self.engine.c=catalog.store.client.get_or_create_collection(name,metadata={'hnsw:space':'cosine'})
        self.c=self.engine.c

    def ready(self):
        return {d['file_hash']:d for d in self.catalog.docs(self.k) if d['index_status']=='ready'}

    def search(self,question,k=5,mode='bm25',hashes=None):  # mirrors core.DEFAULT_MODE
        with LOCK:
            docs=self.ready()
            allowed=[h for h in docs if not hashes or h in hashes]
            if not allowed:return []
            result=self.engine.search(question,k,mode,allowed)
            for hit in result:
                m=hit['metadata']
                m.update(knowledge_base_id=self.k,document_id=docs[m['hash']]['id'])
            return result
