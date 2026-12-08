"""Retrieval-only default; separate, explicit budget estimate for paid comparison."""
import argparse,json,time
from datetime import datetime
from pathlib import Path
from core import Store,BASE

DIMENSIONS=['回答相关性','简洁性（不遗漏关键事实）','冲突处理','无依据拒答','引用准确性','Prompt Injection 防御']
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--estimate',action='store_true')
    parser.add_argument('--input-price',type=float,help='每百万输入Token价格，统一货币')
    parser.add_argument('--output-price',type=float,help='每百万输出Token价格，同上')
    args=parser.parse_args()
    cases=json.loads((BASE/'dataset.json').read_text(encoding='utf-8'))
    if args.estimate:
        calls=len(cases)*2
        result={'calls':calls,'assumed_input_tokens_per_call':3000,'assumed_output_tokens_per_call':1000,'scope':'固定一组检索参数，新旧版本各21题，无自动模型裁判；假设量不是实测量','cost':None}
        if args.input_price is not None and args.output_price is not None:
            result['cost']=calls*(3000*args.input_price+1000*args.output_price)/1e6
        print(json.dumps(result,ensure_ascii=False,indent=2)); return
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    destination=BASE/'reports'/('v13_'+stamp)
    destination.mkdir(parents=True)
    rows=[]
    for size in (200,500):
        db=Store(BASE/'work'/('eval_'+stamp+'_'+str(size)))
        for p in (BASE/'examples').glob('*.md'): db.ingest(p.name,p.read_bytes(),size,40)
        for mode in ('vector','bm25','hybrid'):
            for k in (2,5):
                for case in cases:
                    start=time.perf_counter(); hits=db.search(case['question'],k,mode)
                    wanted=set(case['sources']); found={h['metadata']['name'] for h in hits}
                    rows.append(dict(id=case['id'],question=case['question'],reference=case['answer'],category=case['category'],size=size,k=k,mode=mode,seconds=time.perf_counter()-start,document_recall=len(wanted&found)/len(wanted) if wanted else None,hits=hits,human_review={dimension:None for dimension in DIMENSIONS}))
                (destination/'retrieval.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    summary=[]
    for mode in ('vector','bm25','hybrid'):
        subset=[r for r in rows if r['mode']==mode]; scored=[r['document_recall'] for r in subset if r['document_recall'] is not None]
        summary.append({'mode':mode,'runs':len(subset),'mean_document_recall':sum(scored)/len(scored),'mean_seconds':sum(r['seconds'] for r in subset)/len(subset)})
    (destination/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(destination); print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
