"""Durable chats in the workspace catalog. IDs of deleted sources remain snapshots."""
import json
from uuid import uuid4
from knowledge import LOCK

SCHEMA="""
CREATE TABLE IF NOT EXISTS conversations(
 id TEXT PRIMARY KEY,title TEXT NOT NULL,knowledge_base_id TEXT REFERENCES knowledge_bases(id) ON DELETE SET NULL,
 original_base TEXT NOT NULL,base_name TEXT NOT NULL,document_scope TEXT NOT NULL CHECK(document_scope IN ('all','selected')),
 selected_document_ids TEXT NOT NULL,names TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP,updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS messages(
 id TEXT PRIMARY KEY,conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(role IN ('user','assistant')),content TEXT NOT NULL,failed INTEGER NOT NULL,
 metrics TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS message_chat ON messages(conversation_id);
CREATE TABLE IF NOT EXISTS citations(
 id TEXT PRIMARY KEY,message_id TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
 number INTEGER NOT NULL,document_id TEXT NOT NULL,chunk_id TEXT NOT NULL,source_metadata TEXT NOT NULL,
 quoted_content TEXT NOT NULL,UNIQUE(message_id,number));
"""

def migrate(c):
    with LOCK,c.tx() as db:
        db.executescript('BEGIN IMMEDIATE;'+SCHEMA+'COMMIT;')

def recent(c,query=''):
    with c.tx() as db:
        return [dict(r) for r in db.execute("""SELECT * FROM conversations c WHERE instr(lower(title),lower(?))
           OR EXISTS(SELECT 1 FROM messages WHERE conversation_id=c.id AND instr(lower(content),lower(?)))
           ORDER BY updated_at DESC,rowid DESC""",(query,query))]

def get(c,cid):
    with c.tx() as db:
        row=db.execute('SELECT * FROM conversations WHERE id=?',(cid,)).fetchone()
        if not row: raise ValueError('对话已删除，请新建对话。')
        return dict(row)

def resolve(c,k,ids):
    if not k: raise ValueError('知识库已删除，仅可查看历史记录。')
    docs={d['id']:d for d in c.docs(k) if d['index_status']=='ready'}
    if not docs: raise ValueError('暂无已完成索引的文档。')
    if set(ids)-docs.keys(): raise ValueError('指定文档已删除、未就绪或不属于该库，请新建对话。')
    return [docs[i] for i in (ids or docs)]

def create(c,k,ids,q):
    with LOCK:
        docs=resolve(c,k,ids)
        name=c.base(k)['name']
        cid=uuid4().hex
        title=' '.join(q.split())[:36]
        if not title: raise ValueError('请输入问题。')
        with c.tx() as db:
            db.execute("""INSERT INTO conversations(id,title,knowledge_base_id,original_base,base_name,document_scope,selected_document_ids,names)
               VALUES(?,?,?,?,?,?,?,?)""",(cid,title,k,k,name,'selected' if ids else 'all',json.dumps(ids),json.dumps([d['file_name'] for d in docs] if ids else [])))
        return cid

def scope(c,cid):
    row=get(c,cid)
    k=row['knowledge_base_id']
    ids=json.loads(row['selected_document_ids'])
    if bool(ids)!=(row['document_scope']=='selected'): raise ValueError('对话范围无效。')
    return k,resolve(c,k,ids)

def search(c,cid,q,limit,mode):
    with LOCK:
        k,docs=scope(c,cid)
        hits=c.scope(k).search(q,limit,mode,[d['file_hash'] for d in docs])
        if any(h['metadata']['knowledge_base_id']!=k or h['metadata']['document_id'] not in {d['id'] for d in docs} for h in hits):
            raise ValueError('文档范围不匹配。')
        return hits

def save(c,cid,q,a):
    with LOCK,c.tx() as db:
        get(c,cid)
        mid=a.get('answer_id') or uuid4().hex
        db.executemany('INSERT INTO messages(id,conversation_id,role,content,failed,metrics) VALUES(?,?,?,?,?,?)',
            [(uuid4().hex,cid,'user',q,int(bool(a.get('failed'))),None),
             (mid,cid,'assistant',a['content'],int(bool(a.get('failed'))),json.dumps(a.get('metrics')))])
        if a.get('citations'):
            k,docs=scope(c,cid)
            for n in dict.fromkeys(a['citations']):
                h=a['hits'][n-1]
                m=h['metadata']
                if n<1 or m['knowledge_base_id']!=k or m['document_id'] not in {d['id'] for d in docs} or not db.execute(
                    'SELECT 1 FROM chunks WHERE knowledge_base_id=? AND document_id=? AND id=? AND content=?',
                    (k,m['document_id'],h['id'],h['text'])).fetchone():
                    raise ValueError('引用已变化，请重新提问。')
                db.execute('INSERT INTO citations VALUES(?,?,?,?,?,?,?)',(uuid4().hex,mid,n,m['document_id'],h['id'],json.dumps(m),h['text']))
        db.execute('UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?',(cid,))

def messages(c,cid):
    chat=get(c,cid)
    out=[]
    with c.tx() as db:
        for r in db.execute('SELECT * FROM messages WHERE conversation_id=? ORDER BY rowid',(cid,)):
            msg=dict(r)
            msg['metrics']=json.loads(r['metrics'] or 'null')
            if r['role']=='assistant' and not r['failed']:
                msg.update(answer_id=r['id'],q=out[-1]['content'],base=chat['base_name'],knowledge_base_id=chat['original_base'],hits=[],citations=[])
                for ref in db.execute("""SELECT x.*,d.index_status FROM citations x LEFT JOIN documents d ON d.id=x.document_id
                    WHERE message_id=? ORDER BY number""",(r['id'],)):
                    n=ref['number']
                    while len(msg['hits'])<n: msg['hits'].append(None)
                    msg['citations'].append(n)
                    msg['hits'][n-1]=dict(id=ref['chunk_id'],metadata=json.loads(ref['source_metadata']),text=ref['quoted_content'],unavailable=ref['index_status']!='ready')
            out.append(msg)
    return out

def remove(c,cid):
    with LOCK,c.tx() as db:
        if not db.execute('DELETE FROM conversations WHERE id=?',(cid,)).rowcount: raise ValueError('对话不存在。')

