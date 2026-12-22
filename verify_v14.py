"""Offline audit by default. --paired makes at most six explicit DeepSeek calls."""
from pathlib import Path
import json,statistics,subprocess,re,os,sys,hashlib,time
from dotenv import load_dotenv
load_dotenv()
def read(p): return json.loads(Path(p).read_text(encoding='utf8'))
def audit():
    print('key configured',bool(os.getenv('DEEPSEEK_API_KEY','').strip()))
    print('cached rerankers',len(list((Path.home()/'.cache/huggingface/hub').glob('*rerank*'))))
    raw=read('evaluation_results.json')
    public=read('public_data/retrieval_results.json')
    assert len(raw)==len(public)==252 and all(all(a[k]==v for k,v in b.items()) for a,b in zip(raw,public))
    assert hashlib.sha256(Path('evaluation_results.json').read_bytes()).hexdigest()==read('public_data/provenance.json')['source_sha256']
    for rows in [public,read('reports/v13_20261207_165226/retrieval.json')]:
        assert len({(x['id'],x['mode'],x['size'],x['k']) for x in rows})==252
        for mode in ['vector','bm25','hybrid']:
            subset=[x for x in rows if x['mode']==mode]
            valid=[x['document_recall'] for x in subset if x['document_recall'] is not None]
            print(mode,len(valid),round(statistics.mean(valid)*100,2),round(statistics.mean(x.get('seconds',x.get('retrieval_seconds')) for x in subset)*1000,3))
    def git(*args): return subprocess.check_output(['git',*args])
    commits=git('rev-list','--all').split()
    files=set(git('ls-files','--cached','--others','--exclude-standard','-z').split(b'\0'))-{b''}
    secret=os.getenv('DEEPSEEK_API_KEY','').strip().encode()
    def check(data):
        return bool((secret and secret in data) or re.search(rb'sk-[\w-]{20,}|gh[pousr]_[\w]{20,}|-----BEGIN (RSA |OPENSSH )?PRIVATE KEY-----',data))
    findings=sum(check(Path(f.decode()).read_bytes()) for f in files)
    for commit in commits:
        findings+=check(git('show','-s','--format=%B',commit.decode()))
        for f in git('ls-tree','-r','--name-only','-z',commit.decode()).split(b'\0'):
            if f: findings+=check(git('show',commit.decode()+':'+f.decode()))
    print('history',len(commits),'files',len(files),'secret_flags',findings)
    assert not findings
    assert not any(f.startswith((b'data/',b'work/',b'.streamlit/secrets',b'reports/')) or f==b'.env' for f in files)

def paired():
    from streaming import generate
    from experiment_metrics import usage_fields,redact
    from core import validated_api_key,APIError
    validated_api_key()
    cases=read('dataset.json')
    rows=read('reports/v13_20261207_165226/retrieval.json')
    out=Path('portfolio/paired.json')
    if out.exists(): raise FileExistsError('Refusing to overwrite previous sample')
    records=[]
    for i in [5,18,19]:
        case=next(c for c in cases if c['id']==i)
        row=next(x for x in rows if x['id']==i and x['mode']=='hybrid' and x['size']==500 and x['k']==5)
        assert all(h['text'] in (Path('examples')/Path(h['metadata']['name']).name).read_text(encoding='utf8') for h in row['hits'])
        for reasoning in (False,True):
            start=time.perf_counter()
            try:
                result=generate(case['question'],row['hits'],lambda _:None,reasoning,'deepseek-flash')
            except APIError as e:
                print('stopped',e.status,str(e)); return
            records.append(redact(dict(id=i,question=case['question'],reference=case['answer'],answer=result['text'],model=result['model'],requested_model='deepseek-flash',reasoning=reasoning,seconds=time.perf_counter()-start,first_token_seconds=result['first_token_seconds'],recall_at_5=row['document_recall'],sources=[h['metadata']['name'] for h in row['hits']],**usage_fields(result['usage']))))
            out.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
            print('saved',i,reasoning)
if __name__=='__main__':
    if '--paired' in sys.argv: paired()
    else: audit()
