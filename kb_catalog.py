"""Additive registration; the original Chroma database stays read-only."""
import hashlib, json, sqlite3, uuid
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE knowledge_bases(id TEXT PRIMARY KEY,name TEXT NOT NULL,
 name_key TEXT UNIQUE NOT NULL,description TEXT,collection_name TEXT UNIQUE NOT NULL,
 created_at TEXT,updated_at TEXT,registered_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE documents(id TEXT PRIMARY KEY,knowledge_base_id TEXT NOT NULL REFERENCES knowledge_bases(id),
 file_name TEXT NOT NULL,file_type TEXT,file_size INTEGER,file_hash TEXT NOT NULL,
 storage_path TEXT UNIQUE,parse_status TEXT NOT NULL,index_status TEXT NOT NULL,
 error TEXT,created_at TEXT,updated_at TEXT,UNIQUE(knowledge_base_id,file_hash),UNIQUE(knowledge_base_id,id));
CREATE TABLE chunks(id TEXT,knowledge_base_id TEXT NOT NULL,document_id TEXT NOT NULL,
 content TEXT NOT NULL,chunk_index INTEGER,metadata TEXT,PRIMARY KEY(knowledge_base_id,id),
 UNIQUE(document_id,chunk_index),FOREIGN KEY(knowledge_base_id,document_id)
 REFERENCES documents(knowledge_base_id,id));
CREATE VIEW kb_summary AS SELECT k.*,count(d.id) document_count,CASE
 WHEN count(d.id)=0 THEN 'empty'
 WHEN sum(d.parse_status IN ('uploaded','parsing') OR d.index_status='indexing')>0 THEN 'processing'
 WHEN sum(d.index_status='ready')=count(d.id) THEN 'ready'
 WHEN sum(d.index_status='ready')>0 THEN 'partial_failure' ELSE 'failed' END status
 FROM knowledge_bases k LEFT JOIN documents d ON d.knowledge_base_id=k.id GROUP BY k.id;
"""

def connect(path):
    db=sqlite3.connect(path)
    db.execute('PRAGMA foreign_keys=ON')
    return db

def snapshot(path):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('BEGIN')
        [(kb,segment)]=db.execute("""SELECT c.id,s.id FROM collections c JOIN segments s
            ON s.collection=c.id WHERE c.name='documents' AND s.scope='METADATA'""").fetchall()
        data={}
        for cid,key,s,n in db.execute("""SELECT e.embedding_id,m.key,m.string_value,m.int_value
            FROM embeddings e LEFT JOIN embedding_metadata m ON m.id=e.id WHERE e.segment_id=?""",(segment,)):
            data.setdefault(cid,{})[key]=s if s is not None else n
        if not data: raise ValueError('Empty legacy collection')
        return str(uuid.UUID(kb)),data

def register(source,folder,examples):
    kb,data=snapshot(source)
    if folder.resolve().is_relative_to(source.parent.resolve()):
        raise ValueError('Use a separate directory')
    files={hashlib.sha256(f.read_bytes()).hexdigest():f for f in examples.glob('*.md') if not f.is_symlink()}
    folder.mkdir(parents=True,exist_ok=True)
    with closing(connect(folder/'catalog.sqlite3')) as db,db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='knowledge_bases'").fetchone():
            if db.execute("SELECT id FROM knowledge_bases WHERE collection_name='documents'").fetchall()!=[(kb,)]:
                raise ValueError('Collection mismatch')
            old=dict(db.execute('SELECT id,content FROM chunks WHERE knowledge_base_id=?',(kb,)))
            if old!={k:v['chroma:document'] for k,v in data.items()}:
                raise ValueError('Source changed; refusing to overwrite')
            return kb
        for sql in SCHEMA.strip().split(';'):
            if sql.strip(): db.execute(sql)
        db.execute("INSERT INTO knowledge_bases(id,name,name_key,collection_name) VALUES(?,?,?,?)",
                   (kb,'默认知识库','默认知识库','documents'))
        counts={}
        for cid,m in sorted(data.items(),key=lambda t:(t[1]['page'],t[1]['start'])):
            digest=m['hash']
            if digest not in files or cid!=':'.join(str(m[k]) for k in ('hash','size','overlap','page','start')):
                raise ValueError('Missing original or inconsistent chunk')
            doc=str(uuid.uuid5(uuid.UUID(kb),digest))
            raw=files[digest].read_bytes()
            text=m.pop('chroma:document')
            if hashlib.sha256(raw).hexdigest()!=digest or raw.decode('utf-8-sig')[m['start']:m['start']+m['size']]!=text:
                raise ValueError('Original mismatch')
            if doc not in counts:
                target=folder/'originals'/kb/doc
                target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():
                    with target.open('xb') as f: f.write(raw)
                if target.read_bytes()!=raw: raise ValueError('Original copy mismatch')
                db.execute("""INSERT INTO documents(id,knowledge_base_id,file_name,file_type,file_size,
                    file_hash,storage_path,parse_status,index_status) VALUES(?,?,?,?,?,?,?,?,?)""",
                    (doc,kb,m['name'],'md',len(raw),digest,target.relative_to(folder).as_posix(),'parsed','ready'))
                counts[doc]=0
            db.execute('INSERT INTO chunks VALUES(?,?,?,?,?,?)',(cid,kb,doc,text,counts[doc],json.dumps(m)))
            counts[doc]+=1
        return kb

if __name__=='__main__':
    root=Path(__file__).resolve().parent
    register(root/'data/chroma.sqlite3',root/'work/private_catalog',root/'examples')

